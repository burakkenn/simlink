"""Second round in real ANSYS: python validation/random/run.py random KIND... | step | pin | buckle | play KIND...

One JSON per solve in validation/random/raw (not in git); what is there is skipped. report.py makes the tables.
Needs a licence (İTÜ VPN)."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
from ansys.mapdl.core import launch_mapdl
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
REPO, RAW = HERE.parents[1], HERE / "raw"
sys.path[:0] = [str(REPO), str(HERE)]

from shapes import KINDS, STEPS, make  # noqa: E402

from simlink import runner  # noqa: E402
from simlink.part.loads import Load, _over  # noqa: E402
from simlink.part.mesher import read_part  # noqa: E402
from simlink.part.template import PartMaterial, PartTemplate, Setup, model_text  # noqa: E402
from simlink.part.verdict import summary  # noqa: E402
from simlink.session import start_mapdl  # noqa: E402

STEEL, P = PartMaterial(210000, 0.3, 1e6), {"E": 210000.0, "nu": 0.3}  # never yields: the sentence is about the mesh
PORTS = {**{k: 50080 + 4 * i for i, k in enumerate(KINDS)}, "step": 50110, "pin": 50114, "buckle": 50118}


class Kept:
    def __init__(self, m):
        self._m = m

    def __getattr__(self, name):
        return (lambda *a, **k: None) if name in ("exit", "_mapdl_process") else getattr(self._m, name)


class Fine(PartTemplate):
    """The reference: much finer everywhere; level 1 also twice as fine at its own highest place."""
    first_size, curvature = 1 / 40, 44


def pick(part, say) -> int:
    if say[0] == "hole":
        return next(f.id for f in part.faces if f.kind == "hole" and abs(f.dims[0] - say[1]) < 0.01)
    ids = [f for f in part.faces if f.normal and abs(f.normal[say[1]]) > 0.99 and abs(f.center[say[1]] - say[2]) < 0.02]
    return sorted(ids, key=lambda f: f.center[2])[say[3] if len(say) > 3 else 0].id


def opened(kind: str, i: int, work: Path, way=None, force=1000.0, pin=True):
    step = work / f"{kind}{i}.step"
    say = make(kind, i, step)
    part = read_part(step, work / f"{kind}{i}")
    if way is None:
        way = np.random.default_rng([20261227, 99, KINDS.index(kind), i]).normal(size=3)
    return step, part, Setup(STEEL, [pick(part, say["held"])], [Load(pick(part, say["loaded"]), force, "N", "v", 1, list(map(float, way)), pin)])


def app(m, step, part, setup, work: Path):
    """What the user gets: the row, the sentence, and the template with its last mesh."""
    t, t0 = PartTemplate(step, part, setup, work), time.time()
    rows, _ = runner.run_study(t, [P], mapdl_factory=lambda: Kept(m), out_root=work / "runs")
    r = rows[0]
    if r.status != "tamam":
        raise SystemExit(f"{work.name}: {r.status} {r.message}")
    said = summary(r.outputs, [q["value"] for q in r.mesh], setup.material.sy, 2 * part.volume / part.area)
    return t, {"s": r.outputs["s_watch"], "u": r.outputs["u_max"], "edge": r.outputs["s_edge"], "nodes": r.outputs["nodes"], "meshes": [q["value"] for q in r.mesh],
               "code": said["code"], "settled": said["settled"], "at": list(t._balls[-1][1:4]), "seconds": round(time.time() - t0)}


def do_random(kind: str, i: int, m, work: Path) -> dict:
    step, part, setup = opened(kind, i, work)
    _, out = app(m, step, part, setup, work / f"{kind}{i}_app")
    ref, t0, each = Fine(step, part, setup, work / f"{kind}{i}_ref"), time.time(), []
    for level in (0, 1):
        if level and not ref.can_mesh(1):
            break
        q = ref.solve(m, P, level)
        each.append({"s": q["s_watch"], "u": q["u_max"], "nodes": q["nodes"], "at": list(ref._balls[-1][1:4])})
    return out | {"ref": each, "size": part.size, "way": setup.loads[0].way, "ref_seconds": round(time.time() - t0)}


def do_play(kind: str, i: int, m, work: Path) -> dict:
    """A pin with play in the hole of a random part: the app against a much finer mesh."""
    rng = np.random.default_rng([20261230, KINDS.index(kind), i])
    step, part, setup = opened(kind, i, work, rng.normal(size=3))
    load = setup.loads[0]
    face = part.face(load.face)
    play, force = round(float(np.exp(rng.uniform(np.log(0.02), np.log(1.5)))), 3), round(face.area / np.pi * float(rng.uniform(5, 60)))
    setup = replace(setup, loads=[replace(load, play=play, value=force)])
    _, out = app(m, step, part, setup, work / f"play_{kind}{i}_app")
    ref, t0, each = Fine(step, part, setup, work / f"play_{kind}{i}_ref"), time.time(), []
    for level in (0, 1):
        if level and not ref.can_mesh(1):
            break
        q = ref.solve(m, P, level)
        each.append({"s": q["s_watch"], "u": q["u_max"], "nodes": q["nodes"], "at": list(ref._balls[-1][1:4])})
    return out | {"ref": each, "size": part.size, "way": load.way, "play": play, "force": force, "hole": face.dims[0], "ref_seconds": round(time.time() - t0)}


def do_step(kind: str, i: int, m, work: Path) -> dict:
    """The sharp step beside a hole that is stressed more on the first mesh; then the step's own stress on finer and finer meshes."""
    step, part, setup = opened("step", i, work, [-1, 0, 0], 40000.0)
    _, out = app(m, step, part, setup, work / f"step{i}_app")
    t = PartTemplate(step, part, setup, work / f"step{i}_own")
    out["corner"] = []
    for size in (None, 1.0, 0.5, 0.25):
        t._meshes = {}
        t._balls = [] if size is None else [(0, 120, 25, z, 3 * size, size) for z in (0, 8)]
        mesh = t._mesh(0)
        vm, _, _ = t._ansys(m, mesh, t.forces(mesh)[0])
        corners = np.unique(mesh.tets[:, :4])
        near = corners[cKDTree(mesh.xyz[corners]).query([[120, 25, 0], [120, 25, 8]])[1]]
        out["corner"].append([size, float(vm[near].max())])
    soft, part2, setup2 = opened("soft", i, work, [-1, 0, 0], 40000.0)
    _, q = app(m, soft, part2, setup2, work / f"soft{i}_app")
    return out | {"high": STEPS[i], "soft": q}


