import numpy as np
import pandas as pd
import pytest

from simlink import calibrate as cal
from simlink.materials import COLS, Material
from simlink.templates.base import ConvergenceError

E = 200000.0


def _material(post=True, drop=False):
    """Hollomon-like test: UTS at e=0.2, then the force falls (neck); optional fracture drop at the end."""
    e = np.linspace(0, 0.2, 41)[1:]
    s = 500 * (1 - np.exp(-e / 0.05)) + 200
    if post:
        e2 = np.linspace(0.2, 0.3, 21)[1:]
        s2 = s[-1] - 400 * (e2 - 0.2) ** 1.5 * 10
        e, s = np.r_[e, e2], np.r_[s, s2]
    if drop:
        e, s = np.r_[e, e[-1] + 0.001], np.r_[s, s[-1] * 0.85]
    ep = np.linspace(0, 1.0, 30)
    table = pd.DataFrame({COLS[0]: ep, COLS[1]: 350 + 400 * ep ** 0.4})
    return Material(E=E, nu=0.3, table=table, eng_strain=np.r_[0.0, e], eng_stress=np.r_[0.0, s], source="test")


def _old_at(m, ep):
    t = m.table
    return np.interp(ep, t[COLS[0]], t[COLS[1]])  # flat past the end, as ANSYS MISO


def test_tail_knob_includes_the_old_tail():
    """At the knob's neutral point the tail is the material's own tail (scaled to meet σ_u at the neck)."""
    m = _material()
    eu, su = cal.uts_point(m)
    epu = eu - su / E
    t = cal.tail_table(m, cal.NEUTRAL).to_numpy()
    tail = t[t[:, 0] > epu]
    expect = _old_at(m, tail[:, 0]) * su / _old_at(m, epu)
    inside = tail[:, 0] <= m.table[COLS[0]].iloc[-1]
    assert np.allclose(tail[inside, 1], expect[inside], rtol=2e-3)
    assert (tail[~inside, 1] <= expect[~inside] * 1.03).all()  # past the old end: only the 0.1 % rise per point


def test_tail_knob_tilts_softer_and_harder():
    m = _material()
    eu, su = cal.uts_point(m)
    ep = eu - su / E + 0.5
    at = lambda k: float(np.interp(ep, *cal.tail_table(m, k).to_numpy().T))  # noqa: E731
    vals = [at(k) for k in np.linspace(0, 1, 51)]
    assert all(a <= b for a, b in zip(vals, vals[1:]))  # harder as the knob turns
    assert vals[0] < at(cal.NEUTRAL) < vals[-1]


def test_tail_table_increasing_and_keeps_known_part():
    m = _material()
    eu, su = cal.uts_point(m)
    epu = eu - su / E
    t = cal.tail_table(m, 0.5)
    assert list(t.columns) == list(COLS)
    a = t.to_numpy()
    assert (np.diff(a, axis=0) > 0).all()
    known = m.table[m.table[COLS[0]] < epu]
    known = known[known[COLS[1]] < su]
    assert np.allclose(a[: len(known)], known.to_numpy())
    assert a[len(known)] == pytest.approx([epu, su])
    assert len(a) == len(known) + 1 + 25 and a[-1, 0] == pytest.approx(1.5)


def test_target_range_cuts_fracture():
    m = _material(drop=True)
    te, ts = cal.target_range(m)
    i = int(np.argmax(m.eng_stress))
    assert te[0] == m.eng_strain[i] and len(te) == len(m.eng_strain) - i - 1  # the 15 % drop is left out


def test_target_range_none_without_post_uts():
    assert cal.target_range(_material(post=False)) is None


def test_mismatch_short_curve_is_1e9():
    target = (np.array([0.2, 0.25, 0.3]), np.array([600.0, 580.0, 550.0]))
    assert cal.mismatch_pct([(0.0, 0.0), (0.24, 600.0)], target) == 1e9
    assert cal.mismatch_pct([(0.0, 0.0), (0.2, 600.0), (0.3, 550.0)], target) == pytest.approx(
        100 * abs(575 - 580) / 580 / 3)


