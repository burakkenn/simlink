"""Third round, parts made to mislead the app: python validation/random/hard.py KIND... | nu | slanted | report (all but the last need ANSYS).

One JSON per solve in validation/random/raw (not in git); what is there is skipped. `hard.py --make KIND I FILE` writes one STEP file.
A reference that lies in raw/refs, from an earlier run, is used again: only the app is solved then. Models of more than PCG_NODES are solved with ANSYS's iterative solver: the same equations with much less memory."""
from __future__ import annotations

import csv
import ctypes
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RAW, SEED, PCG_NODES = HERE / "raw", 20270115, 60_000
ONE = ("rivals", "thin", "tiny", "ellipse", "skew", "cross")  # one body
TWO = ("boss", "bush", "leaves")  # assemblies; the last with surfaces that may part
EACH = {**dict.fromkeys(ONE, 6), **dict.fromkeys(TWO, 4), "thin": 18, "rivals": 12, "boss": 10, "bush": 8}  # thin and rivals 7 to 12: new ones after the first run; thin 13 to 18: after the second; boss and bush from 5 on: after the third
MOST = 900_000  # nodes of a reference
LEVELS = 4  # its meshes at most: two, and more while it has less than twice the nodes that the app had in the end
KINDS = tuple(EACH)


def numbers(kind: str, i: int):
    rng = np.random.default_rng([SEED, KINDS.index(kind), i])
    return rng, lambda a, b: round(float(rng.uniform(a, b)), 2)


