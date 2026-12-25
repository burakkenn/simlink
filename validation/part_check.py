"""Kendi parçan against theory, SimLink's own 2D plate and itself, in real ANSYS: python validation/part_check.py [NAME...]

Values are read where the theory is, not where the page shows its highest. Needs a licence (İTÜ VPN).
Every check goes into part/results.csv with its date, the ANSYS version and the commit."""
from __future__ import annotations

import base64
import csv
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "tests")]

from parts import make  # noqa: E402

from simlink import runner  # noqa: E402
from simlink.part import assembly, beyond, doctor, live, many  # noqa: E402
from simlink.part.loads import Pin, Load, Weight  # noqa: E402
from simlink.part.mesher import Bench, read_part  # noqa: E402
from simlink.part.template import PartMaterial, PartTemplate, Setup  # noqa: E402
from simlink.part.verdict import assembly_summary, summary  # noqa: E402
from simlink.session import start_mapdl  # noqa: E402
from simlink.templates.plate import PLATE  # noqa: E402

STEEL = PartMaterial(210000, 0.3, 1e5, 7.85)
NAMES = ("plate", "beam", "round", "sharp", "pressure", "hole", "weight", "pull", "bend", "glued", "metals", "opens", "presses", "live", "doctor", "many", "tube",
         "cavity", "twist", "disc", "arch", "turned", "cut", "leaves", "hardens", "net", "burst", "buckles")


def flat(part, axis, at):
    return next(f.id for f in part.faces if f.normal and abs(f.normal[axis]) > 0.99 and abs(f.center[axis] - at) < 1e-3)


class Kept:
    """One ANSYS for all checks: a study must not close it."""

    def __init__(self, m):
        self._m = m

    def __getattr__(self, name):
        return (lambda *a, **k: None) if name in ("exit", "_mapdl_process") else getattr(self._m, name)


def past_yield(name: str, m, work: Path) -> list[tuple[str, bool]]:
    """A 200 x 10 x 20 bar held at one end, without hardening, against the theory of plastic bars and beams."""
    step, sy = make("beam", work / f"{name}.step"), 235.0
    part = read_part(step, work)
    times, first = (0.8, sy * 200) if name == "pull" else (1.4, sy * 10 * 20 ** 2 / 6 / 200)  # of the load at which it starts to yield
    load = Load(flat(part, 0, 200), times * first, "N", "X" if name == "pull" else "Z", 1 if name == "pull" else -1)
    t = PartTemplate(step, part, Setup(PartMaterial(210000, 0.3, sy), [flat(part, 0, 0)], [load]), work / name)
    t0 = time.time()
    out = beyond.solve(t, m, work, None)
    print(f"   {out['code']} limit {out['limit']} by {out['limit_by']}  u {out['u_max']:.4f} left {out['u_left']:.4f}  {time.time() - t0:.0f} s", flush=True)
    if name == "pull":  # gives way when the whole section yields
        return [(f"carries {out['limit']:.3f} times the load, theory {1 / times}", abs(out["limit"] * times - 1) < 0.02), ("called a collapse", out["limit_by"] == beyond.COLLAPSE)]
    elastic = first * 200 ** 3 / (3 * 210000 * 10 * 20 ** 3 / 12)
    theory = (5 - (3 + times) * (3 - 2 * times) ** 0.5) / times ** 2 * elastic
    held = out["limit"] * times  # 1.5 for a free section, up to 2 / sqrt(3) times that where the held face keeps it from thinning
    return [(f"tip {out['u_max']:.4f}, theory {theory:.4f} mm", abs(out["u_max"] / theory - 1) < 0.03),
            (f"left {out['u_left']:.4f}, theory {theory - times * elastic:.4f} mm", abs(out["u_left"] - theory + times * elastic) < 0.03 * theory),
            (f"gives way at {held:.3f} times first yield, theory 1.5 to 1.732", 1.5 <= held <= 1.732)]


