"""What run.py leaves out, on random parts: python validation/random/more.py loads | yield [KIND...] | metals (needs ANSYS).

`yield` takes hours: every finished analysis is kept in raw/yield (not in git), and what is there is not solved again.
Empty that folder after a change in the app."""
from __future__ import annotations

import json
import pickle
import socket
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np

from run import KINDS, RAW, REPO, launch_mapdl, make, opened, pick, start_mapdl  # noqa: F401  (run puts the app on the path)
from simlink.cleanup import work_dir
from simlink.part import beyond
from simlink.part.loads import G, Load, Weight
from simlink.part.mesher import read_part
from simlink.part.template import PartMaterial, PartTemplate, Setup

SEED, RHO, SY = 20270103, 7.85, 235.0
STEEL = PartMaterial(210000, 0.3, SY, RHO)
PORTS = {"loads": 50130, "yield": 50134, "metals": 50138}
FACES = ((0, 1, 2), (0, 1, 3), (1, 2, 3), (0, 2, 3))  # of SOLID187, in ANSYS's order
DEEP = beyond.DEEP


def loads(m, work: Path) -> None:
    for k, kind in enumerate(KINDS):
        rng = np.random.default_rng([SEED, k])
        step, part, s = opened(kind, 20, work)
        free = [f.id for f in part.faces if f.id not in s.fixed]
        put = [Load(int(f), round(float(rng.uniform(1, 20)), 2), "MPa", "n", int(rng.choice([-1, 1]))) for f in rng.choice(free, 3, replace=False)]
        w = Weight(str(rng.choice(["X", "Y", "Z"])), int(rng.choice([-1, 1])))
        t = PartTemplate(step, part, replace(s, material=STEEL, loads=put, weight=w), work / f"loads_{kind}")
        assert t.setup.problem(part) is None, t.setup.problem(part)
        mesh = t._mesh(0)
        force, _ = t.forces(mesh)
        _, u, _ = t._ansys(m, mesh, force)
        at = {tuple(sorted(c[list(f)])): (e, n) for e, c in enumerate(mesh.tets[:, :4], 1) for n, f in enumerate(FACES, 1)}
        lines = ["/PREP7", "FDELE,ALL,ALL", f"MP,DENS,1,{RHO * 1e-9:.12g}", "FINISH", "/SOLU"]
        for q in put:  # as in the app: positive presses on the face
            lines += [f"SFE,{e},{n},PRES,,{q.sign * q.value:.12g}" for e, n in (at[tuple(sorted(c[:3]))] for c in mesh.faces[q.face])]
        a = [0.0, 0.0, 0.0]
        a["XYZ".index(w.dir)] = -w.sign * G * 1000  # ANSYS moves the ground, not the part
        lines += ["ACEL," + ",".join(f"{v:.12g}" for v in a), "SOLVE", "FINISH"]
        (work / "own.inp").write_text("\n".join(lines) + "\n", encoding="ascii")
        m.input(str(work / "own.inp"))
        m.post1()
        m.set("LAST")
        own = np.asarray(m.post_processing.nodal_displacement("ALL"), float)
        m.finish()
        apart = np.abs(own - u).max() / np.abs(own).max()
        print(f"loads {kind}: {[part.face(q.face).kind for q in put]} weight {w.dir}{w.sign:+d} nodes {len(u)} largest {np.abs(own).max():.3e} mm, apart by {100 * apart:.5f} %", flush=True)