def build(o, kind: str, i: int) -> dict:
    """The shape, and what to hold and to load: ("flat", axis, place) or ("hole", diameter); a load is (face, value, unit, way)."""
    import gmsh
    rng, u = numbers(kind, i)
    edges = lambda ok: [t for _, t in o.getEntities(1) if ok(np.array(o.getBoundingBox(1, t)))]  # noqa: E731
    way = list(map(float, rng.normal(size=3)))
    if kind == "rivals":  # a large hole, and far from it a small rounding that may be stressed more
        w, w2, t, d, r = 50.0, u(30, 40), u(4, 8), u(10, 18), u(0.8, 2.5)
        a = (w - w2) / 2
        o.fuse([(3, o.addBox(0, 0, 0, 90, w, t))], [(3, o.addBox(89, a, 0, 71, w2, t))])
        o.synchronize()
        o.fillet([o.getEntities(3)[0][1]], edges(lambda c: np.allclose(c[[0, 3]], 90, atol=1e-3) and abs(c[1] - c[4]) < 1e-3 and 1 < c[1] < w - 1), [r])
        o.synchronize()
        o.cut(o.getEntities(3), [(3, o.addCylinder(45, 25, -1, 0, 0, t + 2, d / 2))])
        return {"held": [["flat", 0, 0]], "loads": [[["flat", 0, 160], 10000.0, "N", [1, 0, 0]]]}
    if kind == "thin":  # a bent sheet
        a, h, w, t, r = u(60, 120), u(60, 120), u(40, 80), u(1, 2), u(1, 3)
        p = [o.addPoint(*q) for q in ((a, 0, 0), (r + t, 0, 0), (0, 0, r + t), (0, 0, h), (t, 0, h), (t, 0, r + t), (r + t, 0, t), (a, 0, t))]
        c = o.addPoint(r + t, 0, r + t)
        lines = [o.addLine(p[0], p[1]), o.addCircleArc(p[1], c, p[2]), o.addLine(p[2], p[3]), o.addLine(p[3], p[4]), o.addLine(p[4], p[5]), o.addCircleArc(p[5], c, p[6]), o.addLine(p[6], p[7]), o.addLine(p[7], p[0])]
        o.extrude([(2, o.addPlaneSurface([o.addCurveLoop(lines)]))], 0, w, 0)
        o.remove([(0, c)])
        return {"held": [["flat", 2, h]], "loads": [[["flat", 0, a], 20.0, "N", way]], "thick": t}
    if kind == "tiny":  # a hole that is hardly there
        a, w, t, d = u(80, 120), u(50, 80), u(4, 8), u(1, 2.5)
        o.cut([(3, o.addBox(0, 0, 0, a, w, t))], [(3, o.addCylinder(a * u(0.35, 0.65), w * u(0.3, 0.7), -1, 0, 0, t + 2, d / 2))])
        return {"held": [["flat", 0, 0]], "loads": [[["flat", 0, a], 20000.0, "N", [1, 0, 0]]]}
    if kind == "ellipse":  # its narrow ends are no round face
        a, w, t, big = u(120, 180), u(60, 100), u(4, 10), u(6, 14)
        small = round(big / u(1.5, 5), 3)
        hole = o.addDisk(0, 0, -1, big, small)
        o.rotate([(2, hole)], 0, 0, 0, 0, 0, 1, np.pi / 2)
        o.translate([(2, hole)], a / 2, w * u(0.4, 0.6), 0)
        o.cut([(3, o.addBox(0, 0, 0, a, w, t))], [q for q in o.extrude([(2, hole)], 0, 0, t + 2) if q[0] == 3])
        return {"held": [["flat", 0, 0]], "loads": [[["flat", 0, a], 20000.0, "N", [1, 0, 0]]]}
    if kind == "skew":  # drilled at an angle: one edge of the hole is sharp like a knife
        t, d, tilt, w = u(8, 16), u(6, 12), np.radians(u(30, 60)), u(40, 60)
        n = np.array([np.sin(tilt), 0, np.cos(tilt)])
        low = np.array([60, w / 2, t / 2]) - 60 * n
        o.cut([(3, o.addBox(0, 0, 0, 120, w, t))], [(3, o.addCylinder(*low, *(120 * n), d / 2))])
        return {"held": [["flat", 0, 0]], "loads": [[["flat", 0, 120], 20000.0, "N", [1, 0, 0]]]}
    if kind == "cross":  # two bores under pressure that meet
        a, d1, d2 = u(45, 70), u(9, 16), u(5, 8.5)
        o.cut([(3, o.addBox(0, 0, 0, a, a, a))], [(3, o.addCylinder(-1, a / 2, a / 2, a + 2, 0, 0, d1 / 2)), (3, o.addCylinder(a / 2, a / 2, -1, 0, 0, a + 2, d2 / 2))])
        return {"held": [["flat", 1, 0]], "loads": [[["hole", d1], 40.0, "MPa", None], [["hole", d2], 40.0, "MPa", None]]}
    E = [float(round(rng.uniform(65e3, 215e3))) for _ in range(2)]
    if kind == "boss":  # a post glued on a plate
        a, w, t, d, h = u(60, 100), u(35, 60), u(6, 14), u(10, 20), u(15, 40)
        o.fragment([(3, o.addBox(0, 0, 0, a, w, t))], [(3, o.addCylinder(a * u(0.5, 0.7), w / 2, t, 0, 0, h, d / 2))])
        return {"held": [["flat", 0, 0]], "loads": [[["flat", 2, t + h], 500.0, "N", way]], "E": E}
    if kind == "bush":  # a tube glued in the hole of a plate, pulled by a pin
        a, w, t, d = u(60, 100), u(40, 60), u(8, 16), u(16, 26)
        inner, x = round(d * u(0.5, 0.75), 2), round(a - w * 0.55, 2)
        tube, _ = o.cut([(3, o.addCylinder(x, w / 2, 0, 0, 0, t, d / 2))], [(3, o.addCylinder(x, w / 2, -1, 0, 0, t + 2, inner / 2))])
        plate, _ = o.cut([(3, o.addBox(0, 0, 0, a, w, t))], [(3, o.addCylinder(x, w / 2, -1, 0, 0, t + 2, d / 2))])
        o.fragment(plate, tube)
        return {"held": [["flat", 0, 0]], "loads": [[["hole", inner], 3000.0, "N", way]], "E": E}
    if kind == "leaves":  # two loose leaves of different thickness, bent together
        a, w, t1, t2 = u(60, 120), u(15, 30), u(4, 9), u(4, 9)
        o.fragment([(3, o.addBox(0, 0, 0, a, w, t1))], [(3, o.addBox(0, 0, t1, a, w, t2))])
        return {"held": [["flat", 0, 0, 0], ["flat", 0, 0, 1]], "loads": [[["flat", 2, t1 + t2], 0.05, "MPa", None]], "E": E, "loose": [[1, 2]]}
    raise ValueError(kind)


def make(kind: str, i: int, path: Path) -> dict:
    subprocess.run([sys.executable, __file__, "--make", kind, str(i), str(path)], check=True, capture_output=True)
    return json.loads(Path(f"{path}.json").read_text())


