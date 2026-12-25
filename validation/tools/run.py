"""The four tools above a solved part against separate ANSYS solves: python validation/tools/run.py live|many|doctor|fresh [PART...]
Without ANSYS: run.py faces, run.py again before COMMIT, run.py again after

Needs a licence (İTÜ VPN) and Node. One JSON per part in validation/tools/raw (not in git), which report.py turns into
the tables. A part that already has its file is skipped, so a stopped run goes on where it was."""
from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
from ansys.mapdl.core import launch_mapdl
from scipy.spatial import cKDTree

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO), str(REPO / "tests")]

from parts import make  # noqa: E402

from simlink import runner, scene3d  # noqa: E402
from simlink.part import doctor, live, many  # noqa: E402
from simlink.part.loads import G, Load, Pin, Weight, nodal_forces, weight_forces  # noqa: E402
from simlink.part.mesher import Bench, PartError, read_part  # noqa: E402
from simlink.part.template import AWAY, PartMaterial, PartTemplate, Setup  # noqa: E402
from simlink.session import start_mapdl  # noqa: E402
from simlink.templates.base import CaseError, ConvergenceError  # noqa: E402

HERE = Path(__file__).resolve().parent
RAW = Path(os.environ.get("SL_RAW", HERE / "raw"))  # another folder keeps an earlier round as it was
SEED, WAYS, PARTS = 20261225, 40, 30
NEW = 20261226  # directions for the corrected detective, which nobody looked at while it was corrected
STEEL, ALU = PartMaterial(210000, 0.30, 250, 7.85), PartMaterial(70000, 0.33, 250, 2.7)
ALL = ("bracket", "bolts", "corner", "rod", "plate", "clamp")
OF = {"live": ALL, "fresh": ALL, "many": ("bracket", "corner", "clamp"), "doctor": ("bracket", "bolts", "corner")}


class Fine(PartTemplate):
    """Another mesh: fine everywhere, and nothing known of where the app refined."""
    first_size, curvature = 1 / 42, 34


class Kept:
    """One ANSYS for everything: a study must not close it."""

    def __init__(self, m):
        self._m = m

    def __getattr__(self, name):
        return (lambda *a, **k: None) if name in ("exit", "_mapdl_process") else getattr(self._m, name)


def flat(part, axis, at, ok=lambda c: True):
    return next(f.id for f in part.faces if f.normal and abs(f.normal[axis]) > 0.99 and abs(f.center[axis] - at) < 1e-3 and ok(f.center))


def hole(part, d):
    return [f.id for f in part.faces if f.kind == "hole" and abs(f.dims[0] - d) < 0.01]


def setup_of(name: str, work: Path):
    """The part, what holds it and what pulls on it: 1000 N down in the solve that the app starts from."""
    step = REPO.parent / "step-ornekleri" / "biyel-kolu-yuvarlak.step" if name == "rod" else make({"bolts": "bracket", "corner": "round"}.get(name, name), work / f"{name}.step")
    part = read_part(step, work)
    held, pulled = {"bracket": lambda: ([flat(part, 0, 0)], hole(part, 12)[0]), "bolts": lambda: (hole(part, 9), hole(part, 12)[0]),
                    "corner": lambda: ([flat(part, 0, 0)], flat(part, 0, 60)), "rod": lambda: (hole(part, 36), hole(part, 18)[0]),
                    "plate": lambda: ([flat(part, 0, -100)], flat(part, 0, 100)),
                    "clamp": lambda: ([flat(part, 0, 60, lambda c: c[2] < 40)], flat(part, 0, 60, lambda c: c[2] > 40))}[name]()
    return step, part, Setup(STEEL, held, [Load(pulled, 1000, "N", "Z", -1)])


