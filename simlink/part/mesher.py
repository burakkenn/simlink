"""Reads a STEP part and meshes it with Gmsh, the only file that imports Gmsh.

Gmsh runs in a process of its own (`python -m simlink.part.mesher`): a broken file can end that process but never
SimLink, and a stop ends it at once. Everything is in mm. A face here is what a person sees as one: the halves a
CAD program splits a hole into are joined."""
from __future__ import annotations

import importlib.util
import json
import queue
import subprocess
import sys
import threading
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

from simlink.part.resize import NO_FIT, NoFit, Shape, reach, surface, fits

MAX_BYTES = 50 * 1024 * 1024
READ_SECONDS, MESH_SECONDS = 60, 300
REPO = Path(__file__).resolve().parents[2]
NO_GMSH = ("STEP dosyası açmak için Gmsh gerekli, ama kurulu değil. SimLink klasöründe şu komutu çalıştır: "
           ".venv\\Scripts\\python.exe -m pip install -r requirements.txt")
UNREADABLE = "Bu dosya okunamadı. STEP (.step, .stp) dosyası olduğunu ve bozuk olmadığını kontrol et."
NO_SOLID = "Bu dosyada katı gövde yok, yalnızca yüzeyler var. CAD programından katı parça olarak kaydet."
MAX_BODIES = 30
NO_SPLIT = "Parçaların birbirine değdiği yerler ayrılamadı. Montajı CAD programından yeniden kaydet."
NO_MESH = "Parçaya ağ örülemedi. Çok küçük yuvarlatmaları, yazıları ve ince ayrıntıları kaldırıp yeniden dene."
READ_SLOW = "Bu parça çok karmaşık: dosya {s} saniyede okunamadı. Parçayı sadeleştirip yeniden dene."
NO_SIZE = "Bu ölçüyle parça oluşturulamadı. Ölçüyü değiştirip yeniden dene."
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
    body: int = 1


@dataclass
class Body:
    """One solid of an assembly."""
    id: int  # from 1
    name: str  # as in the file; "": it has none
    same: int  # the first body with the same shape
    volume: float
    area: float
    size: list[float]


@dataclass
class Pair:
    """Two bodies that share a surface."""
    a: int
    b: int  # the higher one
    area: float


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
    bodies: list[Body] = field(default_factory=list)  # empty: a run of before there were assemblies
    pairs: list[Pair] = field(default_factory=list)
    lapped: bool = False  # some bodies were inside each other
    put: bool = False  # other sizes than in the file were put on it (resize.py): its faces keep the numbers of the file's

    @property
    def diagonal(self) -> float:
        return float(np.linalg.norm(self.size))

    @property
    def many(self) -> bool:
        return len(self.bodies) > 1

    def face(self, i: int) -> Face | None:
        return next((f for f in self.faces if f.id == i), None)


@dataclass
class Mesh:
    xyz: np.ndarray  # (n, 3)
    tets: np.ndarray  # (k, 10) in ANSYS's SOLID187 order, from 0
    faces: dict[int, np.ndarray]  # face id -> (m, 6) facing out, corners first
    of: np.ndarray | None = None  # (k,) the body of every element, in an assembly
    seams: dict[tuple[int, int], np.ndarray] = field(default_factory=dict)  # two bodies -> (m, 6) triangles between them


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
    return _part(info, a)


def mesh_part(step: Path, work: Path, size: float, curvature: int, balls=(), stop=None, faces=None) -> Mesh:
    """`size`: largest element, mm; `curvature`: elements around a full turn; `balls`: (x, y, z, radius, size) places
    with smaller elements; `faces`: those of a part with other sizes, as it was read."""
    job = {"do": "mesh", "step": str(step), "size": float(size), "curvature": int(curvature),
           "balls": [[float(v) for v in b] for b in balls]}
    if faces:
        job["groups"] = [f.tags for f in faces]
    info, a = _run(job, work, MESH_SECONDS, MESH_SLOW, NO_MESH, stop)
    return Mesh(a["xyz"], a["tets"], {k: a[f"face_{i}"] for i, k in zip(info["ids"], [f.id for f in faces] if faces else info["ids"], strict=True)}, a.get("of"),
                {(p, q): a[f"seam_{p}_{q}"] for p, q in info["seams"]})