def summed(m, work: Path) -> list[tuple[str, bool]]:
    """Canlı dene: a bracket under a slanted force on its hole, solved as it is and as the sum of the eight loads of a pin."""
    step = make("bracket", work / "live.step")
    part, way, force = read_part(step, work), np.array([0.48, -0.6, 0.64]), 1500.0
    hole = next(f.id for f in part.faces if f.kind == "hole" and abs(f.dims[0] - 12) < 0.01)
    setup = Setup(PartMaterial(68900, 0.33, 276, 2.7), [flat(part, 0, 0)], [Load(hole, force, "N", "v", 1, way.tolist())])
    rows, folder = runner.run_study(PartTemplate(step, part, setup, work / "live"), [{"E": 68900.0, "nu": 0.33}], mapdl_factory=lambda: Kept(m), out_root=work / "runs")
    o, t0 = rows[0].outputs, time.time()
    live.solve(PartTemplate(step, part, setup, work / "live2"), m, folder, rows[0].mesh_level)
    took, d = time.time() - t0, json.loads((Path(folder) / live.NAME).read_text(encoding="utf-8"))
    c, (i, j), top = Pin(*np.array(d["pin"])).shares(way[None])[0], live.pairs(8), {}
    for k in ("watch", "edge", "move"):
        six = np.frombuffer(base64.b64decode(d[k]["m"]), "<f4").reshape(-1, 36)
        top[k] = float(np.sqrt((six @ (np.where(i == j, 1, 2) * c[i] * c[j])).max())) * force / d["N"]
    print(f"   mesh {rows[0].mesh_level}, {o['nodes']} nodes, eight loads in {took:.0f} s, points kept {[len(d[k]['at']) * 3 // 16 for k in top]} of {d['n']}, file {(Path(folder) / live.NAME).stat().st_size / 1e6:.1f} MB", flush=True)
    return [(f"{k}: summed {top[k]:.6g}, solved {o[of]:.6g}", abs(top[k] / o[of] - 1) < 0.01) for k, of in (("watch", "s_watch"), ("edge", "s_edge"), ("move", "u_max"))]


def cured(m, work: Path) -> list[tuple[str, bool]]:
    """Parça doktoru on a beam held at one end: stress goes with 1 / (width · height²), whatever is changed."""
    step = make("beam", work / "doctor.step")
    part = read_part(step, work)
    setup = Setup(PartMaterial(210000, 0.3, 250, 7.85), [flat(part, 0, 0)], [Load(flat(part, 0, 200), 500, "N", "Z", -1)])
    rows, folder = runner.run_study(PartTemplate(step, part, setup, work / "sick"), [{"E": 210000.0, "nu": 0.3}], mapdl_factory=lambda: Kept(m), out_root=work / "runs")
    row = {"outputs": rows[0].outputs, "say": None}
    bench = Bench(step, part, work / "bench")
    try:
        d = doctor.Doctor(folder, work / "cure", step, part, setup, row, bench.put, bench.compare, PartTemplate, lambda p: {}, print, lambda: False)
        d.run(m)
    finally:
        bench.close()
    said = d.keep(True)
    out = [(f"{said['n']} changes solved, {d.left_out} left out", said["n"] >= 5 and not d.left_out)]
    for q in d.tries:
        want = 1.0
        for c in q.changes:
            want *= (c.old / c.new) ** (2 if abs(c.axis[2]) > 0.9 else 1)
        out.append((f"{[(c.old, c.new) for c in q.changes]}: stress × {q.s / d.before.s:.4f}, theory {want:.4f}", abs(q.s / d.before.s / want - 1) < 0.02))
    return out


def spread(m, work: Path) -> list[tuple[str, bool]]:
    """1000 parça on the same beam: its sizes a fifth smaller and larger."""
    step = make("beam", work / "many.step")
    part = read_part(step, work)
    setup = Setup(PartMaterial(210000, 0.3, 250, 7.85), [flat(part, 0, 0)], [Load(flat(part, 0, 200), 500, "N", "Z", -1)])
    rows, folder = runner.run_study(PartTemplate(step, part, setup, work / "one"), [{"E": 210000.0, "nu": 0.3}], mapdl_factory=lambda: Kept(m), out_root=work / "runs")
    bench, t0 = Bench(step, part, work / "bench2"), time.time()
    try:
        said = many.Many(folder, work / "sizes", part, setup, {"outputs": rows[0].outputs}, bench.put, PartTemplate, print, lambda: False).solve(m)
    finally:
        bench.close()
    out = [(f"{len(said['sizes'])} sizes in {time.time() - t0:.0f} s, {said['left_out']} left out", len(said["sizes"]) >= 2 and not said["left_out"])]
    for q in said["sizes"]:
        for at, s in zip(q["at"][::2], q["s"][::2]):
            want = (q["old"] / at) ** (2 if abs(q["axis"][2]) > 0.9 else 1)
            out.append((f"{q['old']:g} -> {at:g} mm: stress x {s / said['s']:.4f}, theory {want:.4f}", abs(s / said["s"] / want - 1) < 0.02))
    return out


