import numpy as np
import pytest

from materialfit.average import average
from materialfit.io import CurveData
from materialfit.pipeline import analyze
from material.synthetic import make_curve
from material.test_pipeline import _luders_curve


def one(**kw):
    s, t = make_curve(**kw)
    return analyze(CurveData(strain=s, stress=t))


def brittle():
    e = np.linspace(0, 0.0015, 200)
    return analyze(CurveData(strain=e, stress=200000 * e - 3e6 * e**2))


def test_identical_specimens_give_the_single_result():
    a = one()
    r = average([a, a, a], ["a", "b", "c"])
    m = r.analysis
    assert r.stats["E"] == (pytest.approx(a.elastic.E), pytest.approx(0, abs=1e-6), 3)
    assert m.yld.rp02 == pytest.approx(a.yld.rp02)
    assert m.eps_p[-1] == pytest.approx(a.eps_p[-1])
    # measured part and extension alike
    assert m.table.iloc[:, :2].to_numpy() == pytest.approx(a.table.iloc[:, :2].to_numpy(), rel=1e-6)


def test_mean_curve_is_halfway_and_sd_is_sample_sd():
    a, b = one(sigma0=300.0), one(sigma0=340.0)
    r = average([a, b], ["a", "b"])
    m = r.analysis
    for e in (0.01, 0.05):
        want = (np.interp(e, a.eps_p, a.sigma_p) + np.interp(e, b.eps_p, b.sigma_p)) / 2
        assert np.interp(e, m.eps_p, m.sigma_p) == pytest.approx(want, rel=1e-3)
    u = [a.props.uts, b.props.uts]
    assert r.stats["uts"] == (pytest.approx(np.mean(u)), pytest.approx(np.std(u, ddof=1)), 2)
    t = m.table.iloc[:, :2].to_numpy()
    assert (np.diff(t, axis=0) > 0).all()


def test_stops_at_the_earliest_necking_and_says_which():
    long, short = one(n=0.4), one(n=0.1, K=400.0)
    assert short.eps_p[-1] < 0.6 * long.eps_p[-1]
    m = average([long, short, long], ["uzun", "kısa", "uzun2"]).analysis
    assert m.eps_p[-1] == pytest.approx(short.eps_p[-1])
    assert any("kısa" in w for w in m.warnings)
    assert m.extrap is not None and (m.table["Kaynak"] == "tahmin").any()


def test_single_specimen_has_no_sd():
    assert average([one()], ["a"]).stats["E"][1:] == (None, 1)


def test_mixed_brittle_counts_for_E_but_not_for_the_table():
    a = one()
    r = average([a, brittle()], ["a", "gevrek"])
    assert r.stats["E"][2] == 2 and r.stats["rp02"][2] == 1
    assert r.analysis.yld.rp02 == pytest.approx(a.yld.rp02)
    assert len(r.analysis.table) and any("1 numunede Rp0,2 belirlenemedi" in w for w in r.analysis.warnings)


def test_all_brittle_has_no_table():
    m = average([brittle(), brittle()], ["a", "b"]).analysis
    assert m.yld is None and len(m.table) == 0


def test_toe_is_removed_before_averaging():
    a, b = one(toe=True), one(toe=False)
    m = average([a, b], ["a", "b"]).analysis
    assert m.elastic.E == pytest.approx(200_000, rel=0.03)
    i = np.searchsorted(m.curve.strain, 0.001)
    assert m.curve.stress[i] == pytest.approx(200, rel=0.05)  # toe removed, curves aligned


def test_z_fixes_alpha():
    m = average([one(), one()], ["a", "b"], reduction_area=0.55).analysis
    assert m.extrap.alpha_source == "Z"


def test_very_different_materials_warn():
    m = average([one(), one(sigma0=700.0)], ["a", "b"]).analysis
    assert any("aynı malzeme" in w for w in m.warnings)


def test_luders_plateau_is_kept():
    s, t = _luders_curve()
    a = analyze(CurveData(strain=s, stress=t))
    m = average([a, a], ["a", "b"]).analysis
    assert m.yld.upper_yield == pytest.approx(320, abs=1)
    assert m.table.iloc[0, 1] == pytest.approx(280, abs=2)
    assert m.ludwik.params["n"] == pytest.approx(a.ludwik.params["n"], abs=0.05)


def test_sd_band_matches_the_specimens():
    a, b = one(sigma0=300.0), one(sigma0=340.0)
    r = average([a, b], ["a", "b"])
    m = r.analysis
    e = 0.03
    i = int(np.searchsorted(m.eps_p, e))
    pair = [np.interp(m.eps_p[i], x.eps_p, x.sigma_p) for x in (a, b)]
    assert r.hard_sd[i] == pytest.approx(np.std(pair, ddof=1), rel=1e-6)
    assert len(r.eng_sd) == len(m.curve.strain) and r.eng_sd[-1] > 0
    assert average([a], ["a"]).eng_sd is None
