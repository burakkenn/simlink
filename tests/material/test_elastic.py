import numpy as np
import pytest

from materialfit.elastic import auto_elastic_range, fit_modulus, offset_yield
from tests.synthetic import make_curve, rp02_true_value


def _E(strain, stress):
    return fit_modulus(strain, stress, auto_elastic_range(strain, stress))


def test_modulus_clean():
    s, t = make_curve()
    assert _E(s, t).E == pytest.approx(200_000, rel=0.01)


def test_modulus_with_toe_and_noise():
    s, t = make_curve(toe=True, noise=2.0)
    assert _E(s, t).E == pytest.approx(200_000, rel=0.03)


def test_rp02_matches_model():
    s, t = make_curve()
    el = _E(s, t)
    y = offset_yield(s, t, el)
    assert y.rp02 == pytest.approx(rp02_true_value(200_000, 300, 600, 0.4), rel=0.02)


def test_rp02_with_toe_and_noise():
    s, t = make_curve(toe=True, noise=2.0)
    y = offset_yield(s, t, _E(s, t))
    assert y.rp02 == pytest.approx(rp02_true_value(200_000, 300, 600, 0.4), rel=0.03)


def test_low_E_warning():
    s, t = make_curve()
    el = _E(s * 6.0, t)
    assert el.E < 40_000 and len(el.warnings) == 1


def test_no_warning_on_clean_curve():
    s, t = make_curve()
    assert _E(s, t).warnings == []


def test_no_luders_on_smooth_curve():
    s, t = make_curve()
    y = offset_yield(s, t, _E(s, t))
    assert y.upper_yield is None and y.lower_yield is None


def test_luders_detected():
    E = 200_000.0
    e1 = np.linspace(0, 320 / E, 60)
    s1 = E * e1
    e2 = np.linspace(e1[-1] + 1e-5, e1[-1] + 0.0003, 10)
    s2 = np.linspace(318, 300, 10)
    e3 = np.linspace(e2[-1] + 1e-4, 0.02, 80)
    s3 = 300 + np.sin(np.linspace(0, 40, 80)) * 0.5
    e4 = np.linspace(0.0201, 0.15, 200)
    s4 = 300 + 900 * (e4 - 0.02) ** 0.6
    strain = np.concatenate([e1, e2, e3, e4])
    stress = np.concatenate([s1, s2, s3, s4])
    y = offset_yield(strain, stress, _E(strain, stress))
    assert y.upper_yield == pytest.approx(320, abs=1.0)
    assert y.lower_yield == pytest.approx(300, abs=1.0)


def test_no_false_luders_with_noise():
    s, t = make_curve(toe=True, noise=2.0)
    y = offset_yield(s, t, _E(s, t))
    assert y.upper_yield is None
