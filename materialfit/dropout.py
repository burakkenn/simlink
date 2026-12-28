"""Extensometer taken off mid-test: find where its column stops, continue with the crosshead.

Real tests remove the clip-on extensometer before fracture. Its column then goes empty,
jumps to a junk value or freezes while the force keeps changing.
"""
from __future__ import annotations

import numpy as np

MIN_VALID = 20        # points of good data before a drop-out can be called
ACTIVE = 0.5          # the force must still be above half its running peak
JUMP = 0.3            # one-step fall larger than 30 % of the largest value so far
FROZEN_POINTS = 20    # unchanged reading for this many points ...
FROZEN_CHANGE = 0.05  # ... while the force moves by more than 5 % of the test's peak (a coarse reading stands still for less)
MIN_LOAD = 0.05       # a jump counts above this share of the test's peak force; below it the reading only settles
OVERLAP_MIN = 10
R2_MIN = 0.95


def find_dropout(x, y) -> int | None:
    """Index of the first point after the extensometer stopped, or None."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    n = len(x)
    ypk = np.fmax.accumulate(np.where(np.isfinite(y), y, -np.inf))
    ymax = float(np.max(ypk)) if n else 0.0
    xmin, xmax, prev, valid, frozen = np.inf, -np.inf, None, 0, None
    i = 0
    while i < n:
        if not np.isfinite(y[i]):
            i += 1
            continue
        active = valid >= MIN_VALID and y[i] > ACTIVE * ypk[i]
        if not np.isfinite(x[i]):
            if active and not np.isfinite(x[i:i + MIN_VALID]).any():
                return i
            i += 1
            continue
        if active and prev is not None and xmax > 0:
            if x[i] < x[prev] - JUMP * (xmax - min(xmin, 0.0)) and y[i] > max(0.8 * y[prev], MIN_LOAD * ymax):
                return i
            if x[i] == x[prev]:
                frozen = prev + 1 if frozen is None else frozen
                if (i - frozen + 1 >= FROZEN_POINTS
                        and abs(y[i] - y[frozen]) > FROZEN_CHANGE * ymax):
                    return frozen
            else:
                frozen = None
        else:
            frozen = None
        xmin, xmax = min(xmin, x[i]), max(xmax, x[i])
        prev = i
        valid += 1
        i += 1
    return None


def stitch(x, x2, k: int):
    """(x continued after index k from x2, scale a), or None if x2 does not track x.

    In the plastic part before the drop-out x ≈ a·x2 + b; after it the increments of x2,
    scaled by a, are added to the last good x — the usual extensometer/crosshead splice.
    """
    x, x2 = np.asarray(x, float), np.asarray(x2, float)
    pre = np.arange(k)
    ok = np.isfinite(x[pre]) & np.isfinite(x2[pre])
    if not ok.any():
        return None
    last = pre[ok][-1]
    sel = pre[ok & (x[pre] > 0.5 * x[last])]
    if len(sel) < OVERLAP_MIN:
        return None
    a, b = np.polyfit(x2[sel], x[sel], 1)
    pred = a * x2[sel] + b
    ss = np.sum((x[sel] - x[sel].mean()) ** 2)
    r2 = 1.0 - np.sum((x[sel] - pred) ** 2) / ss if ss > 0 else 0.0
    if a <= 0 or r2 < R2_MIN:
        return None
    out = x.copy()
    out[k:] = x[last] + a * (x2[k:] - x2[last])
    return out, float(a)
