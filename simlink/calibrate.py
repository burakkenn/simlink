"""Post-necking hardening from the test: the material's own tail, tilted by one knob, fitted by solving.

Before the neck the true curve comes straight from the test (the Malzeme step's table). After it the test only
gives force–elongation, and that table's tail is a guess. The knob tilts that tail softer or harder and is
searched until the simulated force–elongation curve matches the test past the peak; the untilted tail is
one knob setting, so the result is never worse than the guess it started from.
(Tried first on real ANSYS: Ling's linear/power blend, then a slope-matched saturation curve — both missed
materialfit's sample by more than its own tail did.)
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Callable

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar

from simlink.materials import COLS, Material
from simlink.templates.base import ConvergenceError

MAX_EVALS = 40
FIT_LIMIT_PCT = 2.0
FAIL = 1e9  # score of a trial that could not be compared
TAIL_POINTS = 25
TAIL_END = 1.5  # plastic strain where the table ends (MISO is flat beyond it)
FRACTURE_DROP = 0.05  # a step drop bigger than 5 % of UTS is fracture
REACH = 0.95  # a curve must cover 95 % of the target range
A_MIN, A_MAX = -0.6, 0.9  # tilt of the old tail per unit plastic strain at knob 0 and 1
NEUTRAL = -A_MIN / (A_MAX - A_MIN)  # knob value that keeps the old tail
MIN_RISE = 1e-3  # MISO needs a strictly rising table


class StopFit(Exception):
    """Raised from on_trial to end the search early; the best trial so far is kept."""


@dataclass
class Trial:
    w: float
    pct: float
    eng_curve: list


@dataclass
class Fit:
    w: float | None
    pct: float
    settled: bool
    edge: bool
    trials: list[Trial] = field(default_factory=list)
    table: pd.DataFrame | None = None
    stopped: bool = False

    @property
    def ok(self) -> bool:
        return self.w is not None


def uts_point(m: Material) -> tuple[float, float]:
    """True strain and true stress at the test's force peak."""
    i = int(np.argmax(m.eng_stress))
    e, s = float(m.eng_strain[i]), float(m.eng_stress[i])
    return float(np.log1p(e)), s * (1 + e)


def tail_table(m: Material, k: float) -> pd.DataFrame:
    """Known part of the table up to the neck, then the material's own tail tilted by the knob.

    tail(εp) = old(εp) · σ_u/old(εp_u) · (1 + a (εp − εp_u)), a from −0.6 (k = 0, softer) to 0.9 (k = 1,
    harder); k = NEUTRAL leaves the old tail as it is, so the search can only match or beat it.
    The old table is read flat past its end, like ANSYS MISO; the tail never falls (min 0.1 % per point).
    """
    eu, su = uts_point(m)
    epu = eu - su / m.E
    t = m.table[COLS]
    if epu <= 0:  # the highest stress is where it yields: no hardening is known before the neck
        epu, su = 0.0, max(su, float(t[COLS[1]].iloc[0]))
    old = lambda x: np.interp(x, t[COLS[0]].to_numpy(float), t[COLS[1]].to_numpy(float))  # noqa: E731
    known = t[(t[COLS[0]] < epu * (1 - 1e-4)) & (t[COLS[1]] < su * (1 - 1e-4))]  # two points in one place are no table
    ep = np.linspace(epu, max(TAIL_END, epu + 0.5), TAIL_POINTS + 1)[1:]
    a = A_MIN + (A_MAX - A_MIN) * float(k)
    sig = old(ep) * su / float(old(epu)) * (1 + a * (ep - epu))
    prev = su
    for n in range(len(sig)):
        sig[n] = prev = max(sig[n], prev * (1 + MIN_RISE))
    tail = pd.DataFrame({COLS[0]: np.r_[epu, ep], COLS[1]: np.r_[su, sig]})
    return pd.concat([known, tail], ignore_index=True)


def target_range(m: Material) -> tuple[np.ndarray, np.ndarray] | None:
    """Test engineering curve from the peak to just before fracture; None without a post-peak part."""
    if m.eng_strain is None:
        return None
    e, s = np.asarray(m.eng_strain, float), np.asarray(m.eng_stress, float)
    i = int(np.argmax(s))
    end = len(s) - 1
    drops = np.nonzero(np.diff(s[i:]) < -FRACTURE_DROP * s[i])[0]
    if len(drops):
        end = i + int(drops[0])
    if end - i < 3:
        return None
    return e[i:end + 1], s[i:end + 1]


def mismatch_pct(eng_curve, target) -> float:
    """Mean |Δσ| / σ (%) on the target strains; FAIL if the curve stops short of the range."""
    te, ts = target
    c = np.asarray(eng_curve, float)
    if len(c) < 2 or c[:, 0].max() < te[0] + REACH * (te[-1] - te[0]):
        return FAIL
    sel = te <= c[:, 0].max()
    sim = np.interp(te[sel], c[:, 0], c[:, 1])
    return float(np.mean(np.abs(sim - ts[sel]) / ts[sel]) * 100.0)


def with_table(m: Material, table: pd.DataFrame, note: str) -> Material:
    return replace(m, table=table.reset_index(drop=True), source=m.source + note)


def solve_and_score(solve: Callable[[Material], list], m: Material, target) -> tuple[list, float]:
    """Solve and compare to the test. A solve that stopped early still counts if its partial curve covers the range."""
    try:
        curve = list(solve(m))
    except ConvergenceError as exc:
        curve = list(exc.outputs.get("eng_curve", []))
    return curve, mismatch_pct(curve, target)


class _Budget(Exception):
    pass


def fit(m: Material, solve: Callable[[Material], list], on_trial: Callable[[Trial], None] | None = None,
        max_evals: int = MAX_EVALS) -> Fit:
    """Bounded search for w in [0, 1]; each trial solves the specimen with that tail."""
    target = target_range(m)
    if target is None:
        raise ValueError("Testte boyun sonrası veri yok.")
    trials: list[Trial] = []
    stopped = False

    def score(w: float) -> float:
        if len(trials) >= max_evals:
            raise _Budget()
        w = float(w)
        curve, pct = solve_and_score(solve, with_table(m, tail_table(m, w), ""), target)
        trials.append(Trial(w, pct, list(curve)))
        if on_trial is not None:
            on_trial(trials[-1])
        return pct

    def search(low: float, high: float) -> None:
        minimize_scalar(score, bounds=(low, high), method="bounded", options={"xatol": 0.01, "maxiter": max_evals})

    try:
        search(0.0, 1.0)
        if all(t.pct >= FAIL for t in trials) and score(NEUTRAL) < FAIL:  # the search can step over a narrow part that solves
            search(NEUTRAL - 0.2, NEUTRAL + 0.2)
    except _Budget:
        pass
    except StopFit:
        stopped = True
    good = [t for t in trials if t.pct < FAIL]
    if not good:
        return Fit(None, FAIL, False, False, trials, None, stopped)
    best = min(good, key=lambda t: t.pct)
    return Fit(best.w, best.pct, best.pct <= FIT_LIMIT_PCT, best.w <= 0.02 or best.w >= 0.98,
               trials, tail_table(m, best.w), stopped)