def limits(name: str, m, work: Path) -> list[tuple[str, bool]]:
    """Beyond yield where the answer is exact, or lies between two exact ones."""
    step, sy = make({"hardens": "beam", "net": "plate", "burst": "tube"}[name], work / f"{name}.step"), 235.0
    part, curve = read_part(step, work), None
    if name == "hardens":
        fixed, load, curve = [flat(part, 0, 0)], Load(flat(part, 0, 200), 280 * 200, "N", "X"), [[0, 235], [0.02, 300], [0.05, 340]]
    elif name == "net":
        fixed, load = [flat(part, 0, -100)], Load(flat(part, 0, 100), 40000, "N", "X")
    else:
        fixed, load = [flat(part, 2, 0)], Load(next(f.id for f in part.faces if f.kind == "hole"), 150, "MPa", "n")
    seen = []

    class Watched(PartTemplate):
        def plastic(self, m, mesh, *a):
            seen.append((mesh, super().plastic(m, mesh, *a)))
            return seen[-1][1]

    out = beyond.solve(Watched(step, part, Setup(PartMaterial(210000, 0.3, sy), fixed, [load]), work / name), m, work, curve)
    print(f"   {out['code']} limit {out['limit']} by {out['limit_by']}  u {out['u_max']:.4f} left {out['u_left']}", flush=True)
    if name == "net":
        held, want = out["limit"] * 40000, sy * 40 * 5
        return [(f"gives way at {held:.0f} N, theory {want:.0f} N", abs(held / want - 1) < 0.03)]
    if name == "burst":
        held, low = out["limit"] * 150, sy * np.log(2)
        return [(f"gives way at {held:.1f} MPa, theory {low:.1f} to {low * 2 / 3 ** 0.5:.1f} MPa", 0.98 * low < held < 1.02 * low * 2 / 3 ** 0.5)]
    mesh, path = seen[-1]

    def strain(u):  # of a line through the middle part
        look = (mesh.xyz[:, 0] > 60) & (mesh.xyz[:, 0] < 160)
        return float(np.polyfit(mesh.xyz[look, 0], u[look, 0], 1)[0])
    stays = 0.02 * (280 - 235) / (300 - 235)
    return [(f"{what} {got:.6f}, theory {want:.6f}", abs(got / want - 1) < 0.01) for what, got, want in
            (("strain under load", strain(path.states[-1].u), 280 / 210000 + stays), ("strain that stays", strain(path.left.u), stays))]


def solved(m, work: Path, name: str, step: Path, setup, part):
    """The app's own solve: its numbers, the mesh and the results at its nodes."""
    seen = {}

    class Watched(PartTemplate):
        def _ansys(self, *a):
            seen["vm"], seen["u"], seen["r"] = out = super()._ansys(*a)
            seen["mesh"] = a[1]
            return out

    rows, folder = runner.run_study(Watched(step, part, setup, work / name), [{"E": 210000.0, "nu": 0.3}], mapdl_factory=lambda: Kept(m), out_root=work / "runs")
    if rows[0].status != "tamam":
        raise SystemExit(f"{name}: {rows[0].status} {rows[0].message}")
    print(f"   {name}: meshes {[round(q['value'], 2) for q in rows[0].mesh]} nodes {rows[0].outputs['nodes']}  u {rows[0].outputs['u_max']:.5f}", flush=True)
    return rows[0].outputs, seen