def first(name, step, part, setup, m, work: Path):
    """The solve the app shows before any of the tools can be opened."""
    t = PartTemplate(step, part, setup, work / f"{name}_first")
    rows, folder = runner.run_study(t, [{"E": setup.material.E, "nu": setup.material.nu}], mapdl_factory=lambda: Kept(m), out_root=work / "runs")
    if rows[0].status != "tamam":
        raise SystemExit(f"{name}: {rows[0].status} {rows[0].message}")
    return rows[0], Path(folder)


def mises(s):
    x, y, z, xy, yz, xz = np.moveaxis(s, -1, 0)
    return np.sqrt(0.5 * ((x - y) ** 2 + (y - z) ** 2 + (z - x) ** 2) + 3 * (xy ** 2 + yz ** 2 + xz ** 2))


def pull(s):
    """First principal stress."""
    x, y, z, xy, yz, xz = np.moveaxis(s, -1, 0)
    return np.linalg.eigvalsh(np.stack([np.stack([x, xy, xz], -1), np.stack([xy, y, yz], -1), np.stack([xz, yz, z], -1)], -2))[..., 2]


def page(job: dict, work: Path) -> dict:
    a, b = work / "job.json", work / "said.json"
    a.write_text(json.dumps(job), encoding="utf-8")
    subprocess.run(["node", str(Path(__file__).with_name("page.mjs")), str(a), str(b)], check=True)
    return json.loads(b.read_text(encoding="utf-8"))


def places(mesh, part, setup):
    """Corner nodes, those away from the fixed faces, and the skin."""
    held = np.unique(np.concatenate([mesh.faces[i].ravel() for i in setup.fixed]))
    corners = np.unique(mesh.tets[:, :4])
    far = cKDTree(mesh.xyz[held]).query(mesh.xyz[corners])[0] > AWAY * part.diagonal
    return corners, corners[far], np.unique(scene3d._skin(mesh.xyz, {10: mesh.tets[:, :4]}))


def pushes(mesh, part, setup, ways, size=1000.0):
    normals = {f.id: f.normal for f in part.faces}
    return [nodal_forces(mesh.xyz, mesh.faces, [replace(setup.loads[0], value=size, dir="v", sign=1, way=w.tolist())], normals, frozenset(f.id for f in part.faces if f.kind == "hole"))[0] for w in ways]


