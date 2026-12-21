"""E window on curves that bend from the start (cast copper alloys) and the Rp estimate behind it."""
import numpy as np
import pytest

from materialfit.elastic import _rp_estimate, auto_elastic_range, fit_modulus, offset_yield

E, RP = 104_000.0, 334.0


def ramberg_osgood(n=4.0, uts=680.0, eps_end=0.2, points=3000, tail=True):
    """Strain–stress of a soft, early-bending alloy (ε = σ/E + 0.002·(σ/Rp)^n), then a fracture drop."""
    sig = np.linspace(0, uts, points)
    eps = sig / E + 0.002 * (sig / RP) ** n
    keep = eps <= eps_end
    eps, sig = eps[keep], sig[keep]
    if tail:  # fracture: stress falls through every window at large strain
        drop = np.linspace(sig[-1], 0.15 * sig[-1], 40)
        eps = np.append(eps, eps[-1] + np.linspace(1e-4, 4e-3, 40))
        sig = np.append(sig, drop)
    return eps, sig


def test_rp_estimate_ignores_the_fracture_drop():
    s, t = ramberg_osgood()
    rp = _rp_estimate(s, t, (40.0, 120.0))
    assert rp == pytest.approx(RP, rel=0.03)


@pytest.mark.parametrize("n", [4.0, 6.0, 10.0])
def test_e_close_to_the_initial_slope_when_the_curve_bends_early(n):
    s, t = ramberg_osgood(n=n)
    rng = auto_elastic_range(s, t)
    el = fit_modulus(s, t, rng)
    assert el.E == pytest.approx(E, rel=0.06)
    assert rng[1] <= 0.75 * RP
    assert offset_yield(s, t, el).rp02 == pytest.approx(RP, rel=0.03)
