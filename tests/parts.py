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


def _joint(o, gmsh):
    """An aluminium base, a steel bracket on it, two bolts and their nuts."""
    from math import cos, pi, sin

    def hexagon(x, y, z, flat, h):
        r = flat / 2 / cos(pi / 6)
        p = [o.addPoint(x + r * cos(k * pi / 3), y + r * sin(k * pi / 3), z) for k in range(6)]
        loop = o.addCurveLoop([o.addLine(p[k], p[(k + 1) % 6]) for k in range(6)])
        return o.extrude([(2, o.addPlaneSurface([loop]))], 0, 0, h)[1][1]

    at = [(42, -16), (42, 16)]
    base = o.addBox(-30, -40, -12, 120, 80, 12)
    o.cut([(3, base)], [(3, o.addCylinder(x, y, -13, 0, 0, 14, 4.5)) for x, y in at])
    leg = o.fuse([(3, o.addBox(0, -25, 0, 8, 50, 70))], [(3, o.addBox(0, -25, 0, 70, 50, 8))])[0][0][1]
    o.synchronize()
    inner = [t for _, t in o.getEntities(1) if all(abs(o.getBoundingBox(1, t)[k] - 8) < 1e-3 for k in (0, 3, 2, 5))]
    leg = o.fillet([leg], inner, [6.0])[0][1]
    o.cut([(3, leg)], [(3, o.addCylinder(x, y, -1, 0, 0, 10, 4.5)) for x, y in at] + [(3, o.addCylinder(-1, 0, 50, 10, 0, 0, 6))])
    for x, y in at:
        o.fuse([(3, o.addCylinder(x, y, -21, 0, 0, 29, 4))], [(3, hexagon(x, y, 8, 13, 5.3))])
        o.cut([(3, hexagon(x, y, -18.5, 13, 6.5))], [(3, o.addCylinder(x, y, -19, 0, 0, 8, 4))])


NAMED = {"joint": ["Taban", "Braket", "C\\X2\\0131\\X0\\vata 1", "Somun", "C\\X2\\0131\\X0\\vata 2", "Somun"]}