def exact(name: str, m, work: Path) -> list[tuple[str, bool]]:
    """Problems with an exact elastic solution, or the same problem posed in another way."""
    near = lambda what, got, want, by: (f"{what} {got:.5g}, wanted {want:.5g}", abs(got / want - 1) < by)  # noqa: E731
    if name == "turned":
        out, base = [], None
        for how in ("", "@turned", "@big", "@inch"):
            step = make("bracket" + how, work / f"bracket{how[1:]}.step")
            part = read_part(step, work)
            way, k, turn = np.array([0.48, -0.6, 0.64]), 10 if how == "@big" else 1, np.eye(3)
            if how == "@turned":
                n = np.array([1, 2, 3]) / 14 ** 0.5
                c = np.array([[0, -n[2], n[1]], [n[2], 0, -n[0]], [-n[1], n[0], 0]])
                turn = np.eye(3) + np.sin(0.9) * c + (1 - np.cos(0.9)) * c @ c
            if not how:
                ids = [flat(part, 0, 0), next(f.id for f in part.faces if f.kind == "hole" and abs(f.dims[0] - 12) < 0.01)]
                at = [np.array(part.face(i).center) for i in ids]
            shift = np.array([37, -21, 55]) if how == "@turned" else 0
            ids = [min(part.faces, key=lambda f: np.linalg.norm(np.array(f.center) - (k * turn @ c + shift))).id for c in at]
            o, _ = solved(m, work, "turned" + how[1:], step, Setup(STEEL, ids[:1], [Load(ids[1], 1500 * k * k, "N", "v", 1, (turn @ way).tolist())]), part)
            base = base or o
            if how:
                out += [near(f"{how[1:]}: highest stress", o["s_watch"], base["s_watch"], 0.02), near(f"{how[1:]}: displacement", o["u_max"] / k, base["u_max"], 0.002)]
        return out
    step = make(name, work / f"{name}.step")
    part = read_part(step, work)
    if name == "cut":
        whole = make("round", work / "whole.step")
        w = read_part(whole, work)
        a, _ = solved(m, work, "whole", whole, Setup(STEEL, [flat(w, 0, 0)], [Load(flat(w, 0, 60), 300, "N", "Z", -1)]), w)
        held = [f.id for f in part.faces if f.normal and abs(f.normal[0]) > 0.99 and abs(f.center[0]) < 1e-3]
        b, _ = solved(m, work, "cut", step, Setup(STEEL, held, [Load(flat(part, 0, 60), 300, "N", "Z", -1)], materials=[STEEL, STEEL]), part)
        return [near("highest stress in two pieces", b["s_watch"], a["s_watch"], 0.02), near("displacement", b["u_max"], a["u_max"], 0.002)]
    if name == "cavity":
        o, _ = solved(m, work, name, step, Setup(STEEL, [flat(part, 0, 0)], [Load(flat(part, 0, 100), 1e6, "N", "X")]), part)
        a, b = (100 * v / (2 * (7 - 5 * 0.3)) for v in (27 - 15 * 0.3, 15 * 0.3 - 3))  # along the pull, and around, on the hole's equator
        return [near("highest stress on the page", o["s_watch"], (a * a - a * b + b * b) ** 0.5, 0.02)]
    if name == "twist":
        ends = [flat(part, 0, 50), flat(part, 0, -50)]
        o, q = solved(m, work, name, step, Setup(STEEL, [flat(part, 2, 0)], [Load(ends[0], 1000, "N", "Y"), Load(ends[1], 1000, "N", "Y", -1)]), part)
        x, u = q["mesh"].xyz, q["u"]
        rim = np.isclose(np.hypot(x[:, 0], x[:, 1]), 10, atol=1e-3) & (x[:, 2] > 25) & (x[:, 2] < 85)
        corner = rim & np.isin(np.arange(len(x)), q["mesh"].tets[:, :4]) & (np.abs(x[:, 2] - 55) < 10)
        turn = (x[rim, 0] * u[rim, 1] - x[rim, 1] * u[rim, 0]) / 100
        return [near("stress halfway", float(q["vm"][corner].mean()), 3 ** 0.5 * 16 * 1e5 / (np.pi * 20 ** 3), 0.01),
                near("twist per mm", float(np.polyfit(x[rim, 2], turn, 1)[0]), 1e5 / (210000 / 2.6 * np.pi * 20 ** 4 / 32), 0.02)]
    if name == "disc":
        rim = next(f.id for f in part.faces if f.kind == "cylinder")
        o, q = solved(m, work, name, step, Setup(STEEL, [rim], [Load(flat(part, 2, 4), 2, "MPa", "n")]), part)
        x, r = q["mesh"].xyz, np.hypot(q["mesh"].xyz[:, 0], q["mesh"].xyz[:, 1])
        mid = np.isin(np.arange(len(x)), q["mesh"].tets[:, :4]) & np.isclose(x[:, 2], 0) & (r < 5)
        flex, shear = 2 * 50 ** 4 / (64 * 210000 * 4 ** 3 / (12 * 0.91)), 2 * 50 ** 2 / (4 * 5 / 6 * 210000 / 2.6 * 4)
        return [near("stress in the middle", float(q["vm"][mid].mean()), 3 * 1.3 / 8 * 2 * (50 / 4) ** 2, 0.03), near("deflection", o["u_max"], flex + shear, 0.03)]
    if name == "arch":
        o, q = solved(m, work, name, step, Setup(STEEL, [flat(part, 0, 0)], [Load(flat(part, 1, 0), 1000, "N", "X")]), part)
        x, a, b = q["mesh"].xyz, 30.0, 50.0
        r, th = np.hypot(x[:, 0], x[:, 1]), np.degrees(np.arctan2(x[:, 1], x[:, 0]))
        look = np.isin(np.arange(len(x)), q["mesh"].tets[:, :4]) & np.isclose(r, a, atol=1e-3) & (th > 40) & (th < 60)
        k = 1000 / 10 / (a * a - b * b + (a * a + b * b) * np.log(b / a)) * (2 * a - 2 * b * b / a)
        return [near("inner edge, share of the exact stress", float(np.mean(q["vm"][look] / np.abs(k * np.sin(np.radians(th[look]))))), 1, 0.02)]
    held = [f.id for f in part.faces if f.normal and abs(f.normal[0]) > 0.99 and abs(f.center[0]) < 1e-3]  # the two leaves
    end = next(f.id for f in part.faces if f.normal and f.normal[0] > 0.99 and abs(f.center[2] - 15) < 1e-3)
    o, _ = solved(m, work, name, step, Setup(STEEL, held, [Load(end, 250, "N", "Z", -1)], materials=[STEEL, STEEL], loose=[[1, 2]]), part)
    return [near("deflection", o["u_max"], 125 * 200 ** 3 / (3 * 210000 * 10 * 10 ** 3 / 12) + 125 * 200 / (5 / 6 * 100 * 210000 / 2.6), 0.03)]


