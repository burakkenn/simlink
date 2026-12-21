"""Past-UTS extension of the true hardening curve.

After necking the force–extension data no longer gives the local stress, so the curve
is extended with a blend of Swift (keeps hardening, upper bound) and Voce (saturates,
lower bound): B = alpha*Swift + (1-alpha)*Voce. If the reduction of area Z at fracture is
known, the fracture point (Bridgman-corrected, neck shape from Le Roy) fixes alpha.
"""
from __future__ import annotations

import numpy as np

from materialfit.hardening import FitResult, predict
from materialfit.tensile import fracture_index

LE_ROY = 1.1  # a/R = 1.1 * (eps_f - eps_u), Le Roy et al. (1981)


MIN_STEP = 1e-3  # min relative stress rise per extension point, keeps the ANSYS table strictly increasing


def fracture_stress(stress, idx_uts: int) -> float:
    """Engineering stress just before the fracture drop (see tensile.fracture_index)."""
    return float(np.asarray(stress, float)[fracture_index(stress, idx_uts)])


def fracture_point(Z: float, eng_stress_f: float,
                   eps_u_true: float) -> tuple[float, float] | None:
    """(true plastic strain, Bridgman equivalent stress) at fracture; None if Z is unusable.

    Z: reduction of area as a fraction (0..1). eng_stress_f: engineering stress at fracture
    (fracture force / A0). eps_u_true: true uniform strain ln(1 + Ag).
    """
    if not 0.0 < Z < 1.0:
        return None
    eps_f = float(np.log(1.0 / (1.0 - Z)))
    if eps_f <= eps_u_true:
        return None
    s_avg = eng_stress_f / (1.0 - Z)
    a_over_R = LE_ROY * (eps_f - eps_u_true)
    R_over_a = 1.0 / a_over_R
    s_eq = s_avg / ((1.0 + 2.0 * R_over_a) * np.log(1.0 + a_over_R / 2.0))
    # Z is measured on the broken (unloaded) specimen, so eps_f is already plastic strain
    return eps_f, float(s_eq)


def blend(swift: FitResult, voce: FitResult, alpha: float, eps) -> np.ndarray:
    return alpha * predict(swift, eps) + (1.0 - alpha) * predict(voce, eps)


def extend(eps_end: float, sig_end: float, swift: FitResult, voce: FitResult,
           alpha: float, eps) -> np.ndarray:
    """Blend shifted so it starts exactly at the last measured point.

    Each point rises at least MIN_STEP*sig_end above the previous one, so a saturating
    Voce tail still gives a strictly increasing table after %.6g formatting.
    """
    e = np.asarray(eps, float)
    out = sig_end + blend(swift, voce, alpha, e) - blend(swift, voce, alpha, [eps_end])[0]
    prev = sig_end
    for i in np.nonzero(e > eps_end)[0]:
        out[i] = max(out[i], prev * (1.0 + MIN_STEP))
        prev = out[i]
    return out


def alpha_for_point(eps_end: float, sig_end: float, swift: FitResult, voce: FitResult,
                    eps_pf: float, sig_pf: float) -> tuple[float, str]:
    """alpha that makes the extension pass through (eps_pf, sig_pf).

    Returns (alpha, status), status: "ok", "clipped" (outside [0, 1]) or
    "undetermined" (Swift and Voce rise equally, any alpha gives the same curve).
    """
    dS = predict(swift, [eps_pf])[0] - predict(swift, [eps_end])[0]
    dV = predict(voce, [eps_pf])[0] - predict(voce, [eps_end])[0]
    if abs(dS - dV) < 1e-9:
        return 0.5, "undetermined"
    a = (sig_pf - sig_end - dV) / (dS - dV)
    status = "ok" if 0.0 <= a <= 1.0 else "clipped"
    return float(min(max(a, 0.0), 1.0)), status
