"""Hollomon, Ludwik, Swift and Voce hardening fits on true stress vs true plastic strain."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import curve_fit


class FitError(ValueError):
    """A fit that cannot be tried; the message is ours (SciPy's own errors are in English)."""


@dataclass
class FitResult:
    model: str
    params: dict[str, float]
    r2: float


def _r2(y, pred):
    ss_tot = float(np.sum((y - y.mean()) ** 2))
    return 1.0 - float(np.sum((y - pred) ** 2)) / ss_tot if ss_tot > 0 else 0.0


def _ludwik(e, s0, K, n):
    return s0 + K * e**n


def _swift(e, K, e0, n):
    return K * (e0 + e) ** n


def _voce(e, s0, Q, b):
    return s0 + Q * (1.0 - np.exp(-b * e))


def predict(fit: FitResult, eps_p) -> np.ndarray:
    e = np.asarray(eps_p, float)
    p = fit.params
    if fit.model == "hollomon":
        return p["K"] * np.power(e, p["n"])
    if fit.model == "swift":
        return _swift(e, p["K"], p["eps0"], p["n"])
    if fit.model == "voce":
        return _voce(e, p["sigma0"], p["Q"], p["b"])
    return _ludwik(e, p["sigma0"], p["K"], p["n"])


def fit_hollomon(eps_p, sigma) -> FitResult:
    """sigma = K * eps_p**n, log-log regression on eps_p > 0.002."""
    e, s = np.asarray(eps_p, float), np.asarray(sigma, float)
    m = e > 0.002
    if m.sum() < 3:
        raise FitError("Hollomon için yeterli plastik veri yok.")
    n, logK = np.polyfit(np.log(e[m]), np.log(s[m]), 1)
    fit = FitResult("hollomon", {"K": float(np.exp(logK)), "n": float(n)}, 0.0)
    fit.r2 = _r2(s[m], predict(fit, e[m]))
    return fit


def fit_ludwik(eps_p, sigma) -> FitResult:
    """sigma = sigma0 + K * eps_p**n. The artificial (0, Rp0.2) start point is excluded."""
    e, s = np.asarray(eps_p, float), np.asarray(sigma, float)
    m = e > 0
    if m.sum() < 4:
        raise FitError("Ludwik için yeterli plastik veri yok.")
    e, s = e[m], s[m]
    s0 = float(s[0])
    K0 = max((s[-1] - s0) / e[-1] ** 0.3, 1.0)
    popt, _ = curve_fit(_ludwik, e, s, p0=[s0, K0, 0.3],
                        bounds=([0.0, 0.0, 0.01], [np.inf, np.inf, 1.0]), maxfev=20000)
    fit = FitResult("ludwik", {"sigma0": float(popt[0]), "K": float(popt[1]), "n": float(popt[2])}, 0.0)
    fit.r2 = _r2(s, predict(fit, e))
    return fit


def _positive(eps_p, sigma, name):
    e, s = np.asarray(eps_p, float), np.asarray(sigma, float)
    m = e > 0
    if m.sum() < 4:
        raise FitError(f"{name} için yeterli plastik veri yok.")
    return e[m], s[m]


def fit_swift(eps_p, sigma) -> FitResult:
    """sigma = K * (eps0 + eps_p)**n — keeps hardening at large strain (upper bound)."""
    e, s = _positive(eps_p, sigma, "Swift")
    popt, _ = curve_fit(_swift, e, s, p0=[s[-1] / e[-1] ** 0.2, 0.002, 0.2],
                        bounds=([1e-9, 1e-6, 0.01], [np.inf, 0.2, 1.0]), maxfev=20000)
    fit = FitResult("swift", {"K": float(popt[0]), "eps0": float(popt[1]), "n": float(popt[2])}, 0.0)
    fit.r2 = _r2(s, predict(fit, e))
    return fit


def fit_voce(eps_p, sigma) -> FitResult:
    """sigma = sigma0 + Q*(1 - exp(-b*eps_p)) — saturates at large strain (lower bound)."""
    e, s = _positive(eps_p, sigma, "Voce")
    popt, _ = curve_fit(_voce, e, s, p0=[s[0], max(s[-1] - s[0], 1.0), min(10.0 / e[-1], 1000.0)],
                        bounds=([0.0, 0.0, 0.1], [np.inf, np.inf, 2000.0]), maxfev=20000)
    fit = FitResult("voce", {"sigma0": float(popt[0]), "Q": float(popt[1]), "b": float(popt[2])}, 0.0)
    fit.r2 = _r2(s, predict(fit, e))
    return fit