def do_pin(kind: str, i: int, m, work: Path) -> dict:
    """The same mesh with the force spread over the whole hole, and pressed on by a pin: p = p0 cos over the half it leans on."""
    out = []
    for k, way in enumerate(([0, 0, -1], [1, 0, 0], [0, 0, 1], [0, 1, 0])):
        if abs(way[{"bracket": 2, "lug": 0}[kind]]) == 1:
            continue  # along the hole
        step, part, setup = opened(kind, i, work, way, pin=False)
        t, said = app(m, step, part, setup, work / f"{kind}{i}_{k}")
        mesh, n = t._result[0], np.array(way, float)
        tris = mesh.faces[setup.loads[0].face]
        area = _over(mesh.xyz[tris], True)  # N times the outward normal, over every triangle
        out_n = area.sum(axis=1)
        out_n /= np.linalg.norm(out_n, axis=1)[:, None]
        press = np.clip(-out_n @ n, 0, None)  # out of the material is into the hole: the pin leans on the side the force points to
        each = -area * press[:, None, None]
        force = np.zeros((len(mesh.xyz), 3))
        np.add.at(force, tris.ravel(), each.reshape(-1, 3))
        force *= 1000 / float(force.sum(axis=0) @ n)
        vm, u, reaction = t._ansys(m, mesh, force)
        q = t.outputs(mesh, 0, vm, u, reaction, force.sum(axis=0), 1000.0)
        out.append({"way": way, "whole": said["s"], "pin": q["s_watch"], "u_whole": said["u"], "u_pin": q["u_max"], "at_whole": said["at"], "at_pin": list(t._balls[-1][1:4]), "sum": force.sum(axis=0).tolist()})
    return {"ways": out}


