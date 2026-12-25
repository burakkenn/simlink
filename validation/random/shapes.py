"""Parts of random size for run.py: python shapes.py KIND SEED FILE writes the STEP file and FILE.json, which says what to hold and to load."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

KINDS = ("holes", "bracket", "shaft", "clamp", "lug", "tee")
STEPS = (1.0, 2.0, 3.0, 4.0, 6.0, 8.0)  # heights of the sharp step


def make(kind: str, seed: int, path: Path) -> dict:
    subprocess.run([sys.executable, __file__, kind, str(seed), str(path)], check=True, capture_output=True)
    return json.loads(Path(f"{path}.json").read_text())


def _build(o, kind: str, rng, edges) -> dict:
    """Held and loaded: ("flat", axis, place) or ("hole", diameter)."""
    u = lambda a, b: round(float(rng.uniform(a, b)), 2)  # noqa: E731
    if kind == "holes":
        w, t = u(40, 80), u(4, 12)
        long, d, e = 2.6 * w, round(u(0.15, 0.45) * w, 2), round(u(0.08, 0.14) * w, 2)
        o.cut([(3, o.addBox(0, 0, 0, long, w, t))], [(3, o.addCylinder(0.55 * long, w * u(0.42, 0.58), -1, 0, 0, t + 2, d / 2)), (3, o.addCylinder(0.25 * long, w * u(0.25, 0.75), -1, 0, 0, t + 2, e / 2))])
        return {"held": ["flat", 0, 0], "loaded": ["flat", 0, long]}
    if kind == "bracket":
        a, h, w, t, r, d = u(60, 90), u(50, 90), u(30, 60), u(6, 12), u(3, 10), u(8, 14)
        o.fuse([(3, o.addBox(0, 0, 0, t, w, h))], [(3, o.addBox(0, 0, 0, a, w, t))])
        o.synchronize()
        o.fillet([o.getEntities(3)[0][1]], edges(lambda c: np.allclose(c[[0, 3, 2, 5]], t, atol=1e-3)), [r])
        o.synchronize()
        o.cut(o.getEntities(3), [(3, o.addCylinder(a - 14, w / 2, -1, 0, 0, t + 2, d / 2))])
        return {"held": ["flat", 0, 0], "loaded": ["hole", d]}
    if kind == "shaft":
        big, l1, l2 = u(30, 50), u(30, 60), u(40, 90)
        small = round(big * u(0.5, 0.85), 2)
        r = round((big - small) / 2 * u(0.3, 0.9), 2)
        o.fuse([(3, o.addCylinder(0, 0, 0, 0, 0, l1, big / 2))], [(3, o.addCylinder(0, 0, l1 - 1, 0, 0, l2 + 1, small / 2))])
        o.synchronize()
        o.fillet([o.getEntities(3)[0][1]], edges(lambda c: np.allclose(c[[2, 5]], l1, atol=1e-3) and abs(c[3] - small / 2) < 1e-2), [r])
        return {"held": ["flat", 2, 0], "loaded": ["flat", 2, l1 + l2]}
    if kind == "clamp":
        a, h, w, t, r = u(45, 80), u(60, 100), u(12, 30), u(9, 16), u(3, 8)
        o.cut([(3, o.addBox(0, 0, 0, a, w, h))], [(3, o.addBox(t, -1, t, a, w + 2, h - 2 * t))])
        o.synchronize()
        o.fillet([o.getEntities(3)[0][1]], edges(lambda c: np.allclose(c[[0, 3]], t, atol=1e-3) and abs(c[2] - c[5]) < 1e-3 and 1 < c[2] < h - 1), [r])
        return {"held": ["flat", 0, a, 0], "loaded": ["flat", 0, a, 1]}  # the lower and the upper of the two
    if kind == "lug":
        w, t, h, b, r = u(30, 50), u(8, 16), u(30, 55), u(10, 16), u(3, 7)
        d = round(w * u(0.3, 0.55), 2)
        o.fuse([(3, o.addBox(-t / 2, -w / 2, -1, t, w, h + 1))], [(3, o.addCylinder(-t / 2, 0, h, t, 0, 0, w / 2)), (3, o.addBox(-t / 2 - 15, -w / 2, -b, t + 30, w, b))])
        o.synchronize()
        o.fillet([o.getEntities(3)[0][1]], edges(lambda c: np.allclose(c[[2, 5]], 0, atol=1e-3) and abs(abs(c[0]) - t / 2) < 1e-3 and abs(c[0] - c[3]) < 1e-3), [r])
        o.synchronize()
        o.cut(o.getEntities(3), [(3, o.addCylinder(-t, 0, h, 2 * t, 0, 0, d / 2))])
        return {"held": ["flat", 2, -b], "loaded": ["hole", d]}
    if kind == "tee":
        a, w, h, t1, t2, r = u(70, 110), u(20, 45), u(35, 60), u(8, 14), u(6, 12), u(3, 8)
        x = round(a * u(0.45, 0.65), 2)
        o.fuse([(3, o.addBox(0, 0, 0, a, w, t1))], [(3, o.addBox(x - t2 / 2, 0, t1 - 1, t2, w, h + 1))])
        o.synchronize()
        o.fillet([o.getEntities(3)[0][1]], edges(lambda c: np.allclose(c[[2, 5]], t1, atol=1e-3) and abs(abs(c[0] - x) - t2 / 2) < 1e-3 and abs(c[0] - c[3]) < 1e-3), [r])
        return {"held": ["flat", 0, 0], "loaded": ["flat", 2, t1 + h]}
    raise ValueError(kind)


def _step(o, high: float, edges, soft: bool) -> dict:
    """A plate with a hole that gets thicker at a sharp step; `soft`: with a rounding of 1 mm there (0.5 mm is refused: more than 300 000 nodes)."""
    o.fuse([(3, o.addBox(0, 0, 0, 200, 50, 8))], [(3, o.addBox(120, 0, -high, 80, 50, 8 + 2 * high))])
    o.synchronize()
    if soft:
        inner = edges(lambda c: np.allclose(c[[0, 3]], 120, atol=1e-3) and abs(c[2] - c[5]) < 1e-3 and (abs(c[2]) < 1e-3 or abs(c[2] - 8) < 1e-3))
        o.fillet([o.getEntities(3)[0][1]], inner, [min(1.0, 0.8 * high)])
        o.synchronize()
    o.cut(o.getEntities(3), [(3, o.addCylinder(60, 25, -1, 0, 0, 10, 6))])
    return {"held": ["flat", 0, 200], "loaded": ["flat", 0, 0]}


if __name__ == "__main__":
    import gmsh
    what, seed, path = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    gmsh.initialize()
    occ = gmsh.model.occ
    find = lambda ok: [t for _, t in occ.getEntities(1) if ok(np.array(occ.getBoundingBox(1, t)))]  # noqa: E731
    say = _step(occ, STEPS[seed], find, what == "soft") if what in ("step", "soft") else _build(occ, what, np.random.default_rng([20261227, KINDS.index(what), seed]), find)
    occ.synchronize()
    assert len(occ.getEntities(3)) == 1
    gmsh.write(path)
    gmsh.finalize()
    Path(f"{path}.json").write_text(json.dumps(say))