def opened(kind: str, i: int, work: Path):
    from run import pick
    from simlink.part.loads import Load
    from simlink.part.mesher import read_part
    from simlink.part.template import PartMaterial, Setup
    step = work / f"{kind}{i}.step"
    say = make(kind, i, step)
    part = read_part(step, work / f"{kind}{i}")
    loads = []
    for f, v, unit, way in say["loads"]:
        if unit == "N":
            loads.append(Load(pick(part, f), v, unit, "v", 1, way))
        else:  # a bore that another one crosses is two faces
            loads += [Load(q.id, v, unit, "n") for q in part.faces if q.kind == "hole" and abs(q.dims[0] - f[1]) < 0.01] if f[0] == "hole" else [Load(pick(part, f), v, unit, "n")]
    mats = [PartMaterial(e, 0.3, 1e6) for e in say.get("E", [210000.0])]  # never yields: the sentence is about the mesh
    s = Setup(mats[0], [pick(part, f) for f in say["held"]], loads, materials=mats if part.many else [], loose=say.get("loose", []))
    assert s.problem(part) is None, s.problem(part)
    return step, part, s, say


class Light:
    """Hands ANSYS's iterative solver to large models: the direct one fills the memory of the computer."""

    def __init__(self, m):
        self._m, self._buckle = m, False

    def __getattr__(self, name):
        return (lambda *a, **k: None) if name in ("exit", "_mapdl_process") else getattr(self._m, name)

    def antype(self, what, *a, **k):
        self._buckle = what == "BUCKLE"
        return self._m.antype(what, *a, **k)

    def solve(self, *a, **k):
        many = int(self._m.get_value("NODE", 0, "COUNT")) > PCG_NODES
        touching = int(self._m.get_value("ETYP", 0, "NUM", "MAX")) > 1
        self._m.eqslv(*(("PCG", 1e-9) if many and not self._buckle and not touching else ("SPARSE",)))
        return self._m.solve(*a, **k)


def one(kind: str, i: int, m, work: Path) -> dict:
    """The app as for a user, then a mesh that is much finer everywhere and twice as fine again at its own highest place."""
    from simlink import runner
    from simlink.part import assembly
    from simlink.part.template import PartTemplate
    from simlink.part.verdict import assembly_summary, summary
    step, part, s, say = opened(kind, i, work)
    P, m = {"E": s.material.E, "nu": 0.3}, Light(m)

    class Fine(PartTemplate):
        first_size, curvature, buckling = min(1 / 40, say.get("thick", 1e9) / 1.2 / part.diagonal), 44, False
        if kind == "cross":  # as fine as the others would be too large for the computer; still finer than the app's
            first_size, curvature = 1 / 30, 30

    t, t0 = PartTemplate(step, part, s, work / f"{kind}{i}_app"), time.time()
    rows, folder = runner.run_study(t, [P], mapdl_factory=lambda: m, out_root=work / "runs")
    r = rows[0]
    base = {"size": part.size, "seconds": round(time.time() - t0)}
    if r.status != "tamam":
        return base | {"refused": f"{r.status} {r.message}"}
    thickness, values = 2 * part.volume / part.area, [q["value"] for q in r.mesh]
    said = assembly_summary(r.outputs, assembly.read(folder), [q.sy for q in s.materials], thickness) if part.many else summary(r.outputs, values, s.material.sy, thickness)
    out = base | {"s": r.outputs["s_watch"], "u": r.outputs["u_max"], "edge": r.outputs["s_edge"], "nodes": r.outputs["nodes"], "meshes": values, "code": said["code"],
                  "settled": said["settled"], "corner": said["corner"], "at": list(t._balls[-1][1:4]), "bodies": said.get("bodies")}
    old = RAW / "refs" / f"hard_{kind}{i}.json"
    if old.exists():
        q = json.loads(old.read_text(encoding="utf-8"))
        return out | {"ref": q["ref"], "ref_seconds": q["ref_seconds"], "ref_commit": q["commit"]}
    ref, t0, each = Fine(step, part, s, work / f"{kind}{i}_ref"), time.time(), []
    ref.most = 650_000 if kind == "cross" else MOST  # solid blocks take more memory
    for level in range(LEVELS):
        if level > 1 and each[-1]["nodes"] >= 2 * out["nodes"] or not ref.can_mesh(level):
            break
        q = ref.solve(m, P, level)
        each.append({"s": q["s_watch"], "u": q["u_max"], "nodes": q["nodes"], "at": list(ref._balls[-1][1:4]), "bodies": ref._rows.get(level)})
    return out | {"ref": each, "ref_seconds": round(time.time() - t0)}


