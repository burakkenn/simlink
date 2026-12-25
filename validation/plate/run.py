"""The plate template for five hole sizes against the exact series solution (howland.py) and Heywood's formula: python validation/plate/run.py
Writes plate_kt.csv. Needs a licence (İTÜ VPN)."""
from __future__ import annotations

import csv
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parent / "random")]

from ansys.mapdl.core import launch_mapdl  # noqa: E402
from howland import kt_net  # noqa: E402

from simlink import runner  # noqa: E402
from simlink.meshstats import change_pct  # noqa: E402
from simlink.session import start_mapdl  # noqa: E402
from simlink.templates.plate import PlateTemplate  # noqa: E402

if __name__ == "__main__":
    cases = [{"W": 50.0, "L": 200.0, "t": 5.0, "d": d, "F": 10000.0, "E": 210000.0, "nu": 0.3} for d in (5.0, 10.0, 15.0, 20.0, 25.0)]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as work:
        rows, _ = runner.run_study(PlateTemplate(), cases, mapdl_factory=lambda: start_mapdl(launcher=lambda **k: launch_mapdl(port=50144, **k)), out_root=Path(work))
    with (HERE / "plate_kt.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["W_mm", "d_mm", "d_over_W", "kt_net_ansys", "kt_net_exact", "diff_pct", "kt_net_heywood", "heywood_diff_pct", "mesh_change_pct"])
        for p, r in zip(cases, rows):
            k, exact = r.outputs["kt_net"], kt_net(p["d"], p["W"], p["L"])[0]
            line = [p["W"], p["d"], p["d"] / p["W"], round(k, 5), round(exact, 5), round(100 * (k / exact - 1), 3), round(r.reference, 4), round(100 * (k / r.reference - 1), 3), round(change_pct(r.mesh[-2]["value"], r.mesh[-1]["value"]), 3)]
            w.writerow(line)
            print(line, flush=True)
