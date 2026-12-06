import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from simlink.materials import COLS, Material
from simlink.templates.notched import NotchedTemplate, pull_from_tests

AP50 = Path(__file__).resolve().parents[1] / "docs" / "veri" / "AP50"


def _mat():
    table = pd.DataFrame([[0.0, 344.7], [0.02, 448.2], [0.1, 648.0], [0.8, 1061.8]], columns=COLS)
    return Material(200000.0, 0.3, table, None, None, "CSV: test")


def _tests(tag="r3.18"):
    out = []
    for k in ("test1", "test2"):
        df = pd.read_csv(AP50 / f"AP50_{tag}_{k}.csv")
        out.append({"name": f"AP50_{tag}_{k}.csv", "points": df.to_numpy(float).tolist()})
    return out


TPL = NotchedTemplate(_mat())
BASE = {p.name: p.default for p in TPL.params}


def test_params():
    assert BASE == {"D": 12.7, "d": 6.35, "r": 3.18, "Le": 25.4, "Lc": 76.2, "R": 6.35, "Dg": 25.4, "pull": 1.0}
    assert TPL.key == "notched" and TPL.title == "Çentikli çekme"
    assert TPL.main_output == "F_max" and TPL.reference_output == "F_elastic" and TPL.tolerance == 0.05


def test_validate():
    assert TPL.validate(BASE) is None
    assert TPL.validate({**BASE, "r": 1.52}) is None  # U notch
    assert TPL.validate({**BASE, "r": 6.35}) is None
    assert TPL.validate({**BASE, "d": 12.7}) is not None
    assert TPL.validate({**BASE, "r": 0}) is not None
    assert TPL.validate({**BASE, "r": 20, "Le": 10}) is not None  # gauge shorter than the notch
    assert TPL.validate({**BASE, "Lc": 26}) is not None
    assert TPL.validate({**BASE, "Dg": 12}) is not None
    assert TPL.validate({**BASE, "pull": 0}) is not None


def test_notch_profile():
    p = BASE  # r = 3.18 ≈ depth 3.175: half-width ≈ r
    assert TPL.radius_at(0, p) == pytest.approx(3.175)
    assert TPL.radius_at(10, p) == pytest.approx(6.35)
    u = {**BASE, "r": 1.52}  # U notch: flanks at z = r
    assert TPL.radius_at(1.6, u) == pytest.approx(6.35)
    assert TPL.radius_at(1.0, u) < 6.35 - 1.0


def test_compliance_of_plain_bar():
    p = {**BASE, "d": BASE["D"]}  # no notch: a plain bar
    assert TPL.gauge_compliance(p) == pytest.approx(BASE["Le"] / 2 / (math.pi * 12.7 ** 2 / 4), rel=1e-3)


def test_reference_is_elastic_force_at_dl_ref():
    c = TPL.gauge_compliance(BASE)
    assert TPL.reference(BASE) == pytest.approx(200000 * TPL._dl_ref(BASE) / (2 * c), rel=1e-9)
    assert TPL.reference(BASE) < 0.5 * 344.7 * math.pi * 6.35 ** 2 / 4  # well inside elastic range


def test_pull_from_tests():
    assert pull_from_tests([]) is None
    t = [{"name": "a", "points": [[0, 0], [1, 10], [2, 9.5], [3, 8.9], [4, 1]]},
         {"name": "b", "points": [[0, 0], [1, 10], [2.5, 9.2], [3, 2]]}]
    assert pull_from_tests(t) == 2.5
    assert pull_from_tests(_tests()) == pytest.approx(0.042 * 25.4)


def test_outputs_cut_at_pull_and_compare_peaks():
    t = NotchedTemplate(_mat(), _tests())
    p = {**BASE, "pull": 1.0}
    curve = [(0.0, 0.0), (0.02, 15000.0), (0.5, 24000.0), (0.9, 24200.0), (1.2, 23000.0)]
    out, reached = t._outputs(p, curve)
    assert reached
    assert out["curve"][-1][0] == pytest.approx(1.0)
    assert out["curve"][-1][1] == pytest.approx(24200 - 1200 / 3)
    assert out["F_max"] == 24200.0 and out["dl_at_Fmax"] == 0.9
    peaks = [max(f for _, f in x["points"]) for x in _tests()]
    assert out["test_peak_min"] == min(peaks) and out["test_peak_max"] == max(peaks)
    assert out["peak_diff_pct"] == pytest.approx((24200 - np.mean(peaks)) / np.mean(peaks) * 100)
    short, reached = t._outputs(p, curve[:4])
    assert not reached and short["curve"][-1][0] == 0.9


def test_outputs_without_tests_has_no_comparison():
    out, _ = TPL._outputs(BASE, [(0.0, 0.0), (0.5, 20000.0), (1.0, 21000.0)])
    assert "peak_diff_pct" not in out