if __name__ == "__main__":
    import gmsh
    import numpy as np
    (name, _, how), path = sys.argv[1].partition("@"), sys.argv[2]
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
    elif name == "joint":
        _joint(o, gmsh)
    elif name == "halves":  # the beam in two pieces
        o.addBox(0, 0, 0, 100, 10, 20)
        o.addBox(100, 0, 0, 100, 10, 20)
    elif name == "stack":  # a small block on a larger one
        o.addBox(0, 0, 0, 40, 40, 10)
        o.addBox(5, 5, 10, 30, 30, 10)
    elif name == "crowd":
        for i in range(31):
            o.addBox(3 * i, 0, 0, 2, 2, 2)
    elif name == "alike":  # each like the one before, the last not like the first
        for i, a in enumerate((100, 100.0015, 100.003)):
            o.addBox(200 * i, 0, 0, a, a, a)
    elif name == "near":  # two plates 0.5 mm apart
        o.addBox(0, 0, 0, 80, 60, 5)
        o.addBox(0, 0, 5.5, 80, 60, 5)
    elif name == "lap":  # a pin 2 mm inside a block
        o.addBox(0, 0, 0, 20, 20, 10)
        o.addCylinder(10, 10, 8, 0, 0, 20, 3)
    elif name == "line":  # a roller that meets the block along a line only
        o.addBox(0, 0, 0, 20, 20, 10)
        o.addCylinder(0, 10, 15, 20, 0, 0, 5)
    elif name == "tube":  # thick-walled, 20 inside and 40 outside
        o.cut([(3, o.addCylinder(0, 0, 0, 0, 0, 120, 20))], [(3, o.addCylinder(0, 0, -1, 0, 0, 122, 10))])
    elif name == "clamp":  # a C with rounded inner corners
        o.cut([(3, o.addBox(0, 0, 0, 60, 20, 80))], [(3, o.addBox(12, -1, 14, 60, 22, 52))])
        o.synchronize()
        o.fillet([o.getEntities(3)[0][1]], edges(lambda c: near(c[[0, 3]], 12) and near(c[2], c[5]) and 1 < c[2] < 79), [5.0])
    elif name == "cavity":  # a ball of air inside a block
        o.cut([(3, o.addBox(0, 0, 0, 100, 100, 100))], [(3, o.addSphere(50, 50, 50, 5))])
    elif name == "twist":  # a round bar with a cross arm at its end
        o.fuse([(3, o.addCylinder(0, 0, 0, 0, 0, 120, 10))], [(3, o.addBox(-50, -10, 110, 100, 20, 20))])
    elif name == "disc":
        o.addCylinder(0, 0, 0, 0, 0, 4, 50)
    elif name == "arch":  # a quarter of a ring, 30 inside and 50 outside
        ring = o.cut([(3, o.addCylinder(0, 0, 0, 0, 0, 10, 50))], [(3, o.addCylinder(0, 0, -1, 0, 0, 12, 30))])[0]
        o.intersect(ring, [(3, o.addBox(0, 0, 0, 60, 60, 10))])
    elif name == "cut":  # "round" in two pieces
        _corner(o, near, edges, 3.0)
        o.synchronize()
        whole = o.getEntities(3)
        twin = o.copy(whole)
        o.intersect(whole, [(3, o.addBox(-1, -1, -1, 80, 40, 36))])
        o.intersect(twin, [(3, o.addBox(-1, -1, 35, 80, 40, 40))])
    elif name == "leaves":
        o.addBox(0, 0, 0, 200, 10, 10)
        o.addBox(0, 0, 10, 200, 10, 10)
    elif name == "strut":
        o.addBox(0, 0, 0, 200, 10, 10)
    elif name == "strut2":  # the same in two pieces
        o.addBox(0, 0, 0, 90, 10, 10)
        o.addBox(90, 0, 0, 110, 10, 10)
    elif name == "strip":
        o.addBox(0, 0, 0, 200, 20, 4)
    elif name == "blade":  # high and thin: under a load at its end it turns over sideways
        o.addBox(0, 0, 0, 300, 3, 30)
    elif name == "slanted":  # a plate with a hole drilled at 45°
        o.cut([(3, o.addBox(0, 0, 0, 80, 40, 12))], [(3, o.addCylinder(0, 20, -34, 80, 0, 80, 5))])
    elif name == "crossed":  # a shaft with a narrow hole into its bore
        o.cut([(3, o.addCylinder(0, 0, 0, 60, 0, 0, 15))], [(3, o.addCylinder(-1, 0, 0, 62, 0, 0, 10)), (3, o.addCylinder(30, 0, 0, 0, 0, 20, 7))])
    elif name == "pieces":  # a plate whose flat sides each are two faces, side by side
        gmsh.option.setNumber("Geometry.OCCUnionUnify", 0)
        o.cut(o.fuse([(3, o.addBox(0, 0, 0, 40, 20, 10))], [(3, o.addBox(40, 0, 0, 30, 20, 10))])[0], [(3, o.addCylinder(20, 10, -1, 0, 0, 12, 4))])
    elif name == "pocket":  # 5 deep in a plate of 10, beside it a loose surface that belongs to nothing
        o.cut([(3, o.addBox(0, 0, 0, 50, 50, 10))], [(3, o.addBox(15, 15, 5, 20, 20, 6)), (3, o.addCylinder(8, 8, 5, 0, 0, 6, 3))])
        o.addRectangle(80, 0, 0, 10, 10)
    elif name == "foot":  # an arm out of a round post, rounded along its upper edges and around the post in one go
        o.fuse([(3, o.addCylinder(0, 0, 0, 0, 0, 20, 15))], [(3, o.addBox(0, -3, 0, 40, 6, 20))])
        o.synchronize()
        o.fillet([o.getEntities(3)[0][1]], edges(lambda c: near(c[[2, 5]], 20) and c[0] < 14.8 and c[3] < 40.1), [1.5])
    elif name == "surface":
        o.addRectangle(0, 0, 0, 10, 10)
    o.synchronize()
    if how == "turned":
        o.rotate(o.getEntities(3), 0, 0, 0, 1, 2, 3, 0.9)
        o.translate(o.getEntities(3), 37, -21, 55)
    elif how in ("big", "inch"):
        k = 10 if how == "big" else 1 / 25.4
        o.dilate(o.getEntities(3), 0, 0, 0, k, k, k)
    o.synchronize()
    gmsh.write(path)
    gmsh.finalize()
    if name in NAMED:  # Gmsh gives the parts no names of their own
        import re
        names = iter(NAMED[name])
        Path(path).write_text(re.sub(r"PRODUCT\('Open CASCADE STEP translator [\d.]+ 1\.\d',\s*'[^']*'", lambda m: "PRODUCT('{0}','{0}'".format(next(names)), Path(path).read_text()))
    if how == "inch":
        import re
        text = Path(path).read_text()
        text, n = re.subn(r"\( LENGTH_UNIT\(\) NAMED_UNIT\(\*\) SI_UNIT\(\.MILLI\.,\.METRE\.\) \);", "( CONVERSION_BASED_UNIT('INCH',#900001) LENGTH_UNIT() NAMED_UNIT(#900003) );\n"
                          "#900001 = LENGTH_MEASURE_WITH_UNIT(LENGTH_MEASURE(25.4),#900002);\n#900002 = ( LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT(.MILLI.,.METRE.) );\n"
                          "#900003 = DIMENSIONAL_EXPONENTS(1.,0.,0.,0.,0.,0.,0.);", text)
        assert n == 1
        Path(path).write_text(text)
    if name == "cm":  # the same numbers, said to be centimetres
        text = Path(path).read_text()
        assert text.count("SI_UNIT(.MILLI.,.METRE.)") == 1
        Path(path).write_text(text.replace("SI_UNIT(.MILLI.,.METRE.)", "SI_UNIT(.CENTI.,.METRE.)"))