def _stub(best=0.6):
    """Fake solve: the curve misses the test by |w - best| (as %), read back from the table it gets."""
    m0 = _material()
    target = cal.target_range(m0)

    def solve(mat):
        w = _w_of(mat, m0)
        te, ts = target
        k = 1 + abs(w - best)
        return [(0.0, 0.0)] + list(zip(te.tolist(), (ts * k).tolist()))
    return m0, solve


_GRID = np.linspace(0, 1, 1001)


def _w_of(mat, m0):
    """Recover the knob: the grid table closest to the one the solve got."""
    if not hasattr(_w_of, "tables"):
        _w_of.tables = np.array([cal.tail_table(m0, k)[COLS[1]].to_numpy() for k in _GRID])
    return float(_GRID[np.argmin(np.abs(_w_of.tables - mat.table[COLS[1]].to_numpy()).sum(axis=1))])


def test_fit_finds_w():
    m, solve = _stub(0.6)
    seen = []
    f = cal.fit(m, solve, on_trial=seen.append)
    assert f.w == pytest.approx(0.6, abs=0.02) and f.settled and not f.edge and not f.stopped
    assert len(f.trials) == len(seen) <= cal.MAX_EVALS
    assert f.pct == min(t.pct for t in f.trials)
    assert f.table.equals(cal.tail_table(m, f.w))


def test_fit_failed_trial_scores_1e9():
    m, solve = _stub(0.6)

    def flaky(mat):
        if _w_of(mat, m) < 0.4:  # the first golden-section trial (0.38) fails
            raise ConvergenceError("yakınsamadı", {})
        return solve(mat)
    f = cal.fit(m, flaky)
    assert any(t.pct == 1e9 for t in f.trials) and f.w == pytest.approx(0.6, abs=0.02)


def test_fit_uses_a_partial_curve_that_covers_the_range():
    """ANSYS stopped near the end of the test: the curve it got is still compared, not thrown away."""
    m, solve = _stub(0.6)
    te, _ = cal.target_range(m)

    def stops_late(mat):
        c = solve(mat)
        part = [q for q in c if q[0] <= te[0] + 0.97 * (te[-1] - te[0])]
        raise ConvergenceError("yakınsamadı", {"eng_curve": part})
    f = cal.fit(m, stops_late)
    assert f.ok and all(t.pct < 1e9 for t in f.trials) and f.w == pytest.approx(0.6, abs=0.02)


def test_fit_partial_curve_too_short_still_fails():
    m, solve = _stub(0.6)
    te, _ = cal.target_range(m)

    def stops_early(mat):
        part = [q for q in solve(mat) if q[0] <= te[0] + 0.5 * (te[-1] - te[0])]
        raise ConvergenceError("yakınsamadı", {"eng_curve": part})
    f = cal.fit(m, stops_early, max_evals=3)
    assert not f.ok and all(t.pct == 1e9 for t in f.trials)


def test_fit_all_failed_is_not_ok():
    m, _ = _stub()

    def boom(mat):
        raise ConvergenceError("yakınsamadı", {})
    f = cal.fit(m, boom, max_evals=5)
    assert not f.ok and f.table is None and len(f.trials) == 5


def test_fit_edge_flag():
    m, solve = _stub(1.0)
    f = cal.fit(m, solve)
    assert f.edge and f.w >= 0.98


def test_fit_stop_keeps_best():
    m, solve = _stub(0.6)

    def stop_at_4(trial):
        if len(seen) == 3:
            raise cal.StopFit()
        seen.append(trial)
    seen = []
    f = cal.fit(m, solve, on_trial=stop_at_4)
    assert f.stopped and len(f.trials) == 4 and f.pct == min(t.pct for t in f.trials) and f.table is not None


def test_with_table_copies():
    m = _material()
    t = cal.tail_table(m, 0.3)
    n = cal.with_table(m, t, " + ters çözüm (w=0.30)")
    assert n.source == "test + ters çözüm (w=0.30)" and n.table.equals(t) and m.table is not t
    assert n.eng_strain is m.eng_strain
