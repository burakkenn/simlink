"""How high the stress at the root of a step really gets for a small rounding, against the hole beside it: the plate of `step` (shapes.py),
cut along its middle, plane strain, 100 MPa in the thin part. python validation/random/corner2d.py"""
from __future__ import annotations

import sys
from pathlib import Path

from ansys.mapdl.core import launch_mapdl

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from simlink.session import start_mapdl  # noqa: E402


def top(m, high: float, r: float, fine: int) -> float:
    m.clear()
    m.prep7()
    m.et(1, "PLANE183")
    m.keyopt(1, 3, 2)
    m.mp("EX", 1, 210000)
    m.mp("PRXY", 1, 0.3)
    m.rectng(-60, 0, 0, 4)  # the upper half: 8 mm thick, then 8 + 2 high
    m.rectng(0, 60, 0, 4 + high)
    m.aglue("ALL")
    m.numcmp("ALL")
    k = [m.k("", *p) for p in ((-r, 4), (0, 4), (0, 4 + r))]
    m.k(900, -r, 4 + r)
    lines = m.l(k[0], k[1]), m.l(k[1], k[2]), m.larc(k[2], k[0], 900, r)
    m.al(*lines)
    m.aadd("ALL")
    m.lsel("S", "RADIUS", "", r)
    m.lesize("ALL", r / fine)
    m.allsel()
    m.esize(1)
    m.mshape(1, "2D")
    m.amesh("ALL")
    m.nsel("S", "LOC", "Y", 0)
    m.d("ALL", "UY", 0)
    m.nsel("S", "LOC", "X", 60)
    m.d("ALL", "UX", 0)
    m.lsel("S", "LOC", "X", -60)
    m.sfl("ALL", "PRES", -100)
    m.allsel()
    m.slashsolu()
    m.solve()
    m.finish()
    m.post1()
    m.set("LAST")
    out = float(m.post_processing.nodal_eqv_stress().max())
    m.finish()
    return out


if __name__ == "__main__":
    m = start_mapdl(launcher=lambda **k: launch_mapdl(port=50152, **k))
    try:
        for high in (1.0, 2.0, 4.0, 8.0):
            for r in (0.5, 0.2, 0.05):
                print(f"step {high:g} mm, rounding {r:g} mm: {top(m, high, r, 12):.0f} MPa, mesh twice as fine {top(m, high, r, 24):.0f} MPa", flush=True)
    finally:
        m.exit()