def nu(m, work: Path) -> list[dict]:
    """A thick tube under inner pressure, both ends held, of a material that hardly changes its volume, against Lamé halfway up, with the force along the tube that ANSYS has at its end."""
    sys.path.insert(0, str(HERE.parents[1] / "tests"))
    from parts import make as known
    from run import pick
    from simlink import runner
    from simlink.part.loads import Load
    from simlink.part.mesher import read_part
    from simlink.part.template import PartMaterial, PartTemplate, Setup
    step, E, p, a, b = known("tube", work / "tube.step"), 210000.0, 50.0, 10.0, 20.0
    part, out = read_part(step, work / "tube"), []
    top = max(f.center[2] for f in part.faces if f.normal and abs(f.normal[2]) > 0.99)

    class Watched(PartTemplate):
        def _ansys(self, m, mesh, force):
            got = super()._ansys(m, mesh, force)
            m.post1()
            m.set("LAST")
            low = np.abs(m.get_array("NODE", "", "LOC", "Z")) < 1e-3  # *VGET gives every node, whatever is selected
            self.along = -float(np.sum(m.get_array("NODE", "", "RF", "FZ")[low])) / np.pi / (b * b - a * a)
            m.finish()
            assert self.along or not self.setup.material.nu, "no force at the end of the tube"
            return got

    for v in (0.0, 0.3, 0.45, 0.49, 0.499):
        s = Setup(PartMaterial(E, v, 1e6), [pick(part, ["flat", 2, 0]), pick(part, ["flat", 2, top])], [Load(next(f.id for f in part.faces if f.kind == "hole"), p, "MPa", "n")])
        t = Watched(step, part, s, work / f"nu{v}")
        r = runner.run_study(t, [{"E": E, "nu": v}], mapdl_factory=lambda: Light(m), out_root=work / "runs")[0][0]
        assert r.status == "tamam", r.message
        mesh, vm, u = t._result
        x, k = mesh.xyz, p * a * a / (b * b - a * a)
        rad = np.hypot(x[:, 0], x[:, 1])
        mid = np.isin(np.arange(len(x)), mesh.tets[:, :4]) & (abs(x[:, 2] - top / 2) < 6)
        sr, st = k * (1 - b * b / a / a), k * (1 + b * b / a / a)
        sz = t.along  # v (sr + st) in an endless tube; near its ends this one cannot get thinner and pulls less
        want, grows = float(np.sqrt(((sr - st) ** 2 + (st - sz) ** 2 + (sz - sr) ** 2) / 2)), b / E * (2 * k - v * sz)
        inside, wall = vm[mid & np.isclose(rad, a, atol=1e-3)] / want - 1, mid & np.isclose(rad, b, atol=1e-3)
        out.append({"nu": v, "stress_mean_pct": round(100 * float(inside.mean()), 2), "stress_worst_pct": round(100 * float(inside[np.argmax(abs(inside))]), 2),
                    "endless_pct": round(100 * (sz / (v * (sr + st)) - 1), 2) if v else 0.0, "grows_pct": round(100 * (float((u[wall, :2] * x[wall, :2]).sum(axis=1).mean()) / b / grows - 1), 2), "nodes": len(x)})
        print("nu", out[-1], flush=True)
    return out


def slanted(m, work: Path) -> list[dict]:
    """A force on the hole of the `skew` plates, across it: spread evenly all round, as it was while such a hole was not recognised, and as a pin presses."""
    from dataclasses import replace

    from simlink import runner
    from simlink.part.loads import Load
    from simlink.part.template import PartTemplate
    out = []
    for i in range(EACH["skew"]):
        step, part, s, _ = opened("skew", i, work)
        hole = next(f for f in part.faces if f.kind == "hole")
        for way in ([1, 0, 0], [0, 1, 0]):
            row = {"plate": i + 1, "way": "XY"[way[1]], "hole": hole.dims[0], "size": " x ".join(f"{v:g}" for v in np.round(part.size, 2))}
            for name, pin in (("even", False), ("pin", True)):
                t = PartTemplate(step, part, replace(s, loads=[Load(hole.id, 3000.0, "N", "v", 1, way, pin)]), work / f"slant{i}{row['way']}{name}")
                r = runner.run_study(t, [{"E": 210000.0, "nu": 0.3}], mapdl_factory=lambda: Light(m), out_root=work / "runs")[0][0]
                assert r.status == "tamam", r.message
                row[name] = round(r.outputs["s_watch"], 2)
            row["even_diff_pct"] = round(100 * (row["even"] / row["pin"] - 1), 1)
            out.append(row)
            print("slanted", row, flush=True)
    return out


