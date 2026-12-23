"""STEP files for the part tests, made with Gmsh in a process of their own (`python tests/parts.py NAME FILE`)."""
import subprocess
import sys
from pathlib import Path


def make(name: str, path: Path) -> Path:
    subprocess.run([sys.executable, __file__, name, str(path)], check=True, capture_output=True)
    return Path(path)


def _bracket(o, near, edges):
    a, b = o.addBox(0, 0, 0, 8, 50, 70), o.addBox(0, 0, 0, 70, 50, 8)
    o.fuse([(3, a)], [(3, b)])
    o.synchronize()
    v = o.getEntities(3)[0][1]
    o.fillet([v], edges(lambda c: near(c[[0, 3, 2, 5]], 8)), [6.0])
    o.synchronize()
    holes = [o.addCylinder(-1, y, 50, 10, 0, 0, 4.5) for y in (12, 38)] + [o.addCylinder(48, 25, -1, 0, 0, 10, 6)]
    o.cut([(3, v)], [(3, h) for h in holes])


def _corner(o, near, edges, radius):
    a, b = o.addBox(0, 0, 0, 10, 20, 60), o.addBox(0, 0, 0, 60, 20, 10)
    o.fuse([(3, a)], [(3, b)])
    o.synchronize()
    if radius:
        o.fillet([o.getEntities(3)[0][1]], edges(lambda c: near(c[[0, 3, 2, 5]], 10)), [radius])


def _split(o):
    """A block with a hole cut by two half cylinders, as many CAD programs save it."""
    from math import pi
    b = o.addBox(-20, -20, 0, 40, 40, 10)
    halves = [o.addCylinder(0, 0, -1, 0, 0, 12, 5, angle=pi) for _ in range(2)]
    o.rotate([(3, halves[1])], 0, 0, 0, 0, 0, 1, pi)
    o.cut([(3, b)], [(3, halves[0])])
    o.synchronize()
    o.cut([(3, o.getEntities(3)[0][1])] if len(o.getEntities(3)) == 2 else [(3, b)], [(3, halves[1])])


if __name__ == "__main__":
    import gmsh
    import numpy as np
    name, path = sys.argv[1:]
    gmsh.initialize()
    o = gmsh.model.occ
    near = lambda p, q: np.allclose(p, q, atol=1e-3)  # noqa: E731
    edges = lambda ok: [t for _, t in o.getEntities(1) if ok(np.array(o.getBoundingBox(1, t)))]  # noqa: E731
    if name == "bracket":
        _bracket(o, near, edges)
    elif name in ("sharp", "round"):
        _corner(o, near, edges, 3.0 if name == "round" else None)
    elif name == "plate":
        b, c = o.addBox(-100, -25, 0, 200, 50, 5), o.addCylinder(0, 0, -1, 0, 0, 7, 5)
        o.cut([(3, b)], [(3, c)])
    elif name in ("beam", "cm"):
        o.addBox(0, 0, 0, *((200, 10, 20) if name == "beam" else (2, 1, 1)))
    elif name == "split":
        _split(o)
    elif name == "egg":  # free-form after the stretch: 40 × 20 × 20
        o.dilate([(3, o.addSphere(0, 0, 0, 10))], 0, 0, 0, 2, 1, 1)
    elif name == "two":
        o.addBox(0, 0, 0, 10, 10, 10)
        o.addBox(30, 0, 0, 10, 10, 10)
    elif name == "surface":
        o.addRectangle(0, 0, 0, 10, 10)
    o.synchronize()
    gmsh.write(path)
    gmsh.finalize()
    if name == "cm":  # the same numbers, said to be centimetres
        text = Path(path).read_text()
        assert text.count("SI_UNIT(.MILLI.,.METRE.)") == 1
        Path(path).write_text(text.replace("SI_UNIT(.MILLI.,.METRE.)", "SI_UNIT(.CENTI.,.METRE.)"))