def buckles(m, work: Path) -> list[tuple[str, bool]]:
    """Held at one end: Euler's column, in one piece and in two, and the narrow beam that turns over sideways (Prandtl and Michell, 1899)."""
    out = []
    euler = lambda i, long: np.pi ** 2 * 210000 * i / (4 * long ** 2)  # noqa: E731
    # the blade, 30 high, 3 thick: Timoshenko and Gere's column for a cantilever, with what its height bends (first bracket) and with its root
    # held against warping (second). Without these two the plain formula is 5.7 % lower
    weak, strong, twist, warp = 210000 * 30 * 3 ** 3 / 12, 210000 * 3 * 30 ** 3 / 12, 210000 / 2.6 * 30 * 3 ** 3 / 3 * (1 - 0.63 * 3 / 30), 210000 * (30 * 3) ** 3 / 144
    blade = 4.013 * (weak * twist) ** 0.5 / 300 ** 2 / ((1 - weak / strong) * (1 - twist / strong)) ** 0.5 / (1 - (warp / twist) ** 0.5 / 300) ** 2
    for name, long, load, want, by in (("strut", 200, Load(0, 1000, "N", "X", -1), euler(10 ** 4 / 12, 200) / 1000, 0.02),
                                       ("strut2", 200, Load(0, 1000, "N", "X", -1), euler(10 ** 4 / 12, 200) / 1000, 0.02),
                                       ("strip", 200, Load(0, 1000, "N", "X", -1), euler(20 * 4 ** 3 / 12, 200) / 1000, 0.02),
                                       ("strip", 200, Load(0, 1, "N", "X", -1), euler(20 * 4 ** 3 / 12, 200), 0.02),  # a light load, far from both
                                       ("blade", 300, Load(0, 100, "N", "Z", -1), blade / 100, 0.05),
                                       ("strip", 200, Load(0, 1000, "N", "X", 1), None, 0),  # pulled: never
                                       ("strip", 200, Load(0, 1, "N", "X", 1), None, 0)):
        step = make(name, work / f"{name}.step")
        part = read_part(step, work)
        steel = PartMaterial(210000, 0.3, 1000 if name == "blade" else 235)  # the blade of mild steel would yield first, and then buckling is not looked for
        setup = Setup(steel, [flat(part, 0, 0)], [Load(flat(part, 0, long), load.value, load.unit, load.dir, load.sign)], materials=[steel, steel] if part.many else [])
        o, _ = solved(m, work, name, step, setup, part)
        got, what = o["buckle"], {"strut": "column", "strut2": "column in two pieces", "strip": "flat strip", "blade": "narrow beam turning over"}[name]
        if want is None:
            out.append((f"{what} pulled: {got}, wanted none", got is None and o["buckle_ok"] == 1))
        else:
            out.append((f"{what}: buckles at {got:.4g} times the load, wanted {want:.4g}" if got else f"{what}: none found, wanted {want:.4g}", got is not None and abs(got / want - 1) < by))
    return out


