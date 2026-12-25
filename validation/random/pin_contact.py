"""Which way of loading a hole is nearer to a real pin? python validation/random/pin_contact.py
A flat lug (plane stress, steel) held at its far end and loaded sideways by (1) a steel pin in contact, without friction,
(2) p = p0 cos over the half the pin leans on, (3) the force spread evenly round the hole. Highest von Mises of the lug."""
from __future__ import annotations

import csv
import math
from pathlib import Path

from ansys.mapdl.core import launch_mapdl

E, NU, F, T = 210000, 0.3, 1000.0, 1.0
#        width, hole, hole to end, gap of the pin (radius), way of the force in degrees (0: away from the held end)
CASES = [(40, 20, 20, 0.005, 0), (60, 20, 30, 0.005, 0), (40, 12, 30, 0.005, 0), (40, 20, 20, 0.005, 180), (60, 20, 30, 0.005, 90), (40, 20, 20, 0.05, 0)]


def lug(m, w, d, e, rigid_pin_gap=None):
    m.clear()
    m.prep7()
    m.et(1, "PLANE183", kop3=0)
    m.mp("EX", 1, E)
    m.mp("PRXY", 1, NU)
    m.blc4(-80, -w / 2, 80 + e, w)
    m.cyl4(0, 0, d / 2)
    m.asba(1, 2)
    m.cm("LUG", "AREA")
    m.esize(d / 12)
    m.lsel("S", "RADIUS", "", d / 2)
    m.cm("HOLE", "LINE")
    m.lesize("ALL", d * math.pi / 160)
    m.allsel()
    m.mshkey(0)
    m.amesh("LUG")
    m.cmsel("S", "LUG")
    m.esla("S")
    m.cm("LUGE", "ELEM")
    m.allsel()
    m.nsel("S", "LOC", "X", -80)
    m.d("ALL", "ALL", 0)
    m.allsel()


def top(m) -> float:
    m.post1()
    m.set("LAST")
    m.cmsel("S", "LUGE")
    m.nsle("S")
    m.nsel("R", "LOC", "X", -70, 1000)
    m.nsort("S", "EQV")
    v = float(m.get_value("SORT", 0, "MAX"))
    m.allsel()
    m.finish()
    return v


def spread(m, d, way, pin: bool, pressure=None) -> float:
    m.cmsel("S", "HOLE")
    m.nsll("S", 1)
    at = m.mesh.nodes[:, :2]
    ids = m.mesh.nnum
    a = [math.atan2(y, x) for x, y in at]
    order = sorted(range(len(ids)), key=a.__getitem__)  # corner and midside nodes in turn: Simpson's rule gives their shares
    m.allsel()
    share = {}
    m.cmsel("S", "HOLE")
    m.nsll("S", 1)
    m.allsel()
    mids = midsides(m)
    for k in order:
        share[k] = 4 / 6 if int(ids[k]) in mids else 2 / 6
    c = [float(pressure(a[k] - way)) if pressure else max(0.0, math.cos(a[k] - way)) if pin else 1.0 for k in range(len(ids))]
    fx = [(share[k] * c[k] * (math.cos(a[k]) if pin else math.cos(way)), share[k] * c[k] * (math.sin(a[k]) if pin else math.sin(way))) for k in range(len(ids))]
    total = sum(x * math.cos(way) + y * math.sin(way) for x, y in fx)
    m.slashsolu()
    with m.non_interactive:
        for k, n in enumerate(ids):
            m.f(int(n), "FX", F * fx[k][0] / total)
            m.f(int(n), "FY", F * fx[k][1] / total)
    m.solve()
    m.finish()
    return top(m)


def midsides(m) -> set[int]:
    return {int(n) for e in m.mesh.elem for n in e[-4:]}