def keep(path: Path, data: bytes) -> None:
    """Whole or not at all: a run that is stopped while it writes leaves no half file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    part.write_bytes(data)
    part.replace(path)


def same(a: list, b: list) -> bool:
    return all(np.shape(x) == np.shape(y) and np.allclose(x, y, rtol=1e-6, atol=1e-9) for x, y in zip(a, b))


class Keeps(PartTemplate):
    """Keeps every finished analysis beyond yield, and takes it from the disk when mesh, force and the rest are the same."""
    file, folder, nth, start = None, None, 0, None

    def plastic(self, m, mesh, force, curve, strain, watched, u0, end, tell):
        self.nth += 1
        self.start = self.start or self.first_size  # of the first mesh: smaller than usual where a thin wall yields
        path, asked = self.file.with_name(f"{self.file.name}_{self.nth}.pickle"), [mesh.xyz, mesh.tets, force, watched, u0, end, strain]
        if path.exists():
            had, out = pickle.loads(path.read_bytes())
            if same(had, asked):
                print(f"  {path.stem}: {len(mesh.xyz)} nodes, taken from the disk", flush=True)
                return out
        t0 = time.time()
        print(f"  {path.stem}: {len(mesh.xyz)} nodes, started {time.strftime('%H:%M')}", flush=True)

        def said(stage):
            print(f"    {stage} after {time.time() - t0:.0f} s", flush=True)
            tell(stage)
        out = super().plastic(m, mesh, force, curve, strain, watched, u0, end, said)
        keep(path, pickle.dumps((asked, out)))
        self.folder.mkdir(parents=True, exist_ok=True)  # Windows may have cleared the empty folder in these hours
        print(f"  {path.stem}: kept after {time.time() - t0:.0f} s", flush=True)
        return out


def on_disk(m) -> None:
    """The same equations, with the factor partly on the disk: the finer mesh took nearly all the memory otherwise."""
    solve = m.solve

    def solved(*a, **k):
        m.run("BCSOPTION,,OPTIMAL")
        return solve(*a, **k)
    m.solve = solved


def plastic(m, work: Path, kinds=()) -> None:
    class Finer(Keeps):
        first_size, curvature, most = PartTemplate.first_size / 1.6, round(PartTemplate.curvature * 1.6), 10 ** 7

    on_disk(m)
    for kind in kinds or KINDS:
        t0 = time.time()
        step, part, s = opened(kind, 20, work)
        s = replace(s, material=STEEL)
        first = RAW / "yield" / f"{kind}_elastic.json"
        if not first.exists():
            keep(first, json.dumps(PartTemplate(step, part, s, work / f"el_{kind}").solve(m, {"E": STEEL.E, "nu": STEEL.nu}, 0)["s_watch"]).encode())
        top = json.loads(first.read_text())
        s = replace(s, loads=[replace(s.loads[0], value=s.loads[0].value * 2 * SY / top)])
        out = []
        for c, name in ((Keeps, "app"), (Finer, "finer")):
            beyond.MAX_NODES = 120_000 if c is Keeps else 250_000  # with 400,000 a reference had not finished after five hours
            (work / f"{kind}_{name}").mkdir(exist_ok=True)
            t = c(step, part, s, work / f"y_{kind}_{name}")
            deep = c is Finer and out[0]["first_size"] < PartTemplate.first_size  # a thin wall that yields
            if deep:  # the same first mesh as the app, to know where it yields; there the second gets elements of 0.21 of the wall, the app 0.35
                t.first_size, t.curvature = PartTemplate.first_size, PartTemplate.curvature
            beyond.DEEP = (0.21,) if deep else DEEP
            t.file, t.folder = RAW / "yield" / f"{kind}_{name}", work / f"{kind}_{name}"
            out.append(beyond.solve(t, m, work / f"{kind}_{name}", None) | {"first_size": t.start})
            keep(RAW / "yield" / f"{kind}_{name}.json", json.dumps(out[-1]).encode())
        a, b = out
        if b["nodes"] < 1.3 * a["nodes"]:
            raise SystemExit(f"{kind}: the reference is hardly finer than the app, {b['nodes']} and {a['nodes']} nodes: it proves nothing")
        off = lambda key: None if a[key] is None or b[key] is None else round(100 * (a[key] / b[key] - 1), 2)  # noqa: E731
        print(f"yield {kind}: {a['code']}/{b['code']} settled {a['settled']} u {a['u_max']:.4f} {off('u_max')} %, carries {a['limit']} ({a['limit_by']}) {off('limit')} %, stays {a['u_left']}/{b['u_left']} mm, yielded {a['yielded_pct']:.2f}/{b['yielded_pct']:.2f} %, nodes {a['nodes']}/{b['nodes']}, {time.time() - t0:.0f} s", flush=True)


def metals(m, work: Path) -> None:
    import gmsh
    for i in range(4):
        rng = np.random.default_rng([SEED, 50, i])
        b, h1, h2 = (round(float(rng.uniform(*r)), 2) for r in ((10, 25), (4, 14), (4, 14)))
        long, E = round(14 * (h1 + h2), 1), (float(round(rng.uniform(65e3, 215e3))), float(round(rng.uniform(65e3, 215e3))))
        step = work / f"two{i}.step"
        gmsh.initialize(interruptible=False)
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.occ.addBox(0, 0, 0, long, b, h1)
        gmsh.model.occ.addBox(0, 0, h1, long, b, h2)
        gmsh.model.occ.synchronize()
        gmsh.write(str(step))
        gmsh.finalize()
        part = read_part(step, work / f"two{i}")
        ends = lambda x: sorted((f for f in part.faces if f.normal and abs(f.normal[0]) > 0.99 and abs(f.center[0] - x) < 1e-3), key=lambda f: f.center[2])  # noqa: E731
        lower = min(part.bodies, key=lambda q: abs(q.volume - long * b * h1) + abs(q.size[2] - h1)).id
        F, mats = 100.0, [PartMaterial(E[0 if q.id == lower else 1], 0.3, 1e5) for q in part.bodies]
        load = [Load(f.id, F * h / (h1 + h2), "N", "Z", -1) for f, h in zip(ends(long), (h1, h2))]
        t = PartTemplate(step, part, Setup(mats[0], [f.id for f in ends(0)], load, materials=mats), work / f"m{i}")
        assert t.setup.problem(part) is None, t.setup.problem(part)
        mesh = t._mesh(1)
        force, _ = t.forces(mesh)
        vm, u, _ = t._ansys(m, mesh, force)
        x = mesh.xyz
        z0 = (E[0] * h1 * h1 / 2 + E[1] * h2 * (h1 + h2 / 2)) / (E[0] * h1 + E[1] * h2)
        EI = b * sum(e * ((hi - z0) ** 3 - (lo - z0) ** 3) / 3 for e, lo, hi in ((E[0], 0, h1), (E[1], h1, h1 + h2)))
        z = np.linspace(0, h1 + h2, 20001)
        e = np.where(z < h1, E[0], E[1])
        q = -np.cumsum(e * (z - z0)) * (z[1] - z[0]) * b / EI  # shear flow for a force of 1
        shear = np.trapezoid(q ** 2 / (b * e / 2.6), z)
        tip, want = -u[np.isclose(x[:, 0], long), 2].mean(), F * long ** 3 / 3 / EI + F * long * shear
        own, corner = mesh.own, np.isin(np.arange(len(mesh.own.of)), mesh.own.cells[:, :4])
        said = []
        for body, height, ei in ((lower, 0.0, E[0]), (3 - lower, h1 + h2, E[1])):
            p = x[own.node]
            look = corner & (own.of == body) & np.isclose(p[:, 2], height) & (abs(p[:, 0] - long / 2) < long / 12)
            said.append(100 * float(np.mean(vm[look] / (F * (long - p[look, 0]) * ei * abs(height - z0) / EI)) - 1))
        print(f"metals {i}: b {b} h {h1}+{h2} E {E[0]:.0f}/{E[1]:.0f} tip {tip:.5f} theory {want:.5f} ({100 * (tip / want - 1):+.2f} %), stress {said[0]:+.2f} % and {said[1]:+.2f} %", flush=True)


def free(port: int) -> bool:
    with socket.socket() as s:
        try:
            s.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


if __name__ == "__main__":
    what = sys.argv[1]
    port = PORTS[what] + (8 + 4 * KINDS.index(sys.argv[2]) if len(sys.argv) > 2 else 0)  # with kinds: beside the run of all
    port = next(p for p in range(port, port + 1000, 100) if free(p))  # any program may hold one of these for a while
    m = start_mapdl(launcher=lambda **k: launch_mapdl(port=port, nproc=3, **k))
    try:
        with work_dir() as d:
            {"loads": loads, "yield": plastic, "metals": metals}[what](m, Path(d), *([sys.argv[2:]] if what == "yield" else []))
    finally:
        m.exit()