def report() -> None:
    rows = []
    for path in sorted(RAW.glob("hard_*.json")):
        d = json.loads(path.read_text(encoding="utf-8"))
        if "s" not in d:
            print("  ", d["kind"], d["i"] + 1, "refused:", d["refused"])
            continue
        if not d["ref"]:
            print("  ", d["kind"], d["i"] + 1, "no reference: too large")
            continue
        q = d["ref"][-1]
        rows.append({"part": f"{d['kind']} {d['i'] + 1}", "says": d["code"], "settled": d["settled"], "stress": round(d["s"], 3), "reference": round(q["s"], 3), "stress_diff_pct": round(100 * (d["s"] / q["s"] - 1), 2),
                     "move_diff_pct": round(100 * (d["u"] / q["u"] - 1), 2), "nodes": d["nodes"], "reference_nodes": q["nodes"], "reference_meshes": len(d["ref"]), "date": d["date"], "ansys": d["ansys"], "commit": d["commit"]})
    if not rows:
        return
    with (HERE / "hard_parts.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, rows[0])
        w.writeheader()
        w.writerows(rows)
    for name, kinds in (("one body", ONE), ("assemblies", TWO)):
        mine = [q for q in rows if q["part"].split()[0] in kinds]
        s = np.array([q["stress_diff_pct"] for q in mine if q["settled"]])
        if len(s):
            print(f"{name}: {len(mine)} parts, {len(s)} settled; stress median {np.median(abs(s)):.2f} %, 95 of 100 within {np.percentile(abs(s), 95):.2f} %, {s.min():+.2f} to {s.max():+.2f} %; "
                  f"too low by more than 10 %: {(s < -10).sum()}; displacement at most {max(abs(q['move_diff_pct']) for q in mine):.2f} %")
    for q in rows:
        if not q["settled"] or abs(q["stress_diff_pct"]) > 2 or abs(q["move_diff_pct"]) > 1:
            print("  ", q["part"], q["says"], "settled" if q["settled"] else "not settled", q["stress_diff_pct"], "% ,", q["move_diff_pct"], "%")


def main(what: list[str]) -> None:
    from run import REPO, launch_mapdl, start_mapdl  # puts the app on the path
    k = ctypes.windll.kernel32  # the person at the computer goes first
    k.GetCurrentProcess.restype, k.SetPriorityClass.argtypes = ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_uint32]
    k.SetPriorityClass(k.GetCurrentProcess(), 0x4000)
    RAW.mkdir(exist_ok=True)
    of = lambda m: {"ansys": str(m.version), "date": time.strftime("%Y-%m-%d"), "commit": subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()}  # noqa: E731
    jobs = [(q, i) for q in what if q in EACH for i in range(EACH[q]) if not (RAW / f"hard_{q}{i}.json").exists()]
    m = start_mapdl(launcher=lambda **k: launch_mapdl(port=int(os.environ.get("HARD_PORT", 50150)), **k))
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            for name, solve in (("nu", nu), ("slanted", slanted)):
                if name not in what:
                    continue
                rows = [{**q, **of(m)} for q in solve(m, Path(d))]
                with (HERE / f"{name}.csv").open("w", newline="", encoding="utf-8") as f:
                    w = csv.DictWriter(f, rows[0])
                    w.writeheader()
                    w.writerows(rows)
            for kind, i in jobs:
                out = {**one(kind, i, m, Path(d)), "kind": kind, "i": i, **of(m)}
                (RAW / f"hard_{kind}{i}.json").write_text(json.dumps(out), encoding="utf-8")
                print(kind, i, {q: out[q] for q in ("s", "u", "nodes", "code", "settled", "seconds", "ref_seconds", "refused") if q in out}, [(round(q["s"], 2), round(q["u"], 5), q["nodes"]) for q in out.get("ref", [])], flush=True)
    finally:
        m.exit()


if __name__ == "__main__":
    if sys.argv[1] == "--make":
        import gmsh
        gmsh.initialize()
        done = build(gmsh.model.occ, sys.argv[2], int(sys.argv[3]))
        gmsh.model.occ.synchronize()
        assert len(gmsh.model.getEntities(3)) == (2 if sys.argv[2] in TWO else 1)
        gmsh.write(sys.argv[4])
        gmsh.finalize()
        Path(f"{sys.argv[4]}.json").write_text(json.dumps(done))
    elif sys.argv[1] == "report":
        report()
    else:
        main(sys.argv[1:])
