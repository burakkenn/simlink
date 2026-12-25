"""Does the page tell of the sharp step, and not of the rounded one? Two meshes, as the app makes them. python validation/random/corner_seen.py [0-5...]"""
from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

from run import REPO, launch_mapdl, opened, start_mapdl

from simlink.part.template import PartTemplate
from simlink.part.verdict import summary

if __name__ == "__main__":
    m = start_mapdl(launcher=lambda **k: launch_mapdl(port=50164, **k))
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            for i in map(int, sys.argv[1:] or range(6)):
                for kind in ("step", "soft"):
                    step, part, setup = opened(kind, i, Path(d), [-1, 0, 0], 40000.0)
                    t, t0 = PartTemplate(step, part, setup, Path(d) / f"{kind}{i}"), time.time()
                    t._mesh(0)
                    t1 = time.time()
                    o = t.solve(m, {}, 0)
                    print(kind, i, "corner", o["s_corner"] and round(o["s_corner"]), "highest", round(o["s_watch"]), "buckle", o["buckle"], "->",
                          summary(o, [o["s_watch"]], setup.material.sy, 2 * part.volume / part.area)["corner"], f"{o['nodes']} nodes, mesh {t1 - t0:.0f} s, solve {time.time() - t1:.0f} s", flush=True)
    finally:
        m.exit()
