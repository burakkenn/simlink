"""A record with only a handful of points before yield."""
import numpy as np

from materialfit import elastic
from materialfit.elastic import auto_elastic_range, fit_modulus, sensitivity
from materialfit.io import CurveData
from materialfit.pipeline import analyze


def record(m, noise=0.0):
    """E = 200 GPa, yields at 200 MPa, a slack start; m points, half of them in the first 1 %."""
    e = np.concatenate([np.linspace(0, 0.01, m // 2, endpoint=False), np.linspace(0.01, 0.2, m - m // 2)])
    p = np.concatenate([[0], np.geomspace(1e-8, 0.3, 20000)])
    s = 200 + 150 * (1 - np.exp(-12 * p))
    clean = np.interp(e, np.r_[0, s / 200e3 + p], np.r_[0, s])
    x = e + 3e-4 * (1 - np.exp(-clean / 12))
    return CurveData(x, clean + np.random.default_rng(1).normal(0, noise, m))


def test_few_points_leave_the_slack_start_out():
    a = analyze(record(110))
    assert abs(a.elastic.E / 200e3 - 1) < 0.05  # 25 % too low when the slack start was in the line
    assert a.elastic.stress_range[0] > 0.15 * a.yld.rp02


def test_few_points_are_never_reported_as_certain():
    """Shifting the window by 15 % changes nothing here, since no point is that close to its ends; the points still scatter."""
    s = np.r_[0, 60, 80, 100, 120, 140, 200, np.full(20, 210)]
    e = np.r_[s[:7] / 200e3, np.linspace(0.004, 0.1, 20)] + np.r_[0, 1, -1, 1, -1, 1, np.zeros(21)] * 1e-5
    a = fit_modulus(e, s, (50, 150))
    half = sensitivity(e, s, a)[0]
    assert half / a.E > 0.05 and abs(a.E - 200e3) < half


def test_points_that_scatter_get_a_wider_window():
    """Soft and noisy: 0.3 × Rp0.2 of its straight part is only 15 times the scatter of the strain wide."""
    off, wide = [], []
    for k in range(20):
        c = record(1500)
        a = analyze(CurveData(c.strain + np.random.default_rng(k).normal(0, 2.5e-5, 1500), c.stress))
        off.append(a.elastic.E / 200e3 - 1)
        wide.append((a.elastic.stress_range[1] - a.elastic.stress_range[0]) / a.yld.rp02)
    assert np.sqrt(np.mean(np.square(off))) < 0.06 and np.median(wide) > 0.35


def test_a_strain_signal_that_wanders_keeps_the_usual_window(monkeypatch):
    c = record(1500)
    x = c.strain + np.random.default_rng(1).normal(0, 2.5e-5, 1500) + 2e-4 * np.sin(c.stress / 12)
    a = auto_elastic_range(x, c.stress)
    monkeypatch.setattr(elastic, "SCATTER", 1e9)
    assert a == auto_elastic_range(x, c.stress)


def test_many_points_keep_the_usual_window():
    a = analyze(record(4000))
    lo, hi = a.elastic.stress_range
    assert abs((hi - lo) / a.yld.rp02 - 0.30) < 0.01 and abs(a.elastic.E / 200e3 - 1) < 0.01