def check(name: str, m, work: Path) -> list[tuple[str, bool]]:
    if name == "buckles":
        return buckles(m, work)
    if name in ("hardens", "net", "burst"):
        return limits(name, m, work)
    if name in ("cavity", "twist", "disc", "arch", "turned", "cut", "leaves"):
        return exact(name, m, work)
    if name == "live":
        return summed(m, work)
    if name == "doctor":
        return cured(m, work)
    if name == "many":
        return spread(m, work)
    if name in ("pull", "bend"):
        return past_yield(name, m, work)
    shape = {"pressure": "beam", "weight": "beam", "hole": "plate", "glued": "halves", "metals": "halves", "opens": "halves", "presses": "halves"}.get(name, name)
    step = make(shape, work / f"{shape}.step")
    part = read_part(step, work)
    if name == "plate":
        fixed, loads = [flat(part, 0, -100)], [Load(flat(part, 0, 100), 10000, "N", "X")]
    elif name in ("beam", "glued"):
        fixed, loads = [flat(part, 0, 0)], [Load(flat(part, 0, 200), 500, "N", "Z", -1)]
    elif name == "metals":
        fixed, loads = [flat(part, 0, 0)], [Load(flat(part, 0, 200), 1000, "N", "X")]
    elif name in ("opens", "presses"):  # held at both ends, only the right half is heavy
        fixed, loads = [flat(part, 0, 0), flat(part, 0, 200)], []
    elif name == "pressure":
        fixed, loads = [flat(part, 0, 0)], [Load(flat(part, 2, 20), 0.25, "MPa", "n")]
    elif name == "weight":
        fixed, loads = [flat(part, 0, 0)], []
    elif name == "tube":
        fixed, loads = [flat(part, 2, 0)], [Load(next(f.id for f in part.faces if f.kind == "hole"), 50, "MPa", "n")]
    elif name == "hole":
        fixed, loads = [flat(part, 0, -100)], [Load(next(f.id for f in part.faces if f.kind == "hole"), 50, "MPa", "n")]
    else:
        fixed, loads = [flat(part, 0, 0)], [Load(flat(part, 0, 60), 300, "N", "Z", -1)]
    more = {}
    if name in ("glued", "metals"):
        more = {"materials": [STEEL, PartMaterial(70000, 0.3, 1e5, 2.7) if name == "metals" else STEEL]}
    elif name in ("opens", "presses"):
        more = {"materials": [PartMaterial(210000, 0.3, 1e5, 1e-9), STEEL], "loose": [[1, 2]], "weight": Weight("X", 1 if name == "opens" else -1)}
    elif name == "weight":
        more = {"weight": Weight()}
    setup = Setup(STEEL, fixed, loads, **more)
    seen = {}

    class Watched(PartTemplate):
        def _ansys(self, *a):
            seen["vm"], seen["u"], seen["r"] = out = super()._ansys(*a)
            seen["mesh"] = a[1]
            seen["sx"] = component(m)
            return out

    t0 = time.time()
    rows, folder = runner.run_study(Watched(step, part, setup, work / name), [{"E": 210000.0, "nu": 0.3}],
                               mapdl_factory=lambda: Kept(m), out_root=work / "runs")
    r = rows[0]
    if r.status != "tamam":
        return [(f"{r.status}: {r.message}", False)]
    values = [q["value"] for q in r.mesh]
    thickness = 2 * part.volume / part.area
    said = (assembly_summary(r.outputs, assembly.read(folder), [q.sy for q in setup.materials], thickness) if setup.materials else
            summary(r.outputs, values, STEEL.sy, thickness))
    print(f"   meshes {[round(v, 2) for v in values]} nodes {r.outputs['nodes']} {time.time() - t0:.0f} s  edge {r.outputs['s_edge']:.3g}"
          f"  u {r.outputs['u_max']:.5f}  reaction {np.round(seen['r'], 3)}  {said['code']}", flush=True)
    x, sx = seen["mesh"].xyz, seen["sx"]
    corner = np.isin(np.arange(len(x)), seen["mesh"].tets[:, :4])
    if name == "plate":
        side = corner & np.isclose(np.abs(x[:, 1]), 5, atol=1e-3) & (np.abs(x[:, 0]) < 0.3)
        order = np.argsort(x[side][:, 2])
        z, s = x[side][order, 2], sx[side][order]
        mean = np.trapezoid(s, z) / (z[-1] - z[0])
        flat2d = PLATE.solve(m, dict(W=50, L=200, t=5, d=10, F=10000, E=210000, nu=0.3), 1)["sigma_max"]
        return [(f"hole edge, mean through the thickness {mean:.2f}, SimLink 2D {flat2d:.2f} MPa", abs(mean / flat2d - 1) < 0.01),
                ("settled", said["code"] == "holds")]
    if name == "tube":  # Lamé, open ends, read halfway up where the fixed end is not felt
        r, mid = np.hypot(x[:, 0], x[:, 1]), corner & (np.abs(x[:, 2] - 60) < 6)
        out = []
        for at, want in ((10, 50 * (400 + 100) / (400 - 100)), (20, 2 * 50 * 100 / (400 - 100))):
            top = mid & np.isclose(r, at, atol=1e-3) & (np.abs(x[:, 0]) < 0.08 * at)  # there X runs around the tube
            sin2 = (x[top, 0] / at) ** 2  # X is off the way around by this angle; across it is the pressure inside and nothing outside
            hoop = float(((sx[top] + (50 if at == 10 else 0) * sin2) / (1 - sin2)).mean())
            out.append((f"hoop stress at r = {at}: {hoop:.3f}, theory {want:.3f} MPa ({top.sum()} places)", abs(hoop / want - 1) < 0.01))
        wall = mid & np.isclose(r, 20, atol=1e-3)
        grows, want = float(((seen["u"][:, :2] * x[:, :2]).sum(axis=1)[wall] / 20).mean()), 2 * 50 * 100 * 20 / (210000 * 300)
        return [*out, (f"outside grows by {grows:.6f}, theory {want:.6f} mm", abs(grows / want - 1) < 0.01)]
    if name == "metals":
        tip = float(seen["u"][np.isclose(x[:, 0], 200), 0].mean())
        theory = 1000 / 200 * (100 / 210000 + 100 / 70000)
        return [(f"tip {tip:.5f}, theory {theory:.5f} mm", abs(tip / theory - 1) < 0.01)]
    if name in ("opens", "presses"):
        own = seen["mesh"].own
        middle = (own.of == 1) & np.isin(np.arange(len(own.of)), own.cells[:, :4]) & (np.abs(x[own.node, 0] - 50) < 8)
        s, force = float(seen["vm"][middle].mean()), 7.85e-6 * 9.80665 * 20000
        theory = 0.0 if name == "opens" else force / 4 / 200  # pressed on, the left half carries a quarter
        return [(f"stress in the left half {s:.3e}, theory {theory:.3e} MPa", abs(s - theory) < 0.02 * force / 4 / 200),
                (f"reaction {np.round(seen['r'], 4)}, weight {force:.4f} N", abs(abs(seen["r"][0]) / force - 1) < 1e-3)]
    if name in ("beam", "glued"):
        inertia = 10 * 20 ** 3 / 12
        mid = corner & np.isclose(x[:, 2], 20) & (np.abs(x[:, 0] - 100) < 8)
        ratio = float(np.mean(sx[mid] / (500 * (200 - x[mid, 0]) * 10 / inertia)))
        tip = float(-seen["u"][np.isclose(x[:, 0], 200), 2].mean())
        theory = 500 * 200 ** 3 / (3 * 210000 * inertia) + 500 * 200 / (5 / 6 * 200 * 210000 / 2.6)
        return [(f"bending stress / theory {ratio:.4f}", abs(ratio - 1) < 0.01), (f"tip {tip:.4f}, theory {theory:.4f} mm", abs(tip / theory - 1) < 0.01)]
    if name == "weight":
        q, inertia = 7.85e-6 * 9.80665 * 200, 10 * 20 ** 3 / 12  # N per mm of length
        mid = corner & np.isclose(x[:, 2], 20) & (np.abs(x[:, 0] - 100) < 8)
        ratio = float(np.mean(sx[mid] / (q * (200 - x[mid, 0]) ** 2 / 2 * 10 / inertia)))
        tip = float(-seen["u"][np.isclose(x[:, 0], 200), 2].mean())
        theory = q * 200 ** 4 / (8 * 210000 * inertia) + q * 200 ** 2 / 2 / (5 / 6 * 200 * 210000 / 2.6)
        own = gravity(m)
        apart = float(np.abs(own - seen["u"]).max() / np.abs(own).max())
        return [(f"bending stress / theory {ratio:.4f}", abs(ratio - 1) < 0.01), (f"tip {tip:.3e}, theory {theory:.3e} mm", abs(tip / theory - 1) < 0.01),
                (f"reaction {seen['r'][2]:.5f}, weight {q * 200:.5f} N", abs(seen["r"][2] / (q * 200) - 1) < 1e-3),
                (f"displacement against ANSYS's own ACEL: apart by {apart:.1e}", apart < 1e-4)]
    if name == "round":
        return [("the fillet settles", said["code"] == "holds")]
    if name == "sharp":
        return [("the sharp corner is refused", said["code"] in ("sharp", "rough") and said["factor"] is None)]
    want = [0, 0, 0.25 * 200 * 10] if name == "pressure" else [0, 0, 0]
    return [(f"reaction {np.round(seen['r'], 4)}, wanted {want} N", np.abs(np.array(seen["r"]) - want).max() < 1e-3 * r.outputs["load_size"])]


