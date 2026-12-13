"""Re-solve the Al 6061-T651 specimens on ANSYS with the tail before and after the inverse calibration.

Writes the test curve and both simulated curves to validation/al6061/. It does not repeat the search: the tail
knob found by the search is read from *_trials.csv (the trial with the smallest difference). Needs an ANSYS
license and the raw files listed in MaterialFit's validation/README.md. About 30-40 minutes.
"""
from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from simlink import calibrate as cal  # noqa: E402
from simlink.materials import material_from_test  # noqa: E402
from simlink.session import start_mapdl  # noqa: E402
from simlink.templates.flat import make_flat  # noqa: E402

RAW = ROOT.parent / "materialfit" / "validation" / "raw" / "al6061"
OUT = ROOT / "validation" / "al6061"
# ASTM E8 sheet specimen (mm). The grip width Wg is not given with the data: 20 mm is assumed.
SPECIMEN = {"W": 12.7, "t": 3.175, "L0": 50.8, "Lc": 63.5, "R": 19.05, "Wg": 20.0, "defect": 0.001}
MESH_LEVEL = 1  # the mesh at which the peak force had settled

for name in ("T_020_E_2", "T_020_A_1"):
    m = material_from_test(next(RAW.glob(f"{name}_*.csv")), "stress_strain", "Strain", "Stress_MPa", nu=0.33)
    target = cal.target_range(m)
    test = pd.DataFrame({"eng_strain": m.eng_strain, "eng_stress_MPa": m.eng_stress})
    test.round(7).to_csv(OUT / f"{name}_test.csv", index=False)
    trials = pd.read_csv(OUT / f"{name}_trials.csv").query("trial > 0")
    w = float(trials.loc[trials["mean_abs_diff_pct"].idxmin(), "tail_knob_w"])
    for tag, mat in (("before", m), ("after", cal.with_table(m, cal.tail_table(m, w), ""))):
        mapdl = start_mapdl()
        try:
            curve, pct = cal.solve_and_score(
                lambda x: make_flat(x, run_to=float(target[0][-1])).solve(mapdl, SPECIMEN, MESH_LEVEL)["eng_curve"],
                mat, target)
        finally:
            mapdl.exit()
        pd.DataFrame(curve, columns=["eng_strain", "eng_stress_MPa"]).round(7).to_csv(
            OUT / f"{name}_{tag}.csv", index=False)
        print(f"{name} {tag}: mean difference after the peak {pct:.2f} %", flush=True)
