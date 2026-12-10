"""Plain mesh arithmetic: change between meshes, Richardson extrapolation, time of the next mesh."""
from __future__ import annotations

import math

TIME_GROWTH = 1.2  # solve time grows a little faster than the element count


def change_pct(before: float | None, now: float | None) -> float | None:
    if before is None or now is None or before == 0:
        return None
    return abs(now - before) / abs(before) * 100.0


def richardson(values: list, n_elem: list, dim: int) -> float | None:
    """Value on an infinitely fine mesh from the last three meshes (coarse → fine).

    Refinement ratios come from the element counts, r = (n_fine / n_coarse)^(1/dim), so uneven steps
    are fine (Celik et al. 2008, the GCI procedure). None when it cannot be trusted: fewer than three
    meshes, a missing count, a zero change or changes of opposite sign (the value oscillates)."""
    if len(values) < 3 or len(n_elem) < 3:
        return None
    f1, f2, f3 = values[-3:]
    n1, n2, n3 = n_elem[-3:]
    if None in (f1, f2, f3, n1, n2, n3) or min(n1, n2, n3) <= 0:
        return None
    e21, e32 = f2 - f1, f3 - f2
    if e21 == 0 or e32 == 0 or (e32 / e21) < 0:
        return None
    r21, r32 = (n2 / n1) ** (1 / dim), (n3 / n2) ** (1 / dim)
    if r21 <= 1 or r32 <= 1:
        return None
    ratio = abs(e21 / e32)  # > 1 when the change shrinks
    if ratio <= 1:
        return None  # the change grows: not converging, nothing to extrapolate to
    # Celik's "fine" pair is our (f2, f3): order p from r32, corrected for the uneven r21
    try:  # very uneven ratios make the iteration run away: no estimate, never an error
        p = math.log(ratio) / math.log(r32)
        for _ in range(50):
            q = math.log((r32 ** p - 1) / (r21 ** p - 1))
            new = abs(math.log(ratio) + q) / math.log(r32)
            if abs(new - p) < 1e-12:
                p = new
                break
            p = new
        if not math.isfinite(p) or p <= 0 or p > 20:
            return None
        return f3 + (f3 - f2) / (r32 ** p - 1)
    except (ArithmeticError, ValueError):
        return None


def next_seconds(mesh: list) -> float | None:
    """Rough time of one more mesh: the last one's time, scaled by how fast the elements grew."""
    if len(mesh) < 2:
        return None
    a, b = mesh[-2], mesh[-1]
    if not a.get("n_elem") or not b.get("n_elem") or b.get("seconds") is None:
        return None
    return float(b["seconds"]) * (b["n_elem"] / a["n_elem"]) ** TIME_GROWTH