def gravity(m) -> np.ndarray:
    """The displacement of the same model when ANSYS works the weight out itself (t, mm, s: MPa)."""
    m.prep7()
    m.fdele("ALL", "ALL")
    m.mp("DENS", 1, 7.85e-9)
    m.finish()
    m.slashsolu()
    m.acel(0, 0, 9806.65)  # upwards: the part is pressed down
    m.solve()
    m.finish()
    m.post1()
    m.set("LAST")
    u = np.asarray(m.post_processing.nodal_displacement("ALL"), float)
    m.finish()
    return u


def component(m) -> np.ndarray:
    m.post1()
    m.set("LAST")
    m.graphics("FULL")
    s = np.asarray(m.post_processing.nodal_component_stress("X"), float)
    m.finish()
    return s


def write(rows: list[dict]) -> None:
    """The checks of this run take the place of the same ones from before."""
    path = REPO / "validation" / "part" / "results.csv"
    path.parent.mkdir(exist_ok=True)
    old = list(csv.DictReader(path.open(encoding="utf-8"))) if path.exists() else []
    rows = sorted([q for q in old if q["check"] not in {r["check"] for r in rows}] + rows, key=lambda q: NAMES.index(q["check"]))
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ("check", "result", "what", "date", "ansys", "commit"))
        w.writeheader()
        w.writerows(rows)


def main(names) -> int:
    m, bad, rows = start_mapdl(), 0, []
    of = {"date": time.strftime("%Y-%m-%d"), "ansys": str(m.version), "commit": subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()}
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            for name in names or NAMES:
                print(name, flush=True)
                for text, ok in check(name, m, Path(d)):
                    bad += not ok
                    rows.append({"check": name, "result": "passed" if ok else "MISSED", "what": text, **of})
                    print("  ", "ok " if ok else "BAD", text, flush=True)
    finally:
        m.exit()
        if rows:
            write(rows)
    return bad


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