def do_live(name: str, m, work: Path) -> dict:
    step, part, setup = setup_of(name, work)
    rng = np.random.default_rng(SEED + ALL.index(name))
    ways = rng.normal(size=(WAYS, 3))
    ways /= np.linalg.norm(ways, axis=1)[:, None]
    row, folder = first(name, step, part, setup, m, work)
    app = PartTemplate(step, part, setup, work / f"{name}_live")
    t0 = time.time()
    live.solve(app, m, folder, row.mesh_level)
    made = time.time() - t0
    out = {"name": name, "level": row.mesh_level, "nodes": row.outputs["nodes"], "flags": row.flags, "live_seconds": made, "ways": ways.tolist()}

    mesh = app._mesh(row.mesh_level)  # the same mesh, every direction solved as it is
    _, away, skin = places(mesh, part, setup)
    t0 = time.time()
    s, u = app.directions(m, mesh, pushes(mesh, part, setup, ways))
    out["direct_seconds"] = (time.time() - t0) / WAYS
    vm = mises(s)
    out["same"] = {"s": vm[:, away].max(axis=1).tolist(), "u": np.linalg.norm(u, axis=2).max(axis=1).tolist()}
    field = vm[:, skin].astype("<f4")

    bad = replace(setup, material=ALU)  # the app changes E only
    s2, u2 = PartTemplate(step, part, bad, work / f"{name}_alu").directions(m, mesh, pushes(mesh, part, setup, ways[:10]))
    out["alu"] = {"s": mises(s2)[:, away].max(axis=1).tolist(), "u": np.linalg.norm(u2, axis=2).max(axis=1).tolist()}
    del s, u, s2, u2

    other = Fine(step, part, setup, work / f"{name}_other")
    mesh = other._mesh(0)
    corners, away, skin = places(mesh, part, setup)
    out["other_nodes"] = len(mesh.xyz)
    s, u = other.directions(m, mesh, pushes(mesh, part, setup, ways))
    vm = mises(s)
    out["other"] = {"s": vm[:, away].max(axis=1).tolist(), "u": np.linalg.norm(u, axis=2).max(axis=1).tolist()}
    skin_away, marks, tree = np.intersect1d(skin, away), [], mesh.xyz[skin]
    out["breaks_at_edge"] = []
    for k, way in enumerate(ways):
        p = pull(s[k])
        top = skin_away[np.argmax(p[skin_away])]
        out["breaks_at_edge"].append(bool(p[np.setdiff1d(corners, away)].max() > p[top]))
        far = np.linalg.norm(tree - mesh.xyz[top], axis=1) / part.diagonal
        near = np.nonzero((far > 0.015) & (far < 0.025))[0]
        marks += [{"at": mesh.xyz[top].tolist(), "dir": way.tolist()}, {"at": tree[rng.choice(near)].tolist(), "dir": way.tolist()}]
    shutil.copy(folder / live.NAME, RAW / f"canli_{name}.json")  # to ask the page again without ANSYS
    p = np.asarray(part.points, float)
    middle = (p.min(axis=0) + np.ptp(p, axis=0) / 2).tolist()
    said = page({"live": {"file": str(folder / live.NAME), "dirs": ways.tolist(), "marks": marks,
                          "shape": {"middle": middle, "diagonal": part.diagonal, "thickness": 2 * part.volume / part.area}}}, work)
    out["shape"] = {"middle": middle, "diagonal": part.diagonal, "thickness": 2 * part.volume / part.area}
    painted = np.stack([np.frombuffer(base64.b64decode(q["field"]), "<f4") for q in said["live"]])
    out["field"] = (np.abs(painted - field).max(axis=1) / field.max(axis=1)).tolist()
    out["app"] = {k: [q[k] for q in said["live"]] for k in ("s", "u", "edge")}
    out["marks"], out["crack"], out["worst"] = marks, said["crack"], said["worst"]

    d = json.loads((folder / live.NAME).read_text(encoding="utf-8"))  # the worst direction, tried one by one
    pin = Pin(*np.array(d["pin"])) if "pin" in d else None
    i, j = live.pairs(3 if pin is None else 8)
    six, best = np.frombuffer(base64.b64decode(d["watch"]["m"]), "<f4").reshape(-1, len(i)).astype(float), 0.0
    of = lambda q: q if pin is None else pin.shares(q)  # noqa: E731
    top = lambda q: np.sqrt((six @ (np.where(i == j, 1, 2) * of(q)[:, i] * of(q)[:, j]).T).max(axis=0))  # noqa: E731
    for q in np.array_split(np.vstack([live.ball(100_000), -live.ball(100_000)]), 400):
        best = max(best, float(top(q).max()))
    out["worst_by_trying"], out["worst_said"] = best, float(top(np.array([said["worst"]]))[0])
    return out


def do_fresh(name: str, m, work: Path) -> dict:
    """The detective alone with new directions; both kinds of places: where the pull is largest and where the part yields first."""
    step, part, setup = setup_of(name, work)
    ways = np.random.default_rng(NEW + ALL.index(name)).normal(size=(WAYS, 3))
    ways /= np.linalg.norm(ways, axis=1)[:, None]
    t = Fine(step, part, setup, work / f"{name}_fresh")
    mesh = t._mesh(0)
    _, away, skin = places(mesh, part, setup)
    s, _ = t.directions(m, mesh, pushes(mesh, part, setup, ways))
    skin, marks = np.intersect1d(skin, away), []
    for k, way in enumerate(ways):
        marks += [{"at": mesh.xyz[skin[np.argmax(f(s[k])[skin])]].tolist(), "dir": way.tolist()} for f in (pull, mises)]
    return {"name": name, "ways": ways.tolist(), "marks": marks, "shape": json.loads((RAW / f"live_{name}.json").read_text(encoding="utf-8"))["shape"]}


