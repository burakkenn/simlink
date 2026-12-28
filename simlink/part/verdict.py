"""What may be said about a solved part. The page has a sentence for every code (web/src/part/words.ts)."""
from __future__ import annotations

from simlink.meshstats import change_pct
from simlink.part.assembly import weakest
from simlink.part.corner import HIDDEN

LIMIT_PCT = 2.0
NO_YIELD, OVER, SHARP, ROUGH, EDGE, HOLDS = "no_yield", "over", "sharp", "rough", "edge", "holds"
BENT, CLOSE = "bent", "close"  # it buckles under this load; it holds, but not much more would make it buckle
BUCKLES = 3.0  # below this many times the load buckling is told about: a real part is never as straight as the drawing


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


def _buckling(say: dict, outputs: dict) -> dict:
    """What a slender part that is pressed does before it yields, and a corner that needs a look."""
    b, ok, s = outputs.get("buckle"), outputs.get("buckle_ok"), outputs.get("s_corner")
    out = {**say, "buckle": b, "buckle_ok": None if ok is None else bool(ok), "by_buckle": False,
           "corner": None if s is None or HIDDEN * s < outputs["s_watch"] else "flat" if outputs.get("corner_flat") else "round"}
    if b is None:
        return out
    if b <= 1 and say["code"] != OVER:
        out["code"] = BENT
    elif say["code"] == HOLDS and b < BUCKLES and b < (say["factor"] or b + 1):
        out["code"] = CLOSE
    if out["code"] in (BENT, CLOSE) or (say["factor"] is not None and b < say["factor"]):
        out |= {"factor": b, "by_buckle": True}
    return out


def summary(outputs: dict, values: list[float], yield_: float | None, thickness: float) -> dict:
    """Everything the result screen says besides the numbers themselves."""
    code = judge(values, outputs.get("s_edge"), yield_)
    watch, edge = outputs["s_watch"], outputs.get("s_edge")
    factor = yield_ / watch if code in (OVER, EDGE, HOLDS) and watch > 0 else None
    last = change_pct(values[-2], values[-1]) if len(values) > 1 else None
    return _buckling({"code": code, "factor": factor, "yield": yield_,
            "settled": len(values) > 1 and (last is None or last <= LIMIT_PCT),
            "edge_higher": edge is not None and edge > watch,
            "all_near": bool(outputs.get("all_near")),
            "large": outputs["u_max"] > 0.5 * thickness}, outputs)


CALM = 0.5  # a stress still moving below this share of its yield decides nothing, unless it is the one nearest to its yield


def assembly_summary(outputs: dict, meshes: list[list[dict]], yields: list[float | None], thickness: float) -> dict:
    """The same for an assembly, from the rows of every body on every mesh (assembly.read); "body": the weakest, "bodies": each."""
    last, each, lead = meshes[-1], [], weakest(meshes[-1], yields)
    for i, (row, sy) in enumerate(zip(last, yields)):
        values = [m[i]["s"] for m in meshes]
        code, change = judge(values, row["edge"], sy), change_pct(values[-2], values[-1]) if len(values) > 1 else None
        settled = len(values) > 1 and (change is None or change <= LIMIT_PCT)
        if code in (SHARP, ROUGH) and i != lead and row["s"] < CALM * sy:
            code = EDGE if row["edge"] is not None and row["edge"] > sy else HOLDS
        each.append({"code": code, "s": row["s"], "edge": row["edge"], "yield": sy, "settled": settled, "factor": sy / row["s"] if sy and row["s"] > 0 else None})
    factor = each[lead]["factor"]  # of the whole, also where the sentence is about another one
    order = (OVER, NO_YIELD, SHARP, ROUGH, EDGE, HOLDS)
    code = min((e["code"] for e in each), key=order.index)
    if each[lead]["code"] != code:  # the sentence is about the body it is true for
        lead = max((i for i, e in enumerate(each) if e["code"] == code), key=lambda i: (each[i]["edge"] if code == EDGE else each[i]["s"]) / (yields[i] or 1))
    edge = max((e["edge"] for e in each if e["edge"] is not None), default=None)
    return _buckling({"code": code, "factor": factor if code in (OVER, EDGE, HOLDS) else None, "yield": yields[lead], "settled": each[lead]["settled"],
            "edge_higher": edge is not None and edge > max(e["s"] for e in each), "edge": edge, "all_near": bool(last[lead]["all_near"]),
            "large": outputs["u_max"] > 0.5 * thickness, "body": lead + 1, "bodies": each}, outputs)
