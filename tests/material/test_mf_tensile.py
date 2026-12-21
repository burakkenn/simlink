import numpy as np
import pytest

from materialfit.elastic import auto_elastic_range, fit_modulus, offset_yield
from materialfit.tensile import plastic_true, tensile_props, true_curve
from material.synthetic import make_curve, necking_plastic_strain


def _setup():
    s, t = make_curve()
    el = fit_modulus(s, t, auto_elastic_range(s, t))
    return s, t, el


def test_uts_is_max():
    s, t, el = _setup()
    p = tensile_props(s, t, el)
    assert p.uts == pytest.approx(t.max()) and p.idx_uts == int(np.argmax(t))


def test_true_curve_formula():
    ts, tt = true_curve(np.array([0.0, 0.1]), np.array([0.0, 500.0]), 1)
    assert ts[1] == pytest.approx(np.log(1.1)) and tt[1] == pytest.approx(550.0)


def test_true_curve_stops_at_uts():
    s, t, el = _setup()
    p = tensile_props(s, t, el)
    ts, tt = true_curve(s, t, p.idx_uts)
    assert len(ts) == p.idx_uts + 1


def test_plastic_true_starts_at_zero():
    s, t, el = _setup()
    p = tensile_props(s, t, el)
    rp = offset_yield(s, t, el).rp02
    ep, sp = plastic_true(*true_curve(s, t, p.idx_uts), el.E, rp)
    assert ep[0] == 0.0 and sp[0] == pytest.approx(rp)
    assert np.all(np.diff(ep) > 0)


def test_uniform_elongation_synthetic():
    s, t, el = _setup()
    p = tensile_props(s, t, el)
    assert p.uniform_elongation == pytest.approx(
        necking_plastic_strain(200_000, 300, 600, 0.4), rel=0.05)


def test_fracture_elongation_after_uniform():
    s, t, el = _setup()
    p = tensile_props(s, t, el)
    assert p.fracture_elongation > p.uniform_elongation


def test_fracture_elongation_at_start_of_fracture_drop():
    import numpy as np
    from materialfit.elastic import auto_elastic_range, fit_modulus
    from materialfit.tensile import tensile_props
    s, t = make_curve()
    # fracture sampled over several points: strain keeps growing while the load collapses
    ds = np.linspace(0.002, 0.006, 6)
    s2 = np.concatenate([s, s[-1] + ds])
    t2 = np.concatenate([t, t[-1] * np.array([0.85, 0.7, 0.55, 0.4, 0.25, 0.12])])
    el = fit_modulus(s2, t2, auto_elastic_range(s2, t2))
    p = tensile_props(s2, t2, el)
    expected = s[-1] - (t[-1] - el.intercept) / el.E
    assert p.fracture_elongation == pytest.approx(expected, abs=1e-6)