def contact(m, w, d, e, gap, way, e_pin=None, free=False) -> float:
    lug(m, w, d, e)
    m.mp("EX", 2, e_pin or E)
    m.mp("PRXY", 2, NU)
    r = d / 2 - gap
    m.wpcsys(-1, 0)
    m.cyl4(-0 + 0, 0, r)
    m.asel("U", "AREA", "", "LUG")
    m.cm("PIN", "AREA")
    m.lsla("S")
    m.lesize("ALL", d * math.pi / 160)
    m.allsel()
    m.mat(2)
    m.amesh("PIN")
    m.mat(1)
    m.et(2, "TARGE169")
    m.et(3, "CONTA172")
    m.keyopt(3, 5, 0)
    m.keyopt(3, 10, 2)
    m.r(5, "", "", "", "", "", -(2 * gap + d / 40))  # how far off the two are still looked at
    m.mp("MU", 1, 0)
    m.real(5)
    m.cmsel("S", "HOLE")
    m.nsll("S", 1)
    m.type(3)
    m.esln("S", 0)
    m.esurf()
    m.allsel()
    m.cmsel("S", "PIN")
    m.lsla("S")
    m.nsll("S", 1)
    m.type(2)
    m.esln("S", 0)
    m.esurf()
    m.allsel()
    # the pin is pushed at its middle by a stiff patch; it cannot move across the force
    m.cmsel("S", "PIN")
    m.nsla("S", 1)
    m.nsel("R", "LOC", "X", -d / 8, d / 8)
    m.nsel("R", "LOC", "Y", -d / 8, d / 8)
    n = int(m.mesh.n_node)
    ids = m.mesh.nnum.copy()
    m.allsel()
    ground = int(m.get_value("NODE", 0, "NUM", "MAX")) + 1  # of all nodes: with some selected it would be one that exists
    m.local(11, 0, 0, 0, 0, math.degrees(way))
    m.nsel("S", "NODE", "", int(ids[0]))
    for i in ids[1:]:
        m.nsel("A", "NODE", "", int(i))
    m.nrotat("ALL")
    m.d("ALL", "UY", 0)
    m.cp(1, "UX", "ALL")
    if free:
        m.cp(2, "UY", "ALL")
        m.et(4, "COMBIN14")  # hardly there: they only keep the pin from flying off before it touches
        m.et(5, "COMBIN14")
        m.keyopt(4, 2, 1)
        m.keyopt(5, 2, 2)
        m.r(6, 1e-4 * F / gap)
        m.real(6)
        m.n(ground, 0, 0)
        m.nrotat(ground)
        m.d(ground, "ALL", 0)
        for kind in (4, 5):
            m.type(kind)
            m.e(int(ids[0]), ground)
    m.csys(0)
    m.allsel()
    m.slashsolu()
    m.nlgeom("OFF")
    m.nsubst(10, 100, 5)
    m.d(int(ids[0]), "UX", 1.05 * gap)  # first it is brought into touch
    m.solve()
    m.ddele(int(ids[0]), "UX", rkey="FORCE")  # from the force that took on to the one asked for
    m.f(int(ids[0]), "FX", F)
    m.nsubst(10, 100, 2)
    m.solve()
    if free:  # the pin finds its place: held across, it would push with more than the force asked for
        for i in ids:
            m.ddele(int(i), "UY", rkey="FORCE")
        m.solve()
    m.finish()
    return top(m)


def main() -> None:
    m = launch_mapdl(port=50168, nproc=2, override=True, loglevel="ERROR")
    rows = []
    try:
        for w, d, e, gap, deg in CASES:
            way = math.radians(deg)
            real = contact(m, w, d, e, gap, way, free=True)
            lug(m, w, d, e)
            pin = spread(m, d, way, True)
            lug(m, w, d, e)
            even = spread(m, d, way, False)
            rows.append((w, d, e, gap, deg, round(real, 2), round(pin, 2), round(even, 2), round(100 * (pin / real - 1), 1), round(100 * (even / real - 1), 1)))
            print(rows[-1], flush=True)
    finally:
        m.exit()
    with open(Path(__file__).with_name("pin_contact.csv"), "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([("width", "hole", "to_end", "gap", "way_deg", "contact_MPa", "pin_MPa", "even_MPa", "pin_off_pct", "even_off_pct"), *rows])


if __name__ == "__main__":
    main()
