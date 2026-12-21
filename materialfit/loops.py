"""Unload–reload loops inside a tensile test.

Some tests unload the specimen (often to zero) every so often and load it again. For yield,
UTS and hardening only the monotonic envelope counts; the unloading branches give a better
Young's modulus than the first loading, which is often curved in soft metals.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

DROP = 0.3          # the stress must fall by at least 30 % of where the unloading started
MIN_PEAK = 0.05     # ... from a point above 5 % of the test's peak (noise near zero is ignored)
RELOAD = 0.98       # a loop ends when the stress is back to 98 % of where it started
FIT_TOP, FIT_BOTTOM = 0.1, 0.6  # E fit: the unloading branch between 10 % and 60 % of the drop
MIN_FIT_POINTS = 5


@dataclass(frozen=True)
class Loop:
    start: int   # last point before unloading (on the envelope)
    bottom: int  # lowest stress of the loop
    end: int     # first point back on the envelope


def find_loops(strain, stress) -> list[Loop]:
    """Unload–reload loops in order. A drop that never comes back (fracture) is not a loop."""
    s, t = np.asarray(strain, float), np.asarray(stress, float)
    n = len(t)
    if n == 0:
        return []
    floor = MIN_PEAK * float(np.max(t))
    loops: list[Loop] = []
    pk = 0
    i = 1
    while i < n:
        if t[i] >= t[pk]:
            pk = i
        elif t[pk] > floor and t[i] < (1 - DROP) * t[pk]:
            back = np.nonzero(t[i:] >= RELOAD * t[pk])[0]
            if not len(back):
                break  # never reloaded: fracture or the end of the test
            end = i + int(back[0])
            bottom = pk + int(np.argmin(t[pk:end + 1]))
            # elastic unloading gives strain back; a pause/relaxation dip does not
            if s[bottom] < s[pk]:
                loops.append(Loop(pk, bottom, end))
            pk = end
            i = end
        i += 1
    return loops


def envelope_mask(n: int, loops: list[Loop]) -> np.ndarray:
    """True for points on the monotonic curve: everything except the inside of each loop."""
    keep = np.ones(n, bool)
    for lp in loops:
        keep[lp.start + 1:lp.end] = False
    return keep


def unload_modulus(strain, stress, loops: list[Loop]) -> float | None:
    """Median slope of the unloading branches, or None if no branch is usable."""
    s, t = np.asarray(strain, float), np.asarray(stress, float)
    slopes = []
    for lp in loops:
        top, low = t[lp.start], t[lp.bottom]
        drop = top - low
        seg = np.arange(lp.start, lp.bottom + 1)
        m = (t[seg] <= top - FIT_TOP * drop) & (t[seg] >= top - FIT_BOTTOM * drop)
        if m.sum() < MIN_FIT_POINTS:
            continue
        slope = np.polyfit(s[seg][m], t[seg][m], 1)[0]
        if slope > 0:
            slopes.append(slope)
    return float(np.median(slopes)) if slopes else None