class Bench:
    """A Gmsh process that stays: it has one part open and puts other sizes on it while a slider moves."""

    def __init__(self, step: Path, part: Part, work: Path):
        if not available():
            raise PartError(NO_GMSH)
        self.work = Path(work).resolve()
        self.work.mkdir(parents=True, exist_ok=True)
        self._lock, self._said = threading.Lock(), queue.Queue()
        self._child = subprocess.Popen([sys.executable, "-m", "simlink.part.mesher", "--bench"], cwd=REPO, stdin=subprocess.PIPE,
                                       stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        threading.Thread(target=self._listen, daemon=True).start()
        try:
            self._ask({"do": "open", "step": str(Path(step).resolve()), "faces": [asdict(f) for f in part.faces]})
        except BaseException:
            self.close()
            raise

    def _listen(self) -> None:
        for line in self._child.stdout:
            if line.startswith("{"):
                self._said.put(json.loads(line))
        self._said.put(None)

    def _ask(self, job: dict) -> dict:
        with self._lock:
            try:
                self._child.stdin.write(json.dumps(job) + "\n")
                self._child.stdin.flush()
                said = self._said.get(timeout=READ_SECONDS)
            except (OSError, ValueError, queue.Empty):
                said = None
            if said is None:
                self.close()
                raise PartError(NO_SIZE)
        if "error" in said:
            raise PartError(said["error"])
        return said

    @property
    def open(self) -> bool:
        return self._child.poll() is None

    def put(self, sizes: dict[str, float], step: Path) -> tuple[Part, dict]:
        """The part with these sizes, also written to `step`, and more: `edges` that can be rounded, `made`: faces of new roundings -> their keys."""
        data = self.work / "bench.npz"
        info = self._ask({"do": "put", "sizes": sizes, "out": str(Path(step).resolve()), "data": str(data)})
        with np.load(data) as z:
            a = dict(z)
        more = {k: info.pop(k) for k in ("edges", "made")}
        return _part(info, a), more

    def reach(self, sizes: dict[str, float], keys: list[str]) -> tuple[float, float]:
        said = self._ask({"do": "reach", "sizes": sizes, "keys": keys})
        return said["low"], said["high"]

    def fits(self, sizes: dict[str, float], keys: list[str], values: list[float]) -> list[bool]:
        """Which of these values the keys can have, the others as in `sizes`."""
        return self._ask({"do": "fits", "sizes": sizes, "keys": keys, "values": values})["fits"]

    def compare(self, old: Path, new: Path, look: np.ndarray, u: np.ndarray, v: np.ndarray) -> dict:
        """What `new` has more (`add`) and less (`gone`) than `old`, as loose triangles (n, 3, 3), and both cut square to
        `look`: `old`, `new`, `plus`, `minus`: outlines in the directions u, v. What Gmsh cannot make is left out."""
        data = self.work / "compare.npz"
        said = self._ask({"do": "compare", "old": str(Path(old).resolve()), "new": str(Path(new).resolve()), "data": str(data), "axes": [list(map(float, q)) for q in (look, u, v)]})
        with np.load(data) as z:
            return {**said["cut"], **dict(z)}

    def close(self) -> None:
        if self._child.poll() is None:
            self._child.kill()
            self._child.wait()


def _part(info: dict, a: dict) -> Part:
    faces = [Face(**f) for f in info.pop("faces")]
    bodies, pairs = [Body(**b) for b in info.pop("bodies")], [Pair(**p) for p in info.pop("pairs")]
    return Part(faces=faces, bodies=bodies, pairs=pairs, points=a["points"], tris=a["tris"], tri_face=a["tri_face"], **info)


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
        if len(solids) > MAX_BODIES:
            raise PartError(f"Dosyada {len(solids)} parça var, en fazla {MAX_BODIES} parça açılabilir. Küçük parçaları çıkarıp yeniden kaydet.")
        if not solids:
            raise PartError(NO_SOLID if gmsh.model.getEntities(2) else UNREADABLE)
        info, arrays = (_read if job["do"] == "read" else _mesh)(gmsh, job, _split(gmsh, [t for _, t in solids]))
        np.savez(work / "gmsh_data.npz", **arrays)
        (work / "gmsh_info.json").write_text(json.dumps(info), encoding="utf-8")
    except PartError as exc:
        (work / "gmsh_error.txt").write_text(str(exc), encoding="utf-8")
    finally:
        gmsh.finalize()


def _bench() -> None:
    """Answers one line of JSON with another until its input ends."""
    import gmsh
    gmsh.initialize(interruptible=False)
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.option.setString("Geometry.OCCTargetUnit", "MM")
    shape, kinds = None, {}

    def grouped(tags):
        return _groups(gmsh, tags, True, shape.two())

    for line in sys.stdin:
        job = json.loads(line)
        try:
            if job["do"] == "open":
                shape, kinds = Shape(gmsh, job["step"], job["faces"]), {f["id"]: f["kind"] for f in job["faces"]}
                said = {"ok": True}
            elif job["do"] == "reach":
                low, high = reach(shape, job["sizes"], job["keys"], grouped)
                said = {"low": low, "high": high}
            elif job["do"] == "fits":
                said = {"fits": [fits(shape, {**job["sizes"], **dict.fromkeys(job["keys"], v)}, grouped) for v in job["values"]]}
            elif job["do"] == "compare":
                said = _compare(gmsh, job)
            else:
                said = _put(gmsh, shape, kinds, job)
        except (NoFit, PartError) as exc:
            said = {"error": str(exc)}
        except Exception:  # noqa: BLE001 — Gmsh raises bare ones
            said = {"error": NO_SIZE}
        print(json.dumps(said), flush=True)
    gmsh.finalize()


def _put(gmsh, shape: Shape, kinds: dict[int, str], job: dict) -> dict:
    """What is read back is the file that was written, so that meshing it later meets the same faces in the same order."""
    shape.put(job["sizes"])
    gmsh.write(job["out"])
    gmsh.clear()
    gmsh.model.occ.importShapes(job["out"])
    gmsh.model.occ.synchronize()
    s = _split(gmsh, [t for _, t in gmsh.model.getEntities(3)])
    groups = _groups(gmsh, sorted(s.outer[0]), True, shape.two())
    ids, edges = shape.numbers(groups), shape.marks()
    info, arrays = _read(gmsh, {"groups": groups}, s)
    for f, i in zip(info["faces"], ids, strict=True):
        f["id"] = i
        if i in kinds and f["kind"] != kinds[i]:
            raise NoFit(NO_FIT)
    arrays["tri_face"] = np.array(ids)[arrays["tri_face"] - 1]
    np.savez(job["data"], **arrays)
    return {**info, "put": True, "edges": edges, "made": {str(i): k for i, k in shape.named.items()}}


def _compare(gmsh, job: dict) -> dict:
    occ, model = gmsh.model.occ, gmsh.model
    look, u, v = np.array(job["axes"])

    def read(path):
        return [q for q in occ.importShapes(path) if q[0] == 3]

    def left(a, b):
        return [q for q in occ.cut(a, b)[0] if q[0] == 3]

    kept, places = {}, []
    for name, a, b in (("add", "new", "old"), ("gone", "old", "new")):
        try:
            gmsh.clear()
            was = read(job[a])
            whole = sum(occ.getMass(*q) for q in was)
            some = left(was, read(job[b]))
            occ.synchronize()
            if not some or sum(occ.getMass(*q) for q in some) < 1e-8 * whole:
                continue
            low, high = _box(gmsh)
            gmsh.option.setNumber("Mesh.MeshSizeMax", float(np.linalg.norm(high - low)) / 4)
            gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 28)
            model.mesh.generate(2)
            tags, xyz, _ = model.mesh.getNodes()
            at = np.zeros((int(tags.max()) + 1, 3))
            at[tags.astype(int)] = xyz.reshape(-1, 3)
            kept[name] = at[model.mesh.getElementsByType(2)[1].astype(int)].reshape(-1, 3, 3).astype("f4")
            places.append(np.array([kept[name].reshape(-1, 3) @ look]))
        except Exception:  # noqa: BLE001 — the page shows the change without it
            continue
    np.savez(job["data"], **kept)
    try:
        return {"cut": _cuts(gmsh, job, places, look, u, v, read, left) if places else {}}
    except Exception:  # noqa: BLE001
        return {"cut": {}}


