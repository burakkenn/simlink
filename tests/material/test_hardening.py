import numpy as np
import pytest

from materialfit.elastic import auto_elastic_range, fit_modulus, offset_yield
from materialfit.hardening import fit_hollomon, fit_ludwik, fit_swift, fit_voce, predict
from materialfit.tensile import plastic_true, tensile_props, true_curve
from material.synthetic import make_curve


def _plastic(**kw):
    s, t = make_curve(**kw)
    el = fit_modulus(s, t, auto_elastic_range(s, t))
    rp = offset_yield(s, t, el).rp02
    p = tensile_props(s, t, el)
    return plastic_true(*true_curve(s, t, p.idx_uts), el.E, rp, el.intercept)


def test_ludwik_recovers_params():
    ep, sp = _plastic()
    f = fit_ludwik(ep, sp)
    assert f.params["sigma0"] == pytest.approx(300, rel=0.03)
    assert f.params["n"] == pytest.approx(0.4, rel=0.05)
    assert f.r2 > 0.999


def test_hollomon_on_pure_power_law():
    ep = np.linspace(0.002, 0.2, 200)
    f = fit_hollomon(ep, 800 * ep**0.2)
    assert f.params["K"] == pytest.approx(800, rel=0.01)
    assert f.params["n"] == pytest.approx(0.2, rel=0.01)
    assert f.r2 > 0.999


def test_hollomon_ignores_zero_strain_point():
    ep, sp = _plastic()
    f = fit_hollomon(ep, sp)
    assert np.isfinite(f.params["K"]) and 0 < f.params["n"] < 1


def test_predict_shape():
    ep, sp = _plastic()
    for f in (fit_hollomon(ep, sp), fit_ludwik(ep, sp)):
        assert predict(f, ep).shape == ep.shape


def test_swift_and_voce_fit_plastic_curve():
    ep, sp = _plastic()
    sw, vo = fit_swift(ep, sp), fit_voce(ep, sp)
    assert sw.model == "swift" and set(sw.params) == {"K", "eps0", "n"}
    assert vo.model == "voce" and set(vo.params) == {"sigma0", "Q", "b"}
    assert sw.r2 > 0.99
    assert vo.r2 > 0.97
    # Swift keeps rising, Voce saturates -> Swift is the upper bound at large strain
    assert predict(sw, [1.0])[0] > predict(vo, [1.0])[0]


@pytest.mark.parametrize("fn", [fit_swift, fit_voce])
def test_swift_voce_need_points(fn):
    with pytest.raises(ValueError):
        fn([0.0, 0.01, 0.02, 0.03], [300, 320, 330, 335])