def do_many(name: str, m, work: Path) -> dict:
    step, part, setup = setup_of(name, work)
    row, folder = first(name, step, part, setup, m, work)
    rng, bench = np.random.default_rng(SEED + 100 + ALL.index(name)), Bench(step, part, work / f"{name}_bench")
    try:
        said = many.Many(folder, work / f"{name}_sizes", part, setup, {"outputs": row.outputs}, bench.put, PartTemplate, lambda s: None, lambda: False).solve(m)
        sizes = said["sizes"]
        reach = min(min(q["at"][1] - q["at"][0], q["at"][2] - q["at"][1]) / 2 for q in sizes)  # ± mm, as spread.ts
        out = {"name": name, "s": row.outputs["s_watch"], "said": said, "reach": reach, "parts": []}
        for k in range(PARTS):
            wide = min(1.0, reach) * (1 if k < PARTS // 2 else 0.5)
            mm = [q["old"] + float(np.clip(z, -4, 4)) * wide / 2 for q, z in zip(sizes, rng.normal(size=len(sizes)))]
            put = {key: many.put_of(doctor.Change(**{f: q.get(f) for f in ("what", "keys", "face", "old", "new", "put", "axis", "other", "base")}), v) for q, v in zip(sizes, mm) for key in q["keys"]}
            one = {"wide": wide, "mm": mm, "s": None, "why": None}
            try:
                other, _ = bench.put(put, work / "one.step")
                t = PartTemplate(work / "one.step", other, replace(setup, sizes=put), work / "one")
                bad = t.validate({})
                if bad:
                    raise CaseError(bad)
                res = runner._solve_case(t, m, {"E": setup.material.E, "nu": setup.material.nu})
                if res.status == "tamam":
                    one["s"], one["flags"] = res.outputs["s_watch"], res.flags
                else:
                    one["why"] = res.message or res.status
            except (PartError, CaseError, ConvergenceError) as exc:
                one["why"] = str(exc)
            out["parts"].append(one)
            print(f"   {name} {k + 1}/{PARTS} {one['s'] and one['s'] / out['s']} {one['why'] or ''}", flush=True)
    finally:
        bench.close()
    told = page({"many": [{"sizes": sizes, "parts": [q["mm"] for q in out["parts"]]}]}, work)["many"][0]
    out["page_reach"] = told["reach"]
    for q, v in zip(out["parts"], told["s"]):
        q["app"] = v
    return out


def volume(mesh) -> float:
    return weight_forces(mesh.xyz, mesh.tets, 1.0, Weight())[1] / (1e-6 * G)


def do_doctor(name: str, m, work: Path) -> dict:
    step, part, setup = setup_of(name, work)
    row, folder = first(name, step, part, setup, m, work)
    bench = Bench(step, part, work / f"{name}_bench")
    asked = [*setup.fixed, setup.loads[0].face]
    try:
        d = doctor.Doctor(folder, work / f"{name}_cure", step, part, setup, {"outputs": row.outputs, "say": None}, bench.put, bench.compare, PartTemplate, lambda p: {}, lambda s: None, lambda: False)
        d.run(m)
        d.keep(True)
        out = {"name": name, "left_out": d.left_out, "tries": []}
        for k, q in enumerate([d.before, *d.tries]):
            if q.sizes:
                other, _ = bench.put(q.sizes, work / "again.step")
                t = Fine(work / "again.step", other, replace(setup, sizes=q.sizes), work / "again")
            else:
                other, t = part, Fine(step, part, setup, work / "again")
            o = t.solve(m, {}, 0)
            moved = [float(np.linalg.norm(np.subtract(other.face(i).center, part.face(i).center))) for i in asked]
            grown = [abs(other.face(i).area / part.face(i).area - 1) for i in asked]
            out["tries"].append({"what": [[c.what, c.old, c.new] for c in q.changes], "s": q.s, "u": q.u, "volume": q.volume, "code": q.say.get("code"), "s_again": o["s_watch"], "u_again": o["u_max"],
                                 "volume_again": volume(t._mesh(0)), "face_moved": max(moved), "face_grown": max(grown), "nodes": o["nodes"]})
            print(f"   {name} {k}: {out['tries'][-1]}", flush=True)
    finally:
        bench.close()
    return out


def faces() -> None:
    """P5, no ANSYS: do the planes of the fixed and loaded faces and the axes of their holes stay where they were?"""
    out = []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        for name in OF["doctor"]:
            step, part, setup = setup_of(name, Path(d))
            bench, asked = Bench(step, part, Path(d) / f"{name}_bench"), [*setup.fixed, setup.loads[0].face]
            try:
                edges = bench.put({}, Path(d) / "once.step")[1]["edges"]
                for c in doctor.ideas(part, setup, edges, np.array(part.points[0], float)):
                    other, _ = bench.put({k: c.put for k in c.keys}, Path(d) / "one.step")
                    off = []
                    for i in asked:
                        a, b = part.face(i), other.face(i)
                        gone = np.subtract(b.center, a.center)
                        if a.normal:
                            off += [abs(float(gone @ np.array(a.normal))), float(np.linalg.norm(np.subtract(b.normal, a.normal)))]
                        else:
                            n = doctor.Shape(part).axis(i)
                            off += [float(np.linalg.norm(gone - (gone @ n) * n)), abs(b.dims[0] - a.dims[0])]
                    out.append({"part": name, "what": [c.what, c.old, c.new], "off": max(off)})
            finally:
                bench.close()
    (RAW / "faces.json").write_text(json.dumps(out), encoding="utf-8")
    for q in out:
        print(q)


def again(name: str, commit: str = "") -> None:
    """The detective of the page as it is now, or as it was at a commit, on the same solves and marked places, without ANSYS."""
    where, web = RAW / name, HERE.parents[1] / "web/src/part"
    where.mkdir(parents=True, exist_ok=True)
    then = web / f"crack_{name}.ts"
    if commit:
        then.write_bytes(subprocess.run(["git", "show", f"{commit}:web/src/part/crack.ts"], cwd=web, check=True, capture_output=True).stdout)
    try:
        _again(where, then.stem if commit else "crack")
    finally:
        if commit:
            then.unlink()


def _again(where: Path, crack: str) -> None:
    for path in [*sorted(RAW.glob("live_*.json")), *sorted(RAW.glob("fresh_*.json"))]:
        d = json.loads(path.read_text(encoding="utf-8"))
        said = page({"live": {"file": str(RAW / f"canli_{d['name']}.json"), "dirs": d["ways"][:1], "marks": d["marks"], "shape": d["shape"], "crack": crack}}, where)
        (where / path.name).write_text(json.dumps({**d, "crack": said["crack"]}), encoding="utf-8")


def main(what: str, names) -> None:
    RAW.mkdir(exist_ok=True)
    if what == "again":
        return again(*names)
    if what == "faces":
        return faces()
    todo = [n for n in names or OF[what] if not (RAW / f"{what}_{n}.json").exists()]
    if not todo:
        return
    m = start_mapdl(launcher=lambda **k: launch_mapdl(port=50060 + 5 * list(OF).index(what), **k))  # several of these may run at once
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            for name in todo:
                t0 = time.time()
                out = {"live": do_live, "fresh": do_fresh, "many": do_many, "doctor": do_doctor}[what](name, m, Path(d))
                out |= {"ansys": str(m.version), "commit": subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip(),
                        "date": time.strftime("%Y-%m-%d"), "seconds": round(time.time() - t0)}
                (RAW / f"{what}_{name}.json").write_text(json.dumps(out), encoding="utf-8")
                print(f"{what} {name}: {out['seconds']} s", flush=True)
    finally:
        m.exit()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