def _box(gmsh) -> np.ndarray:
    return np.array(gmsh.model.getBoundingBox(-1, -1)).reshape(2, 3)


def _cuts(gmsh, job, places, look, u, v, read, left) -> dict:
    occ, model = gmsh.model.occ, gmsh.model
    gmsh.clear()
    old, new = read(job["old"]), read(job["new"])
    solids = {"old": old, "new": new, "plus": left(occ.copy(new), occ.copy(old)), "minus": left(occ.copy(old), occ.copy(new))}
    occ.synchronize()
    low, high = _box(gmsh)
    long, middle = float(np.linalg.norm(high - low)), (low + high) / 2
    reach = [(float(p.min()), float(p.max())) for p in places]
    best = None
    for share in (0.5, 0.3, 0.7, 0.12, 0.88):  # where it shows every change with the fewest holes in the way
        a, b = max(q[0] for q in reach), min(q[1] for q in reach)
        if a >= b:
            a, b = reach[0]
        foot = middle + (a + share * (b - a) - middle @ look) * look
        p = [occ.addPoint(*(foot + long * (i * u + j * v))) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        sheet = occ.addPlaneSurface([occ.addCurveLoop([occ.addLine(p[i], p[(i + 1) % 4]) for i in range(4)])])
        out = {}
        for name, bodies in solids.items():
            got = occ.intersect([(2, sheet)], bodies, removeObject=False, removeTool=False)[0] if bodies else []
            occ.synchronize()
            out[name] = [w for d, t in got if d == 2 for w in _outline(gmsh, t, u, v, 1e-5 * long)]
        seen = sum(bool(out[k]) for k, some in (("plus", solids["plus"]), ("minus", solids["minus"])) if some)
        rank = -seen, len(out["old"]) + len(out["new"])
        if seen and (best is None or rank < best[0]):
            best = rank, out
    return best[1] if best else {}


def _outline(gmsh, t: int, u, v, eps: float) -> list[list[list[float]]]:
    """The closed lines around a flat face."""
    model, pieces, out = gmsh.model, [], []
    for _, c in model.getBoundary([(2, t)], oriented=False):
        (a,), (b,) = model.getParametrizationBounds(1, c)
        q = np.array(model.getValue(1, c, np.linspace(a, b, 2 if model.getType(1, c) == "Line" else 25))).reshape(-1, 3)
        pieces.append(np.c_[q @ u, q @ v])
    while pieces:
        run = pieces.pop(0)
        while np.linalg.norm(run[0] - run[-1]) > eps:
            i = min(range(len(pieces)), key=lambda k: min(np.linalg.norm(pieces[k][0] - run[-1]), np.linalg.norm(pieces[k][-1] - run[-1])))
            q = pieces.pop(i)
            q = q if np.linalg.norm(q[0] - run[-1]) <= np.linalg.norm(q[-1] - run[-1]) else q[::-1]
            if np.linalg.norm(q[0] - run[-1]) > 10 * eps:
                raise ValueError("open")
            run = np.vstack([run, q[1:]])
        out.append(np.round(run, 3).tolist())
    return out


@dataclass
class _Solids:
    bodies: list[Body]
    volumes: list[list[int]]  # of every body
    outer: list[dict[int, int]]  # per body: CAD face -> 1 or -1, its direction
    seams: dict[tuple[int, int], list[int]]
    lapped: bool


def _split(gmsh, solids: list[int]) -> _Solids:
    """The bodies of the file, cut where they touch, so that both sides have the very same surface there."""
    occ, model = gmsh.model.occ, gmsh.model
    names = [model.getEntityName(3, t).split("/")[-1].strip() for t in solids]
    names = ["" if n.startswith("Open CASCADE") else n for n in names]
    volumes, lapped = [[t] for t in solids], False
    same = list(range(len(solids)))
    if len(solids) > 1:
        skin = [sum(occ.getMass(2, f) for _, f in model.getBoundary([(3, t)], oriented=False)) for t in solids]
        shape = [np.array([occ.getMass(3, t), a, *np.linalg.eigvalsh(np.array(occ.getMatrixOfInertia(3, t)).reshape(3, 3))]) for t, a in zip(solids, skin)]
        same = []
        for i, s in enumerate(shape):  # compared with the first of each kind only
            same.append(next((j for j in range(i) if same[j] == j and np.allclose(shape[j], s, rtol=1e-4, atol=0)), i))
        try:
            _, came = occ.fragment([(3, t) for t in solids], [])
            occ.synchronize()
        except Exception as exc:
            raise PartError(NO_SPLIT) from exc
        pieces = [[t for d, t in c if d == 3] for c in came[:len(solids)]]
        volumes = [[] for _ in solids]
        for t in sorted({t for c in pieces for t in c}):
            of = [i for i, c in enumerate(pieces) if t in c]
            lapped |= len(of) > 1
            volumes[min(of, key=lambda i: (shape[i][0], i))].append(t)  # what two of them claim goes to the smaller one
        if not all(volumes):
            raise PartError("Dosyada üst üste duran iki parça var. Fazla olanı çıkarıp yeniden kaydet.")
    owners: dict[int, list[tuple[int, int]]] = {}
    for i, ts in enumerate(volumes):
        for t in ts:
            for _, f in model.getBoundary([(3, t)], oriented=True):
                owners.setdefault(abs(f), []).append((i, 1 if f > 0 else -1))
    outer: list[dict[int, int]] = [{} for _ in solids]
    seams: dict[tuple[int, int], list[int]] = {}
    for f, who in sorted(owners.items()):
        if len(who) == 1:
            outer[who[0][0]][f] = who[0][1]
        elif who[0][0] != who[1][0]:
            a, b = sorted((who[0][0], who[1][0]))
            seams.setdefault((a + 1, b + 1), []).append(f)
    bodies = []
    for i, ts in enumerate(volumes):
        box = np.array([occ.getBoundingBox(3, t) for t in ts])
        faces = [*outer[i], *(f for pair, fs in seams.items() if i + 1 in pair for f in fs)]
        bodies.append(Body(i + 1, names[i], same[i] + 1, sum(occ.getMass(3, t) for t in ts), sum(occ.getMass(2, f) for f in faces),
                           (box[:, 3:].max(axis=0) - box[:, :3].min(axis=0)).tolist()))
    return _Solids(bodies, volumes, outer, dict(sorted(seams.items())), lapped)


def _groups(gmsh, tags: list[int], put: bool = False, two=lambda a, b: False) -> list[list[int]]:
    """CAD faces that are one to the eye: touching cylinder pieces with the same axis and radius.
    `put`: other sizes were put on it: also touching pieces of one plane, as they are left behind where a face was moved,
    but not those that are `two` in the file already (resize.Shape.two)."""
    axis, plane, parent = {}, {}, {t: t for t in tags}

    def root(t):
        while parent[t] != t:
            t = parent[t]
        return t

    for t in tags:
        what, at, d, r = surface(gmsh, t) if put or gmsh.model.getType(2, t) == "Cylinder" else ("", None, None, 0)
        if what == "Cylinder":
            axis[t] = at, d, r
        elif what == "Plane":
            plane[t] = at, d
    by_edge: dict[int, list[int]] = {}
    for t in (*axis, *plane):
        for e in gmsh.model.getAdjacencies(2, t)[1]:
            by_edge.setdefault(int(e), []).append(t)
    for ts in by_edge.values():
        for a, b in zip(ts, ts[1:]):
            if two(a, b):
                continue
            if a in plane and b in plane:
                (p, u), (q, v) = plane[a], plane[b]
                if np.linalg.norm(np.cross(u, v)) < 1e-6 and abs((q - p) @ u) < 1e-4:
                    parent[max(root(a), root(b))] = min(root(a), root(b))
            if a in plane or b in plane:
                continue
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


def _read(gmsh, job, s: _Solids):
    box = np.array([gmsh.model.occ.getBoundingBox(3, t) for ts in s.volumes for t in ts])
    box = np.concatenate([box[:, :3].min(axis=0), box[:, 3:].max(axis=0)])
    gmsh.option.setNumber("Mesh.MeshSizeMax", float(np.linalg.norm(box[3:] - box[:3])) / 12)
    gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 48)
    try:
        gmsh.model.mesh.generate(2)
    except Exception as exc:
        raise PartError(NO_MESH) from exc
    index, xyz = _nodes(gmsh)
    groups = [(b, sides, tags) for b, sides in enumerate(s.outer, start=1) for tags in job.get("groups") or _groups(gmsh, sorted(sides))]
    faces, tris, owner = [], [], []
    for i, (body, sides, tags) in enumerate(groups, start=1):
        t = np.vstack([index[gmsh.model.mesh.getElementsByType(2, k)[1].astype(int)].reshape(-1, 3)[:, ::sides[k]]
                       for k in tags])
        if not len(t):
            raise PartError(NO_MESH)
        faces.append({**asdict(_describe(gmsh, i, tags, xyz[t])), "body": body})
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
    return ({"size": size.tolist(), "low": box[:3].tolist(), "volume": sum(b.volume for b in s.bodies),
             "area": sum(b.area for b in s.bodies), "faces": faces, "bodies": [asdict(b) for b in s.bodies], "lapped": s.lapped,
             "pairs": [asdict(Pair(a, b, sum(gmsh.model.occ.getMass(2, f) for f in fs))) for (a, b), fs in s.seams.items()]},
            {"points": xyz[keep], "tris": new.reshape(-1, 3), "tri_face": np.concatenate(owner)})


