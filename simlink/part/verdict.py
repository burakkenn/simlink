"""What may be said about a solved part. The page has a sentence for every code (web/src/part/words.ts)."""
from __future__ import annotations

from simlink.meshstats import change_pct

LIMIT_PCT = 2.0
NO_YIELD, OVER, SHARP, ROUGH, EDGE, HOLDS = "no_yield", "over", "sharp", "rough", "edge", "holds"


def judge(values: list[float], edge: float | None, yield_: float | None) -> str:
    """`values`: the watched stress on every mesh, coarse to fine; `edge`: the highest one beside the fixed faces."""
    if yield_ is None:
        return NO_YIELD
    if values[-1] > yield_:
        return OVER
    change = change_pct(values[-2], values[-1]) if len(values) > 1 else None
    settled = len(values) > 1 and (change is None or change <= LIMIT_PCT)  # None: no stress at all, on both
    if not settled:
        steps = [b - a for a, b in zip(values, values[1:])]
        growing = len(steps) >= 2 and steps[-1] > 0 and steps[-1] >= steps[-2] > 0
        return SHARP if growing else ROUGH
    return EDGE if edge is not None and edge > yield_ else HOLDS


def summary(outputs: dict, values: list[float], yield_: float | None, thickness: float) -> dict:
    """Everything the result screen says besides the numbers themselves."""
    code = judge(values, outputs.get("s_edge"), yield_)
    watch, edge = outputs["s_watch"], outputs.get("s_edge")
    factor = yield_ / watch if code in (OVER, EDGE, HOLDS) and watch > 0 else None
    last = change_pct(values[-2], values[-1]) if len(values) > 1 else None
    return {"code": code, "factor": factor, "yield": yield_,
            "settled": len(values) > 1 and (last is None or last <= LIMIT_PCT),
            "edge_higher": edge is not None and edge > watch,
            "all_near": bool(outputs.get("all_near")),
            "large": outputs["u_max"] > 0.5 * thickness}
