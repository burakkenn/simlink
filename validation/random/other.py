"""Fourth round, what the third left out: python validation/random/other.py turned | sizes | axis | report (all but the last need ANSYS; turned also Node).

One JSON per part in validation/random/raw (not in git); what is there is skipped."""
from __future__ import annotations

import csv
import ctypes
import json
import os
import subprocess
import sys
import tempfile
import time
from dataclasses import replace
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RAW, SEED = HERE / "raw", 20270201
TURNED = ("rivals", "thin", "tiny", "ellipse", "skew")  # of hard.py, parts from number 21 on
EACH = {"turned": 15, "sizes": 16, "axis": 16}
WAYS = 6  # new directions for every part of `turned`


def rng_of(what: str, i: int):
    rng = np.random.default_rng([SEED, list(EACH).index(what), i])
    return rng, lambda a, b: round(float(rng.uniform(a, b)), 2)


def draw(p: dict, path: Path) -> None:
    """One STEP file, in a process of its own."""
    Path(f"{path}.json").write_text(json.dumps(p))
    subprocess.run([sys.executable, __file__, "--draw", str(path)], check=True, capture_output=True)


def _draw(p: dict, path: str) -> None:
    import gmsh
    gmsh.initialize()
    o = gmsh.model.occ
    if p["shape"] == "elbow":
        a, h, w, t, r, d = (p[k] for k in ("a", "h", "w", "t", "r", "d"))
        o.fuse([(3, o.addBox(0, 0, 0, a, w, t))], [(3, o.addBox(0, 0, 0, t, w, h))])
        o.synchronize()
        inner = [e for _, e in o.getEntities(1) if np.allclose(np.array(o.getBoundingBox(1, e))[[0, 2, 3, 5]], t, atol=1e-3)]
        o.fillet([o.getEntities(3)[0][1]], inner, [r])
        o.synchronize()
        o.cut(o.getEntities(3), [(3, o.addCylinder(p["x"], p["y"], -1, 0, 0, t + 2, d / 2))])
    elif p["shape"] == "strip":  # wide, then narrow, with a hole in the wide part
        a, w, n, t = p["a"], p["w"], p["narrow"], p["t"]
        o.fuse([(3, o.addBox(0, 0, 0, 60, w, t))], [(3, o.addBox(59, (w - n) / 2, 0, a - 59, n, t))])
        o.synchronize()
        box = lambda e: np.array(o.getBoundingBox(1, e))  # noqa: E731
        inner = [e for _, e in o.getEntities(1) if np.allclose(box(e)[[0, 3]], 60, atol=1e-3) and abs(box(e)[1] - box(e)[4]) < 1e-3 and 1 < box(e)[1] < w - 1]
        assert len(inner) == 2, len(inner)
        o.fillet([o.getEntities(3)[0][1]], inner, [p["r"]])
        o.synchronize()
        o.cut(o.getEntities(3), [(3, o.addCylinder(30, w / 2, -1, 0, 0, t + 2, p["d"] / 2))])
    else:  # turned round the Z axis: the outline as points, the inner corner `round` made round
        pts = [o.addPoint(x, 0, z) for x, z in p["outline"]]
        lines = [o.addLine(q, pts[(k + 1) % len(pts)]) for k, q in enumerate(pts)]
        o.revolve([(2, o.addPlaneSurface([o.addCurveLoop(lines)]))], 0, 0, 0, 0, 0, 1, 2 * np.pi)
        o.synchronize()
        x, z = p["outline"][p["round"]]
        at = [e for _, e in o.getEntities(1) if np.allclose(np.array(o.getBoundingBox(1, e)), [-x, -x, z, x, x, z], atol=1e-3)]
        assert at, "no edge to round"
        o.fillet([o.getEntities(3)[0][1]], at, [p["r"]])
    o.synchronize()
    assert len(gmsh.model.getEntities(3)) == 1
    gmsh.write(path)
    gmsh.finalize()