def _describe(gmsh, i: int, tags: list[int], p: np.ndarray) -> Face:
    """`p`: (m, 3, 3) corners of its triangles, facing out."""
    cross = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    each = np.linalg.norm(cross, axis=1)
    center = np.einsum("i,ij->j", each, p.mean(axis=1)) / each.sum()
    area = float(sum(gmsh.model.occ.getMass(2, k) for k in tags))
    kind, dims, normal = "curved", [], None
    what, at, axis, radius = surface(gmsh, tags[0])
    if what == "Plane":
        n = cross.sum(axis=0)
        normal = n / np.linalg.norm(n)
        side = max(_straight(gmsh, tags), key=np.linalg.norm, default=None)
        u = side if side is not None else np.cross(normal, np.eye(3)[np.argmin(np.abs(normal))])
        u = u / np.linalg.norm(u)
        flat = p.reshape(-1, 3) @ np.c_[u, np.cross(normal, u)]
        kind, dims = "plane", sorted(np.ptp(flat, axis=0).tolist(), reverse=True)
    elif what == "Cylinder":
        out = p.mean(axis=1) - at
        out -= np.outer(out @ axis, axis)
        convex = np.einsum("ij,ij->", cross, out) > 0
        if _around(p - at, axis) > 1.6 * np.pi:
            kind, dims = ("cylinder" if convex else "hole"), [2 * radius]
        else:
            kind, dims = ("outer" if convex else "inner"), [radius]
    return Face(i, [int(k) for k in tags], kind, [round(float(d), 4) for d in dims], area,
                None if normal is None else normal.tolist(), center.tolist())


