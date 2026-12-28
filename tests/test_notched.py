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
    assert TPL.main_output == "F_max" and TPL.reference_output == "F_max" and TPL.tolerance == 0.05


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


def test_reference_is_mean_test_peak():
    assert TPL.reference(BASE) is None  # no tests: no reference
    peaks = [max(f for _, f in x["points"]) for x in _tests()]
    assert NotchedTemplate(_mat(), _tests()).reference(BASE) == pytest.approx(np.mean(peaks))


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


def test_steps_elastic_then_past_pull():
    hc, ytop = 38.1, 38.1 + 6.35 + 25.4
    u1, u_knee, u2 = TPL._steps(BASE, hc, ytop)
    assert 0 < u1 < u_knee < u2
    assert u2 > BASE["pull"] / 2  # the grip moves at least the half-gauge target
    assert TPL._gauge_y(BASE) == BASE["Le"] / 2


def _ap50():
    from simlink.materials import material_from_csv
    return material_from_csv(AP50 / "AP50_malzeme.csv", E=200000, nu=0.3)


@pytest.mark.mapdl
def test_ap50_r318_matches_tests(tmp_path):
    from simlink.session import start_mapdl
    tests = _tests("r3.18")
    tpl = NotchedTemplate(_ap50(), tests)
    p = {**BASE, "pull": pull_from_tests(tests)}
    m = start_mapdl()
    try:
        out = tpl.solve(m, p, 0)
        pics = tpl.save_pictures(m, p, tmp_path, 1)
    finally:
        m.exit()
    print({k: v for k, v in out.items() if k != "curve"})
    assert out["curve"][-1][0] == pytest.approx(p["pull"])
    assert 0.95 * out["test_peak_min"] <= out["F_max"] <= 1.05 * out["test_peak_max"], out["F_max"]
    assert abs(out["peak_diff_pct"]) < 5
    assert out["n_elem"] > 100
    assert set(pics) == {"vonmises", "plastic", "deform"}
    assert 0 < out["epeq_max"] < 2 and out["seqv_max"] > 0  # the notch root, at the force peak


@pytest.mark.mapdl
def test_u_notch_builds():
    from simlink.session import start_mapdl
    p = {**BASE, "r": 1.52}
    m = start_mapdl()
    try:
        TPL._build(m, p, 0)
        n_el = int(m.get_value("ELEM", 0, "COUNT"))
        n_gauge = m.queries.node(0, p["Le"] / 2, 0)
        y = float(m.get_value("NODE", n_gauge, "LOC", "Y"))
    finally:
        m.exit()
    assert n_el > 100 and y == pytest.approx(p["Le"] / 2)


def test_converged_but_short_of_pull_is_not_silent():
    from simlink.templates.base import ConvergenceError, TargetNotReached
    out = {"F_max": 1.0, "curve": [(0, 0), (0.5, 1.0)]}
    with pytest.raises(TargetNotReached, match="Çekme miktarı"):
        TPL._finish(out, reached=False, failed=False)
    with pytest.raises(ConvergenceError):
        TPL._finish(out, reached=False, failed=True)
    assert TPL._finish(out, reached=True, failed=True) is out
    from simlink.templates.tensile import make_tensile
    out = {"F_max": 1.0, "curve": [(0, 0), (0.5, 1.0), (0.6, 0.995)]}
    assert make_tensile(_mat())._finish(out, reached=False, failed=False) is out  # tensile: past its peak, F_max is known


def test_the_minimum_in_the_message_is_accepted():
    p = {**BASE, "D": 12.7, "Le": 25.4, "Lc": 29.6}
    assert "en az 4.3 mm" in TPL.validate(p)
    assert TPL.validate({**p, "Lc": 25.4 + 4.3}) is None


def test_the_limit_is_read_where_the_tests_broke_even_if_pull_is_shorter():
    from simlink.fracture import Fracture
    t = NotchedTemplate(_mat())
    base = {p.name: p.default for p in t.params} | {"pull": 0.8}
    short = t._steps(base, 38.1, 80.0)[2]
    curve = [(0.0, 0.0), (0.5, 9e4), (1.0, 1e5), (1.5, 9.5e4)]
    t._strains, t._spots = [0.0, 0.1, 0.3, 0.6], [None] * 4
    t.fracture = Fracture(None, [(1.0, 9e4), (1.4, 9e4)])
    assert t._steps(base, 38.1, 80.0)[2] == pytest.approx(short + 0.55 * 0.6)
    out, reached = t._results(base, curve)
    assert reached and out["crack_dl"] == pytest.approx(1.2) and out["eps_f"] == pytest.approx(0.42)
    assert out["curve"][-1][0] == pytest.approx(1.4)
    t.fracture = None
    assert t._results(base, curve)[0]["curve"][-1][0] == pytest.approx(0.8)