def app(m, step, part, s, work: Path):
    """What the user gets: the row, its folder, the sentence."""
    from hard import Light
    from simlink import runner
    from simlink.part.template import PartTemplate
    from simlink.part.verdict import summary
    t = PartTemplate(step, part, s, work)
    rows, folder = runner.run_study(t, [{"E": s.material.E, "nu": s.material.nu}], mapdl_factory=lambda: Light(m), out_root=work.parent / "runs")
    r = rows[0]
    assert r.status == "tamam", f"{work.name}: {r.status} {r.message}"
    said = summary(r.outputs, [q["value"] for q in r.mesh], s.material.sy, 2 * part.volume / part.area)
    return r, Path(folder), {"s": r.outputs["s_watch"], "u": r.outputs["u_max"], "nodes": r.outputs["nodes"], "settled": said["settled"], "code": said["code"]}


def page(job: dict, work: Path) -> dict:
    a, b = work / "job.json", work / "said.json"
    a.write_text(json.dumps(job), encoding="utf-8")
    subprocess.run(["node", str(HERE.parent / "tools" / "page.mjs"), str(a), str(b)], check=True)
    return json.loads(b.read_text(encoding="utf-8"))


def turned(i: int, m, work: Path) -> dict:
    """Canlı dene keeps the mesh that was made for the load of the solve. A turned load may stress another place more, where that mesh is coarse."""
    from hard import Light, opened
    from simlink.part import live
    from simlink.part.template import PartTemplate
    kind = TURNED[i % len(TURNED)]
    step, part, s, _ = opened(kind, 20 + i // len(TURNED), work)
    s = replace(s, loads=[replace(s.loads[0], value=1000.0)])
    r, folder, first = app(m, step, part, s, work / "first")
    live.solve(PartTemplate(step, part, s, work / "live"), Light(m), folder, r.mesh_level)
    ways = rng_of("turned", i)[0].normal(size=(WAYS, 3))
    ways /= np.linalg.norm(ways, axis=1)[:, None]
    p = np.asarray(part.points, float)
    said = page({"live": {"file": str(folder / live.NAME), "dirs": ways.tolist(), "shape": {
        "middle": (p.min(axis=0) + np.ptp(p, axis=0) / 2).tolist(), "diagonal": part.diagonal, "thickness": 2 * part.volume / part.area}}}, work)["live"]
    out = {"part": kind, "first": first, "ways": []}
    for k, way in enumerate(ways):
        own = app(m, step, part, replace(s, loads=[replace(s.loads[0], way=way.tolist())]), work / f"own{k}")[2]
        out["ways"].append({"way": way.tolist(), "live_s": said[k]["s"], "live_u": said[k]["u"], **own})
    return out


def sizes(i: int, m, work: Path) -> dict:
    """A part of which the sizes were changed in the app against the same part drawn with those sizes from the start."""
    from run import STEEL, pick
    from simlink.part.loads import Load
    from simlink.part.mesher import Bench, PartError, read_part
    from simlink.part.template import Setup
    rng, u = rng_of("sizes", i)
    way = list(map(float, rng.normal(size=3)))
    if i % 2:
        old = {"shape": "elbow", "a": u(60, 90), "h": u(50, 80), "w": u(35, 55), "t": u(6, 10), "r": u(3, 6), "d": u(8, 14)}
        old |= {"x": round(old["a"] * 0.65, 2), "y": round(old["w"] / 2, 2)}
        new = old | {"a": round(old["a"] + u(-6, 10), 2), "w": round(old["w"] + u(-4, 8), 2), "r": round(old["r"] * u(0.6, 1.8), 2), "d": round(old["d"] * u(0.6, 1.3), 2)}
        held, pulled = lambda q: ["flat", 2, q["h"]], lambda q: ["flat", 0, q["a"]]
        change = lambda part: {f"f{pick(part, pulled(old))}": new["a"] - old["a"], f"f{pick(part, ['flat', 1, old['w']])}": new["w"] - old["w"],  # noqa: E731
                               **{f"f{f.id}": new["d"] for f in part.faces if f.kind == "hole"}, **{f"f{f.id}": new["r"] for f in part.faces if f.kind == "inner"}}
    else:
        old = {"shape": "strip", "a": u(110, 150), "w": u(40, 55), "t": u(5, 9), "r": u(3, 6), "d": u(8, 14)}
        old |= {"narrow": round(old["w"] * u(0.6, 0.75), 2)}
        new = old | {"a": round(old["a"] + u(-8, 15), 2), "t": round(old["t"] + u(-1.5, 3), 2), "r": round(old["r"] * u(0.6, 1.2), 2), "d": round(old["d"] * u(0.6, 1.3), 2)}
        held, pulled = lambda q: ["flat", 0, 0], lambda q: ["flat", 0, q["a"]]
        change = lambda part: {f"f{pick(part, pulled(old))}": new["a"] - old["a"], f"f{pick(part, ['flat', 2, old['t']])}": new["t"] - old["t"],  # noqa: E731
                               **{f"f{f.id}": new["d"] for f in part.faces if f.kind == "hole"}, **{f"f{f.id}": new["r"] for f in part.faces if f.kind == "inner"}}
    draw(old, work / "old.step")
    draw(new, work / "new.step")
    a, b = read_part(work / "old.step", work / "old"), read_part(work / "new.step", work / "new")
    put, bench = change(a), Bench(work / "old.step", a, work / "bench")
    out = {"part": old["shape"], "keys": len(put)}
    try:
        c, _ = bench.put(put, work / "put.step")
    except PartError as exc:  # the app says that it cannot; nothing wrong is shown
        return out | {"refused": str(exc)}
    finally:
        bench.close()
    out |= {"volume": [c.volume, b.volume, a.volume], "area": [c.area, b.area], "size": [list(c.size), list(b.size)]}
    of = lambda part, q: Setup(STEEL, [pick(part, held(q))], [Load(pick(part, pulled(q)), 1000.0, "N", "v", 1, way)])  # noqa: E731
    out["app"] = app(m, work / "put.step", c, replace(of(a, old), sizes=put), work / "put_app")[2]
    out["drawn"] = app(m, work / "new.step", b, of(b, new), work / "new_app")[2]
    return out


def flat_model(p: dict, k: int) -> str:
    """The same round part as a flat section (PLANE183, axisymmetric; X is the radius, Y the axis): own mesh, own elements. `k`: how fine."""
    n, small = len(p["outline"]), min(p["r"], p["wall"])
    lines = ["FINISH", "/CLEAR,NOSTART", "/PREP7", "ET,1,PLANE183,,,1", "MP,EX,1,210000", "MP,PRXY,1,0.3"]
    lines += [f"K,{j + 1},{x:.9g},{z:.9g}" for j, (x, z) in enumerate(p["outline"])]
    lines += [f"L,{j + 1},{(j + 1) % n + 1}" for j in range(n)]
    c = p["round"]  # the lines before and after that corner
    lines += [f"LFILLT,{c or n},{c + 1},{p['r']:.9g}", "AL,ALL", f"LESIZE,{n + 1},,,{16 * k}", f"ESIZE,{small / (3 * k):.9g}", "MSHAPE,0,2D", "MSHKEY,0", "AMESH,ALL",
              f"NSEL,S,LOC,Y,{p['held']:.9g}", "D,ALL,ALL,0", "NSEL,ALL"]
    lines += [f"SFL,{j},PRES,{q:.12g}" for j, q in p["press"]]
    return "\n".join([*lines, "FINISH", "/SOLU", "SOLVE", "FINISH", ""])


def axis(i: int, m, work: Path) -> dict:
    """Round parts, a stepped shaft that is pulled and a pot under inner pressure, against ANSYS's own flat axisymmetric elements."""
    from hard import Light
    from run import STEEL, pick
    from simlink.part.loads import Load
    from simlink.part.mesher import read_part
    from simlink.part.template import AWAY, Setup
    _, u = rng_of("axis", i)
    if i % 2:
        D2 = u(12, 20)
        D1, L1, L2, r = round(D2 * u(1.3, 2), 2), u(25, 40), u(30, 50), round(D2 * u(0.05, 0.2), 2)
        force = 10000.0
        p = {"outline": [[0, 0], [D1 / 2, 0], [D1 / 2, L1], [D2 / 2, L1], [D2 / 2, L1 + L2], [0, L1 + L2]], "round": 3, "r": r, "held": 0.0, "wall": D2 / 4, "press": [[5, -force / (np.pi * D2 * D2 / 4)]]}
    else:
        a, wall, bottom, h = u(15, 30), u(3, 8), u(4, 10), u(50, 90)
        r, b = round(min(wall, bottom) * u(0.4, 1.2), 2), round(a + wall, 2)
        p = {"outline": [[0, 0], [b, 0], [b, h], [a, h], [a, bottom], [0, bottom]], "round": 4, "r": r, "held": h, "wall": min(wall, bottom), "press": [[4, 10.0], [5, 10.0], [7, 10.0]]}
    draw({"shape": "round", **p}, work / "axis.step")
    part = read_part(work / "axis.step", work / "axis")
    if i % 2:
        loads = [Load(pick(part, ["flat", 2, L1 + L2]), force, "N", "Z", 1)]
    else:
        inside = [f.id for f in part.faces if f.kind == "hole" or f.kind in ("inner", "curved") or f.normal and abs(f.normal[2]) > 0.99 and abs(f.center[2] - bottom) < 1e-3]
        assert len(inside) == 3, [(f.kind, f.center) for f in part.faces]
        loads = [Load(q, 10.0, "MPa", "n") for q in inside]
    s = Setup(STEEL, [pick(part, ["flat", 2, p["held"]])], loads)
    assert s.problem(part) is None, s.problem(part)
    out, flat = {"part": "shaft" if i % 2 else "pot", "app": app(m, work / "axis.step", part, s, work / "app")[2]}, []
    for k in (1, 2, 4, 8, 16):  # until twice as fine changes nothing any more
        if len(flat) > 1 and abs(flat[-1]["s"] / flat[-2]["s"] - 1) < 0.003:
            break
        (work / "flat.inp").write_text(flat_model(p, k), encoding="ascii")
        m.input(str(work / "flat.inp"))
        m.post1()
        m.set("LAST")
        y, eqv = (np.asarray(m.get_array("NODE", "", *q), float) for q in (("LOC", "Y"), ("S", "EQV")))
        ux, uy = (np.asarray(m.get_array("NODE", "", "U", q), float) for q in "XY")
        m.finish()
        far = abs(y - p["held"]) > AWAY * part.diagonal
        flat.append({"s": float(eqv[far].max()), "u": float(np.hypot(ux, uy).max()), "nodes": len(y)})
    m.run("FINISH")
    m.run("/CLEAR,NOSTART")
    return out | {"flat": flat}


def report() -> None:
    all_ = {w: [json.loads(p.read_text(encoding="utf-8")) for p in sorted(RAW.glob(f"other_{w}_*.json"))] for w in EACH}
    pct = lambda a, b: round(100 * (a / b - 1), 3)  # noqa: E731
    rows = {"turned": [{"part": f"{d['part']} {d['i'] // len(TURNED) + 21}", "way": k + 1, "live": round(q["live_s"], 3), "solved": round(q["s"], 3), "stress_diff_pct": pct(q["live_s"], q["s"]), "move_diff_pct": pct(q["live_u"], q["u"]),
                        "settled": q["settled"], "date": d["date"], "ansys": d["ansys"], "commit": d["commit"]} for d in all_["turned"] for k, q in enumerate(d["ways"])],
            "sizes": [{"part": f"{d['part']} {d['i'] + 1}", "changed": d["keys"], "refused": d.get("refused", ""), **({} if "refused" in d else {
                "volume_diff_pct": pct(*d["volume"][:2]), "area_diff_pct": pct(*d["area"]), "stress": round(d["app"]["s"], 3), "drawn": round(d["drawn"]["s"], 3), "stress_diff_pct": pct(d["app"]["s"], d["drawn"]["s"]),
                "move_diff_pct": pct(d["app"]["u"], d["drawn"]["u"])}), "date": d["date"], "ansys": d["ansys"], "commit": d["commit"]} for d in all_["sizes"]],
            "axis": [{"part": f"{d['part']} {d['i'] + 1}", "stress": round(d["app"]["s"], 3), "flat": round(d["flat"][-1]["s"], 3), "stress_diff_pct": pct(d["app"]["s"], d["flat"][-1]["s"]), "move_diff_pct": pct(d["app"]["u"], d["flat"][-1]["u"]),
                      "flat_mesh_pct": pct(d["flat"][-2]["s"], d["flat"][-1]["s"]), "settled": d["app"]["settled"], "date": d["date"], "ansys": d["ansys"], "commit": d["commit"]} for d in all_["axis"]]}
    for what, mine in rows.items():
        if not mine:
            continue
        with (HERE / f"other_{what}.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, max(mine, key=len))
            w.writeheader()
            w.writerows(mine)
        ok = [q for q in mine if "stress_diff_pct" in q]
        s, u = (np.array([q[k] for q in ok]) for k in ("stress_diff_pct", "move_diff_pct"))
        print(f"{what}: {len(ok)} of {len(mine)}; stress median {np.median(abs(s)):.2f} %, 95 of 100 within {np.percentile(abs(s), 95):.2f} %, {s.min():+.2f} to {s.max():+.2f} %; too low by more than 10 %: {(s < -10).sum()}; "
              f"displacement 95 of 100 within {np.percentile(abs(u), 95):.3f} %, at most {abs(u).max():.3f} %"
              + (f"; volume at most {max(abs(q['volume_diff_pct']) for q in ok):.4f} %, area {max(abs(q['area_diff_pct']) for q in ok):.4f} %" if what == "sizes" else ""))


def main(what: list[str]) -> None:
    from run import REPO, launch_mapdl, start_mapdl  # puts the app on the path
    k = ctypes.windll.kernel32  # the person at the computer goes first
    k.GetCurrentProcess.restype, k.SetPriorityClass.argtypes = ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_uint32]
    k.SetPriorityClass(k.GetCurrentProcess(), 0x4000)
    RAW.mkdir(exist_ok=True)
    jobs = [(w, i) for w in what for i in range(EACH[w]) if not (RAW / f"other_{w}_{i:02d}.json").exists()]
    m = start_mapdl(launcher=lambda **k: launch_mapdl(port=int(os.environ.get("HARD_PORT", 50150)), **k))
    of = {"ansys": str(m.version), "date": time.strftime("%Y-%m-%d"), "commit": subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()}
    try:
        for w, i in jobs:
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
                t0, out = time.time(), {**globals()[w](i, m, Path(d)), "i": i, **of}
            (RAW / f"other_{w}_{i:02d}.json").write_text(json.dumps(out), encoding="utf-8")
            print(w, i, round(time.time() - t0), "s", json.dumps(out)[:700], flush=True)
    finally:
        m.exit()


if __name__ == "__main__":
    if sys.argv[1] == "--draw":
        _draw(json.loads(Path(f"{sys.argv[2]}.json").read_text()), sys.argv[2])
    elif sys.argv[1] == "report":
        report()
    else:
        main(sys.argv[1:])
