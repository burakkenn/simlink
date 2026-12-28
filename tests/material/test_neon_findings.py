"""Rare records that used to be read wrongly without a word."""
import numpy as np
import pandas as pd
import pytest

from material.synthetic import make_curve
from materialfit.average import average
from materialfit.dropout import find_dropout
from materialfit.elastic import auto_elastic_range, fit_modulus, fixed_modulus, offset_yield
from materialfit.io import CurveData, to_engineering
from materialfit.notes import InputError
from materialfit.pipeline import analyze


def strong(E=110_000.0, rp=900.0, uts=950.0):
    """Titanium-like: straight nearly up to its UTS."""
    e = np.r_[np.linspace(0, rp / E, 400), np.linspace(rp / E, 0.08, 400)[1:]]
    return e, np.where(e <= rp / E, E * e, uts - (uts - rp) * np.exp(-(e - rp / E) / 0.01))


def test_a_typed_range_above_60_percent_of_the_uts_is_used_whole():
    s, t = strong()
    bent = t + np.where(t > 580, 0.02 * (t - 580), 0)  # the upper part has a slope of its own
    low, high = fit_modulus(s, bent, (300, 560)).E, fit_modulus(s, bent, (600, 800)).E
    assert low == pytest.approx(110e3, rel=1e-3) and high == pytest.approx(110e3 * 1.02, rel=1e-3)
    assert fixed_modulus(s + 0.001, t, 110e3, (600, 800)).intercept == pytest.approx(-110, rel=0.01)


def test_a_dip_while_still_elastic_is_no_upper_yield():
    s, t = make_curve(sigma0=350.0)[:2]
    k = int(np.argmax(t > 290))
    t = t.copy()
    t[k:k + 8] *= 0.9
    c = CurveData(strain=s, stress=t, warnings=[])
    a = analyze(c)
    assert a.yld.upper_yield is None and a.sigma_p[0] == pytest.approx(a.yld.rp02)
    assert np.all(np.diff(a.eps_p) > 0)


def test_a_brittle_record_with_one_point_of_the_collapse_keeps_its_straight_part():
    t = np.linspace(0, 400, 300)
    s = t / 120e3 + 0.0004 * (1 - np.exp(-t / 20))  # grips settle first
    s, t = np.r_[s, 0.006], np.r_[t, 60.0]
    lo, hi = auto_elastic_range(s, t)
    assert lo > 60 and fit_modulus(s, t, (lo, hi)).E == pytest.approx(120e3, rel=0.02)


def test_a_range_in_which_the_stress_does_not_rise_is_refused():
    s, t = make_curve()[:2]
    s = np.r_[np.linspace(0.001, 0.0, 10), s[1:]]
    t = np.r_[np.linspace(0, 5, 10), t[1:] + 5]
    with pytest.raises(InputError, match="artmıyor"):
        analyze(CurveData(strain=s, stress=t, warnings=[]), stress_range=(0.0, 4.9))
    assert analyze(CurveData(strain=s, stress=t, warnings=[]), stress_range=(0.0, 4.9), E_fixed=200e3).elastic.E == 200e3


def test_a_coarse_extensometer_reading_is_not_a_dead_one():
    """0.01 % steps at 50 readings a second: a hundred equal readings in a row while the stress climbs 20 MPa."""
    s = np.linspace(0, 0.03, 30_000)
    t = np.minimum(200e3 * s, 500 + 3000 * (s - 0.0025))
    assert find_dropout(np.round(s * 100, 2), t) is None
    dead = np.where(np.arange(len(s)) > 20_000, s[20_000], s)
    t2 = np.minimum(200e3 * s, 300 + 20_000 * s)
    assert find_dropout(dead, t2) == 20_001


def test_an_extensometer_that_starts_below_zero_may_wobble_at_zero():
    rng = np.random.default_rng(1)
    s = np.linspace(0, 0.02, 2000)
    t = np.minimum(200e3 * s, 500 + 3000 * (s - 0.0025))
    assert find_dropout(s - 0.001 + rng.normal(0, 5e-6, 2000), t) is None
    y = np.r_[np.full(100, 5.0), t + 5]  # waits under a small preload
    assert find_dropout(np.r_[np.zeros(100), s] + rng.normal(0, 5e-6, 2100), y) is None


def cut_record(end="cut"):
    s, t = make_curve()[:2]
    k = int(np.argmax(t)) - 20
    return CurveData(strain=s[:k], stress=t[:k], warnings=[], end=end)


def test_z_needs_the_force_at_fracture():
    a = analyze(cut_record(), reduction_area=0.6)
    assert a.extrap.fracture is None and any("kopma kuvveti bilinmiyor" in str(w) for w in a.warnings)
    assert analyze(cut_record("fracture"), reduction_area=0.6).extrap.fracture is not None


def test_the_mean_tells_that_records_were_cut():
    a = [analyze(cut_record()) for _ in range(2)]
    m = average(a, ["1", "2"], reduction_area=0.6).analysis
    assert any("2 numunede ekstensometre verisi yarıda" in str(w) for w in m.warnings)
    assert m.extrap.fracture is None


def test_percent_strain_is_told_with_a_typed_in_E_too():
    s, t = make_curve()[:2]
    df = pd.DataFrame({"a": s[s < 0.0095] * 100, "b": t[s < 0.0095]})
    c = to_engineering(df, "stress_strain", "a", "b")
    assert c.strain_guess == "oran"
    assert any("yüzde olabilir" in str(w) for w in analyze(c, E_fixed=200e3).warnings)
    assert not any("yüzde olabilir" in str(w) for w in analyze(c, E_fixed=2.5e3).warnings)
