"""Synthetic tensile curves with known parameters, for tests and the sample file.

Model: linear elastic until true stress reaches sigma0, then Ludwik hardening
sigma_true = sigma0 + K * eps_p**n, with eps_p = eps_true - sigma_true / E.
Converted to engineering values; after the Considere necking point (max
engineering stress) the stress drops linearly by 15 % to eps_end.
"""
import numpy as np
from scipy.optimize import brentq


def _true_stress(eps_t, E, sigma0, K, n):
    if E * eps_t <= sigma0:
        return E * eps_t
    f = lambda s: s - sigma0 - K * max(eps_t - s / E, 0.0) ** n
    return brentq(f, sigma0, sigma0 + K * eps_t**n + 1.0)


def _base_curve(E, sigma0, K, n, eps_end, n_points):
    eps_t_end = np.log1p(eps_end)
    n_el = max(n_points // 6, 20)
    grid = np.concatenate([
        np.linspace(0.0, 2.0 * sigma0 / E, n_el, endpoint=False),
        np.linspace(2.0 * sigma0 / E, eps_t_end, n_points - n_el),
    ])
    sig_t = np.array([_true_stress(e, E, sigma0, K, n) for e in grid])
    strain = np.expm1(grid)
    stress = sig_t / (1.0 + strain)
    i_uts = int(np.argmax(stress))
    post = strain > strain[i_uts]
    if post.any():
        frac = (strain[post] - strain[i_uts]) / (strain[-1] - strain[i_uts])
        stress[post] = stress[i_uts] * (1.0 - 0.15 * frac)
    return strain, stress


def make_curve(E=200_000.0, sigma0=300.0, K=600.0, n=0.4, eps_end=0.30,
               n_points=1500, noise=0.0, toe=False, after_fracture=False, seed=0):
    strain, stress = _base_curve(E, sigma0, K, n, eps_end, n_points)
    if toe:
        a = 0.0005  # toe up to E*a/2 = 50 MPa
        s_toe = np.linspace(0.0, a, 40, endpoint=False)
        keep = stress > E * a / 2.0
        strain = np.concatenate([s_toe, strain[keep] + a / 2.0])
        stress = np.concatenate([E * s_toe**2 / (2.0 * a), stress[keep]])
    if after_fracture:
        tail_s = strain[-1] + np.linspace(0.001, 0.02, 20)
        strain = np.concatenate([strain, tail_s])
        stress = np.concatenate([stress, np.full(20, 2.0)])
    if noise > 0:
        rng = np.random.default_rng(seed)
        stress = stress + rng.normal(0.0, noise, stress.shape)
    return strain, stress


def rp02_true_value(E, sigma0, K, n, offset=0.002):
    """Engineering stress where the curve crosses the 0.2 % offset line."""
    strain, stress = _base_curve(E, sigma0, K, n, 0.05, 20000)
    d = stress - E * (strain - offset)
    i = int(np.argmax(d < 0))
    t = d[i - 1] / (d[i - 1] - d[i])
    return float(stress[i - 1] + t * (stress[i] - stress[i - 1]))


def necking_plastic_strain(E, sigma0, K, n):
    """Engineering plastic strain at max engineering stress (uniform elongation)."""
    strain, stress = _base_curve(E, sigma0, K, n, 0.5, 20000)
    i = int(np.argmax(stress))
    return float(strain[i] - stress[i] / E)
