import time
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from simlink.materials import COLS, Material, material_from_test
from simlink.references import elastic_force
from simlink.templates.flat import make_flat

SAMPLE = Path(__file__).resolve().parents[2] / "materialfit" / "samples" / "ornek_celik.csv"
AL6061 = (Path(__file__).resolve().parents[2] / "materialfit" / "validation" / "raw" / "al6061"
          / "T_020_A_1_001_022_03.csv")


def _mat(eng=True):
    e = np.linspace(0, 0.2, 201)
    s = np.minimum(200000 * e, 300 + 1000 * e)
    s = np.where(e > 0.15, s - 4000 * (e - 0.15) ** 2, s)
    table = pd.DataFrame([[0.0, 300.0], [0.05, 360.0], [0.2, 450.0]], columns=COLS)
    return Material(200000.0, 0.3, table, e if eng else None, s if eng else None, "test")


TPL = make_flat(_mat())
BASE = {p.name: p.default for p in TPL.params}


def test_params():
    assert BASE == {"W": 12.5, "t": 3, "L0": 50, "Lc": 57, "R": 12.5, "Wg": 20, "defect": 0.001}
    assert TPL.key == "flat" and TPL.main_output == "F_max" and TPL.title == "Yassı çekme numunesi"
    assert TPL.reference_output == "F_elastic" and TPL.tolerance == 0.02


def test_area_and_reference():
    assert TPL._a0(BASE) == 37.5
    assert TPL.reference(BASE) == pytest.approx(elastic_force(200000.0, 37.5, TPL._dl_ref(BASE), 50))


def test_validate():
    assert TPL.validate(BASE) is None
    assert "Wg" in TPL.validate({**BASE, "Wg": 12})
    assert "Lc" in TPL.validate({**BASE, "Lc": 40})
    assert "Lc" in TPL.validate({**BASE, "Lc": 51})  # Lc − L0 < W/6
    assert TPL.validate({**BASE, "t": 0})
    assert TPL.validate({**BASE, "defect": 0.02})


def test_explanation_says_3d():
    assert "sekizde" in TPL.explanation_md and "SOLID" in TPL.explanation_md


def test_fake_solve_uses_flat_area():
    from webapi.fake import FakeSolve
    out = FakeSolve(TPL).solve(None, BASE, 3)
    assert out["F_max"] == pytest.approx(out["uts_sim"] * 37.5, rel=0.01)
    assert "max_diff_pct" in out


def test_fake_run_to_reaches_target():
    from simlink import calibrate as cal
    from webapi.fake import FakeSolve
    m = material_from_test(SAMPLE, "force_extension", "Uzama (mm)", "Kuvvet (N)", nu=0.3, A0=78.5, L0=50)
    te, _ = cal.target_range(m)
    out = FakeSolve(make_flat(m, run_to=float(te[-1]))).solve(None, BASE, 2)
    assert out["eng_curve"][-1][0] >= te[-1]


@pytest.mark.mapdl
def test_flat_real_elastic_peak_and_pictures(tmp_path):
    from simlink.session import start_mapdl
    tpl = make_flat(_mat())
    m = start_mapdl()
    try:
        t0 = time.monotonic()
        out = tpl.solve(m, dict(BASE), 0)
        print(f"\nflat level 0: {time.monotonic() - t0:.0f} s, {out['n_elem']} elements")
        pics = tpl.save_pictures(m, dict(BASE), tmp_path, 1)
    finally:
        m.exit()
    ref = tpl.reference(BASE)
    assert abs(out["F_elastic"] - ref) / ref < 0.02, (out["F_elastic"], ref)
    F = np.array(out["curve"])[:, 1]
    assert F[-1] < 0.99 * F.max()  # ran past the force peak
    assert set(pics) == {"vonmises", "plastic", "deform"}