def _around(p: np.ndarray, axis: np.ndarray) -> float:
    """The angle around `axis`, which goes through 0, that these triangles cover together. Their area would not do: a hole
    drilled at an angle, or one that ends in a round face, is not equally long on all sides."""
    e1 = np.cross(axis, np.eye(3)[np.abs(axis).argmin()])
    turn = np.arctan2(p @ np.cross(axis, e1 / np.linalg.norm(e1)), p @ (e1 / np.linalg.norm(e1)))
    off = (turn - turn[:, :1] + np.pi) % (2 * np.pi) - np.pi  # from its first corner, the short way
    low, wide = turn[:, 0] + off.min(axis=1), np.ptp(off, axis=1)
    order, sum_ = np.argsort(low % (2 * np.pi)), 0.0
    end = float((low % (2 * np.pi) + wide).max()) - 2 * np.pi  # what goes on past the start
    for a, w in zip((low % (2 * np.pi))[order], wide[order]):
        if a + w > end:
            sum_, end = sum_ + a + w - max(a, end), a + w
    return min(sum_, 2 * np.pi)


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


def _mesh(gmsh, job, s: _Solids):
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
        each = [[gmsh.model.mesh.getElementsByType(11, t) for t in ts] for ts in s.volumes]
        tags, tets = (np.concatenate([e[k] for es in each for e in es]) for k in (0, 1))
        of = np.concatenate([np.full(len(e[0]), b) for b, es in enumerate(each, start=1) for e in es])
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
    groups = job.get("groups") or [tags for sides in s.outer for tags in _groups(gmsh, sorted(sides))]
    arrays = {"xyz": xyz, "tets": tets}
    inner = _opposite(tets)

    def triangles(ts):
        f = np.vstack([place[index[gmsh.model.mesh.getElementsByType(9, k)[1].astype(int)]].reshape(-1, 6) for k in ts])
        if not len(f) or f.min() < 0:
            raise PartError(NO_MESH)
        return f

    for i, ts in enumerate(groups, start=1):
        arrays[f"face_{i}"] = _outward(xyz, triangles(ts), inner)
    if len(s.bodies) > 1:
        arrays["of"] = of
        for (a, b), ts in s.seams.items():
            arrays[f"seam_{a}_{b}"] = triangles(ts)
    return {"ids": list(range(1, len(groups) + 1)), "seams": [list(k) for k in s.seams]}, arrays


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
    _bench() if sys.argv[1] == "--bench" else _main(Path(sys.argv[1]))
