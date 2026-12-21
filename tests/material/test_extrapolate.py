import numpy as np
import pytest

from materialfit.extrapolate import alpha_for_point, blend, extend, fracture_point
from materialfit.hardening import FitResult

SW = FitResult("swift", {"K": 700.0, "eps0": 0.01, "n": 0.2}, 1.0)
VO = FitResult("voce", {"sigma0": 300.0, "Q": 250.0, "b": 15.0}, 1.0)
E_END, S_END = 0.15, 480.0


def test_fracture_point_bridgman():
    r = fracture_point(0.5, 300.0, 0.1)
    assert r is not None
    ep_f, s_eq = r
    assert 450 < s_eq < 600  # Bridgman lowers the 600 MPa average neck stress
    # Z is measured on the broken, unloaded specimen: ln(1/(1-Z)) is already plastic strain
    assert ep_f == pytest.approx(np.log(2), abs=1e-12)


@pytest.mark.parametrize("Z, eps_u", [(0.0, 0.1), (1.0, 0.1), (-0.2, 0.1), (0.05, 0.2)])
def test_fracture_point_invalid(Z, eps_u):
    assert fracture_point(Z, 300.0, eps_u) is None


def test_extend_is_continuous_and_blend_bounds():
    assert extend(E_END, S_END, SW, VO, 0.5, [E_END])[0] == pytest.approx(S_END)
    e = np.array([0.5, 1.0])
    assert np.all(blend(SW, VO, 1.0, e) > blend(SW, VO, 0.0, e))
    assert np.all(blend(SW, VO, 0.3, e) == pytest.approx(0.3 * blend(SW, VO, 1.0, e) + 0.7 * blend(SW, VO, 0.0, e)))


def test_alpha_round_trip():
    target = extend(E_END, S_END, SW, VO, 0.3, [0.8])[0]
    a, status = alpha_for_point(E_END, S_END, SW, VO, 0.8, target)
    assert a == pytest.approx(0.3, abs=1e-9)
    assert status == "ok"


def test_alpha_clipped_above_swift():
    a, status = alpha_for_point(E_END, S_END, SW, VO, 0.8, 5000.0)
    assert a == 1.0 and status == "clipped"
    a, status = alpha_for_point(E_END, S_END, SW, VO, 0.8, 0.0)
    assert a == 0.0 and status == "clipped"


def test_alpha_undetermined_when_models_coincide():
    a, status = alpha_for_point(E_END, S_END, SW, SW, 0.8, 600.0)
    assert a == 0.5 and status == "undetermined"


def test_fracture_stress_skips_drop_tail():
    from materialfit.extrapolate import fracture_stress
    # gradual necking drop, then the fracture event sampled over several points
    s = np.array([100, 200, 280, 279, 277, 274, 270, 266, 262, 230, 190, 150, 110, 60, 30.0])
    assert fracture_stress(s, 2) == 262.0
    # data already cut right at fracture -> last point
    assert fracture_stress(np.array([100, 200, 280, 278, 276, 274.0]), 2) == 274.0
