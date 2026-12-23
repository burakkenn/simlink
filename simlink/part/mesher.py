"""Reads a STEP part and meshes it with Gmsh, the only file that imports Gmsh.

Gmsh runs in a process of its own (`python -m simlink.part.mesher`): a broken file can end that process but never
SimLink, and a stop ends it at once. Everything is in mm. A face here is what a person sees as one: the halves a
CAD program splits a hole into are joined."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

MAX_BYTES = 50 * 1024 * 1024
READ_SECONDS, MESH_SECONDS = 60, 300
REPO = Path(__file__).resolve().parents[2]
NO_GMSH = ("STEP dosyası açmak için Gmsh gerekli, ama kurulu değil. SimLink klasöründe şu komutu çalıştır: "
           ".venv\\Scripts\\python.exe -m pip install -r requirements.txt")
UNREADABLE = "Bu dosya okunamadı. STEP (.step, .stp) dosyası olduğunu ve bozuk olmadığını kontrol et."
NO_SOLID = "Bu dosyada katı gövde yok, yalnızca yüzeyler var. CAD programından katı parça olarak kaydet."
NO_MESH = "Parçaya ağ örülemedi. Çok küçük yuvarlatmaları, yazıları ve ince ayrıntıları kaldırıp yeniden dene."
READ_SLOW = "Bu parça çok karmaşık: dosya {s} saniyede okunamadı. Parçayı sadeleştirip yeniden dene."
MESH_SLOW = "Bu parça çok karmaşık: ağ {s} saniyede örülemedi. Parçayı sadeleştirip yeniden dene."


class PartError(ValueError):
    """A reason in plain words why the part cannot be used."""


class Stopped(Exception):
    """`stop` said so while Gmsh was running."""


@dataclass
class Face:
    id: int
    tags: list[int]  # the CAD faces joined in it
    kind: str  # plane | hole | cylinder | inner | outer (fillets) | curved
    dims: list[float]  # plane: long and short side; round ones: diameter (hole, cylinder) or radius
    area: float
    normal: list[float] | None  # outward, planes only
    center: list[float]


@dataclass
class Part:
    size: list[float]
    low: list[float]  # the corner of the bounding box with the smallest coordinates
    volume: float
    area: float
    faces: list[Face]
    points: np.ndarray  # (n, 3), for drawing
    tris: np.ndarray  # (m, 3) facing out
    tri_face: np.ndarray  # (m,) face id

    @property
    def diagonal(self) -> float:
        return float(np.linalg.norm(self.size))

    def face(self, i: int) -> Face | None:
        return next((f for f in self.faces if f.id == i), None)


@dataclass
class Mesh:
    xyz: np.ndarray  # (n, 3)
    tets: np.ndarray  # (k, 10) in ANSYS's SOLID187 order, from 0
    faces: dict[int, np.ndarray]  # face id -> (m, 6) facing out, corners first


def available() -> bool:
    return importlib.util.find_spec("gmsh") is not None


def read_part(step: Path, work: Path, stop=None) -> Part:
    step = Path(step)
    if step.stat().st_size > MAX_BYTES:
        raise PartError(f"Dosya çok büyük: en fazla {MAX_BYTES // 1024 ** 2} MB açılabilir.")
    head = step.open("rb").read(4096)
    if b"ISO-10303-21" not in head:
        raise PartError(UNREADABLE)
    info, a = _run({"do": "read", "step": str(step)}, work, READ_SECONDS, READ_SLOW, UNREADABLE, stop)
    faces = [Face(**f) for f in info.pop("faces")]
    return Part(faces=faces, points=a["points"], tris=a["tris"], tri_face=a["tri_face"], **info)


def mesh_part(step: Path, work: Path, size: float, curvature: int, balls=(), stop=None) -> Mesh:
    """`size`: largest element, mm; `curvature`: elements around a full turn; `balls`: (x, y, z, radius, size) places
    with smaller elements."""
    job = {"do": "mesh", "step": str(step), "size": float(size), "curvature": int(curvature),
           "balls": [[float(v) for v in b] for b in balls]}
    info, a = _run(job, work, MESH_SECONDS, MESH_SLOW, NO_MESH, stop)
    return Mesh(a["xyz"], a["tets"], {i: a[f"face_{i}"] for i in info["ids"]})


def _run(job: dict, work: Path, seconds: float, slow: str, failed: str, stop) -> tuple[dict, dict]:
    if not available():
        raise PartError(NO_GMSH)
    work = Path(work).resolve()
    work.mkdir(parents=True, exist_ok=True)
    out = {k: work / f"gmsh_{k}" for k in ("job.json", "info.json", "error.txt", "data.npz")}
    for p in out.values():
        p.unlink(missing_ok=True)
    out["job.json"].write_text(json.dumps({**job, "step": str(Path(job["step"]).resolve())}), encoding="utf-8")
    child = subprocess.Popen([sys.executable, "-m", "simlink.part.mesher", str(work)], cwd=REPO, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    end = time.monotonic() + seconds
    try:
        while child.poll() is None:
            if stop is not None and stop():
                raise Stopped()
            if time.monotonic() > end:
                raise PartError(slow.format(s=int(seconds)))
            time.sleep(0.05)
    finally:
        if child.poll() is None:
            child.kill()
            child.wait()
    if out["error.txt"].exists():
        raise PartError(out["error.txt"].read_text(encoding="utf-8"))
    if child.returncode or not out["info.json"].exists():
        raise PartError(failed)
    with np.load(out["data.npz"]) as z:
        return json.loads(out["info.json"].read_text(encoding="utf-8")), dict(z)


# ---------------------------------------------------------------- inside the other process
def _main(work: Path) -> None:
    import gmsh
    job = json.loads((work / "gmsh_job.json").read_text(encoding="utf-8"))
    gmsh.initialize(interruptible=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.option.setString("Geometry.OCCTargetUnit", "MM")
        try:
            gmsh.model.occ.importShapes(job["step"])
            gmsh.model.occ.synchronize()
        except Exception as exc:
            raise PartError(UNREADABLE) from exc
        solids = gmsh.model.getEntities(3)
        if len(solids) > 1:
            raise PartError(f"Dosyada {len(solids)} parça var. Şimdilik tek parça açılıyor; parçayı tek başına kaydet.")
        if not solids:
            raise PartError(NO_SOLID if gmsh.model.getEntities(2) else UNREADABLE)
        sides = {abs(t): (1 if t > 0 else -1) for _, t in gmsh.model.getBoundary(solids, oriented=True)}
        info, arrays = (_read if job["do"] == "read" else _mesh)(gmsh, job, solids[0][1], sides)
        np.savez(work / "gmsh_data.npz", **arrays)
        (work / "gmsh_info.json").write_text(json.dumps(info), encoding="utf-8")
    except PartError as exc:
        (work / "gmsh_error.txt").write_text(str(exc), encoding="utf-8")
    finally:
        gmsh.finalize()


def _groups(gmsh, tags: list[int]) -> list[list[int]]:
    """CAD faces that are one to the eye: touching cylinder pieces with the same axis and radius."""
    axis, parent = {}, {t: t for t in tags}

    def root(t):
        while parent[t] != t:
            t = parent[t]
        return t

    for t in tags:
        if gmsh.model.getType(2, t) == "Cylinder":
            r = gmsh.model.getEntityProperties(2, t)[1]
            axis[t] = np.array(r[:3]), np.array(r[3:6]) / np.linalg.norm(r[3:6]), float(r[6])
    by_edge: dict[int, list[int]] = {}
    for t in axis:
        for e in gmsh.model.getAdjacencies(2, t)[1]:
            by_edge.setdefault(int(e), []).append(t)
    for ts in by_edge.values():
        for a, b in zip(ts, ts[1:]):
            (p, u, r), (q, v, s) = axis[a], axis[b]
            if abs(r - s) < 1e-4 * r and np.linalg.norm(np.cross(u, v)) < 1e-4 and np.linalg.norm(np.cross(q - p, u)) < 1e-4 * r:
                parent[max(root(a), root(b))] = min(root(a), root(b))
    out: dict[int, list[int]] = {}
    for t in tags:
        out.setdefault(root(t), []).append(t)
    return [out[k] for k in sorted(out)]


def _nodes(gmsh):
    tags, xyz, _ = gmsh.model.mesh.getNodes()
    index = np.zeros(int(tags.max()) + 1, int)
    index[tags.astype(int)] = np.arange(len(tags))
    return index, xyz.reshape(-1, 3)


def _read(gmsh, job, solid: int, sides: dict[int, int]):
    box = np.array(gmsh.model.occ.getBoundingBox(3, solid))
    gmsh.option.setNumber("Mesh.MeshSizeMax", float(np.linalg.norm(box[3:] - box[:3])) / 12)
    gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 48)
    try:
        gmsh.model.mesh.generate(2)
    except Exception as exc:
        raise PartError(NO_MESH) from exc
    index, xyz = _nodes(gmsh)
    groups = _groups(gmsh, sorted(sides))
    faces, tris, owner = [], [], []
    for i, tags in enumerate(groups, start=1):
        t = np.vstack([index[gmsh.model.mesh.getElementsByType(2, k)[1].astype(int)].reshape(-1, 3)[:, ::sides[k]]
                       for k in tags])
        if not len(t):
            raise PartError(NO_MESH)
        faces.append(asdict(_describe(gmsh, i, tags, xyz[t])))
        tris.append(t)
        owner.append(np.full(len(t), i))
    t = np.vstack(tris)
    p = xyz[t]
    if np.einsum("ij,ij->", p[:, 0], np.cross(p[:, 1], p[:, 2])) < 0:
        raise PartError("Parçanın yüzeyleri ters yönlü kaydedilmiş, içi dışı ayırt edilemiyor. CAD programından yeniden kaydet.")
    # the box is exact on planes and cylinders but far too large around free-form faces; the drawn points are never outside
    drawn = np.concatenate([p.min(axis=(0, 1)), p.max(axis=(0, 1))])
    box = np.where(abs(box - drawn) <= 0.01 * np.linalg.norm(drawn[3:] - drawn[:3]), box, drawn)
    size = box[3:] - box[:3]
    keep, new = np.unique(t, return_inverse=True)
    return ({"size": size.tolist(), "low": box[:3].tolist(), "volume": gmsh.model.occ.getMass(3, solid),
             "area": sum(f["area"] for f in faces), "faces": faces},
            {"points": xyz[keep], "tris": new.reshape(-1, 3), "tri_face": np.concatenate(owner)})


def _describe(gmsh, i: int, tags: list[int], p: np.ndarray) -> Face:
    """`p`: (m, 3, 3) corners of its triangles, facing out."""
    cross = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    each = np.linalg.norm(cross, axis=1)
    center = np.einsum("i,ij->j", each, p.mean(axis=1)) / each.sum()
    area = float(sum(gmsh.model.occ.getMass(2, k) for k in tags))
    kind, dims, normal = "curved", [], None
    what = gmsh.model.getType(2, tags[0])
    if what == "Plane":
        n = cross.sum(axis=0)
        normal = n / np.linalg.norm(n)
        side = max(_straight(gmsh, tags), key=np.linalg.norm, default=None)
        u = side if side is not None else np.cross(normal, np.eye(3)[np.argmin(np.abs(normal))])
        u = u / np.linalg.norm(u)
        flat = p.reshape(-1, 3) @ np.c_[u, np.cross(normal, u)]
        kind, dims = "plane", sorted(np.ptp(flat, axis=0).tolist(), reverse=True)
    elif what == "Cylinder":
        r = np.array(gmsh.model.getEntityProperties(2, tags[0])[1])
        axis, radius = r[3:6] / np.linalg.norm(r[3:6]), float(r[6])
        out = p.mean(axis=1) - r[:3]
        out -= np.outer(out @ axis, axis)
        convex = np.einsum("ij,ij->", cross, out) > 0
        around = area / (radius * float(np.ptp(p.reshape(-1, 3) @ axis)))  # angle it covers, a little less where it is cut
        if around > 1.6 * np.pi:
            kind, dims = ("cylinder" if convex else "hole"), [2 * radius]
        else:
            kind, dims = ("outer" if convex else "inner"), [radius]
    return Face(i, [int(k) for k in tags], kind, [round(float(d), 4) for d in dims], area,
                None if normal is None else normal.tolist(), center.tolist())


def _straight(gmsh, tags: list[int]) -> list[np.ndarray]:
    """The straight edges of plane faces, as vectors."""
    out = []
    for t in tags:
        for e in gmsh.model.getAdjacencies(2, t)[1]:
            if gmsh.model.getType(1, int(e)) == "Line":
                ends = gmsh.model.getBoundary([(1, int(e))], oriented=False)
                if len(ends) == 2:
                    a, b = (np.array(gmsh.model.getValue(0, k, [])) for _, k in ends)
                    out.append(b - a)
    return out


def _mesh(gmsh, job, solid: int, sides: dict[int, int]):
    opt = gmsh.option.setNumber
    opt("Mesh.MeshSizeMax", job["size"])
    opt("Mesh.MeshSizeFromCurvature", job["curvature"])
    opt("Mesh.ElementOrder", 2)
    opt("Mesh.HighOrderOptimize", 2)
    field = gmsh.model.mesh.field
    balls = []
    for x, y, z, radius, size in job["balls"]:
        f = field.add("Ball")
        for k, v in dict(XCenter=x, YCenter=y, ZCenter=z, Radius=radius, Thickness=radius, VIn=size, VOut=job["size"]).items():
            field.setNumber(f, k, v)
        balls.append(f)
    if balls:
        least = field.add("Min")
        field.setNumbers(least, "FieldsList", balls)
        field.setAsBackgroundMesh(least)
    tets = None
    for linear in (0, 1):  # a curved element turned inside out: once more with straight edges
        opt("Mesh.SecondOrderLinear", linear)
        try:
            gmsh.model.mesh.clear()
            gmsh.model.mesh.generate(3)
        except Exception as exc:
            if linear:
                raise PartError(NO_MESH) from exc
            continue
        tags, tets = gmsh.model.mesh.getElementsByType(11)
        if len(tags) and min(gmsh.model.mesh.getElementQualities(tags, "minSJ")) > 0:
            break
    else:
        raise PartError(NO_MESH)
    index, xyz = _nodes(gmsh)
    tets = index[tets.astype(int)].reshape(-1, 10)
    keep, new = np.unique(tets, return_inverse=True)
    place = np.full(len(xyz), -1)
    place[keep] = np.arange(len(keep))
    tets = new.reshape(-1, 10)[:, [0, 1, 2, 3, 4, 5, 6, 7, 9, 8]]  # Gmsh numbers the last two midsides the other way
    xyz = xyz[keep]
    groups = _groups(gmsh, sorted(sides))
    arrays = {"xyz": xyz, "tets": tets}
    inner = _opposite(tets)
    for i, ts in enumerate(groups, start=1):
        f = np.vstack([place[index[gmsh.model.mesh.getElementsByType(9, k)[1].astype(int)]].reshape(-1, 6) for k in ts])
        if not len(f) or f.min() < 0:
            raise PartError(NO_MESH)
        arrays[f"face_{i}"] = _outward(xyz, f, inner)
    return {"ids": list(range(1, len(groups) + 1))}, arrays


def _key(corners: np.ndarray, n: int) -> np.ndarray:
    a, b, c = np.sort(corners.astype(np.int64), axis=1).T
    return (a * n + b) * n + c


def _opposite(tets: np.ndarray):
    """Sorted keys of every tet face and the corner on its other side."""
    n = int(tets.max()) + 1
    keys = np.concatenate([_key(tets[:, [i for i in range(4) if i != k]], n) for k in range(4)])
    other = np.concatenate([tets[:, k] for k in range(4)])
    order = np.argsort(keys)
    return n, keys[order], other[order]


def _outward(xyz: np.ndarray, f: np.ndarray, inner) -> np.ndarray:
    n, keys, other = inner
    at = np.searchsorted(keys, _key(f[:, :3], n))
    if (at >= len(keys)).any() or (keys[at] != _key(f[:, :3], n)).any():
        raise PartError(NO_MESH)  # a surface triangle that no element stands on
    a, b, c, d = xyz[f[:, 0]], xyz[f[:, 1]], xyz[f[:, 2]], xyz[other[at]]
    turned = np.einsum("ij,ij->i", np.cross(b - a, c - a), d - a) > 0
    f = f.copy()
    f[turned] = f[turned][:, [0, 2, 1, 5, 4, 3]]
    return f


if __name__ == "__main__":
    _main(Path(sys.argv[1]))