def do_buckle(kind: str, i: int, m, work: Path) -> dict:
    """A strip pressed along its length: what the page says, and the load at which ANSYS lets it buckle."""
    a, b, long = [(20, 4, 200), (10, 10, 200), (20, 20, 200), (30, 15, 150)][i]
    step = work / f"strip{i}.step"
    subprocess.run([sys.executable, "-c", f"import gmsh; gmsh.initialize(); gmsh.model.occ.addBox(0,0,0,{long},{a},{b}); gmsh.model.occ.synchronize(); gmsh.write({str(step)!r})"], check=True, capture_output=True)
    part = read_part(step, work / f"strip{i}")
    setup = Setup(PartMaterial(210000, 0.3, 235), [pick(part, ["flat", 0, 0])], [Load(pick(part, ["flat", 0, long]), 1000, "N", "X", -1)])
    t, said = app(m, step, part, setup, work / f"strip{i}_app")
    mesh, t0 = t._result[0], time.time()
    model = work / "strip.cdb"
    model.write_text(model_text(mesh, 210000, 0.3, setup.fixed, t.forces(mesh)[0]), encoding="ascii")
    m.clear()
    m.input(str(model))
    m.slashsolu()
    m.antype("STATIC")
    m.pstres("ON")
    m.solve()
    m.finish()
    m.slashsolu()
    m.antype("BUCKLE")
    m.bucopt("LANB", 1)
    m.solve()
    m.finish()
    m.post1()
    m.set(1, 1)
    factor = float(m.get_value("ACTIVE", 0, "SET", "FREQ"))
    m.finish()
    euler = np.pi ** 2 * 210000 * max(a, b) * min(a, b) ** 3 / 12 / (4 * long ** 2)
    return said | {"section": [a, b, long], "buckles_N": 1000 * factor, "euler_N": euler, "yields_N": 1000 * 235 / said["s"], "buckle_seconds": round(time.time() - t0)}


def main(what: str, kinds) -> None:
    RAW.mkdir(exist_ok=True)
    jobs = {"random": [(k, i) for k in kinds or KINDS for i in range(6)], "step": [("step", i) for i in range(6)],
            "pin": [(k, i) for k in ("bracket", "lug") for i in range(3)], "buckle": [("strip", i) for i in range(4)],
            "play": [(k, i) for k in kinds or ("bracket", "lug") for i in range(6)]}[what]
    jobs = [j for j in jobs if not (RAW / f"{what}_{j[0]}{j[1]}.json").exists()]
    if not jobs:
        return
    port = PORTS[kinds[0] if what in ("random", "play") and kinds else what if what in PORTS else KINDS[0]]
    m = start_mapdl(launcher=lambda **k: launch_mapdl(port=port, **k))
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            for kind, i in jobs:
                out = {"random": do_random, "step": do_step, "pin": do_pin, "buckle": do_buckle, "play": do_play}[what](kind, i, m, Path(d))
                out |= {"kind": kind, "i": i, "ansys": str(m.version), "date": time.strftime("%Y-%m-%d"),
                        "commit": subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()}
                (RAW / f"{what}_{kind}{i}.json").write_text(json.dumps(out), encoding="utf-8")
                print(f"{what} {kind} {i}", {k: out[k] for k in ("s", "code", "seconds", "ref_seconds") if k in out}, [round(q["s"], 2) for q in out.get("ref", [])], flush=True)
    finally:
        m.exit()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
