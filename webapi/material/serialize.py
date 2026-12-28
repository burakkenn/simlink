"""Analysis -> JSON-safe dict. Pure: no FastAPI imports."""
from __future__ import annotations

import math

import numpy as np

from materialfit.average import Average, toe_offset
from materialfit.extrapolate import extend
from materialfit.hardening import predict
from materialfit.pipeline import Analysis

MAX_POINTS = 2000
MODEL_GRID = 60
MEMBER_POINTS = 400


def _f(v):
    """Python float, or None for NaN/inf/None."""
    if v is None:
        return None
    v = float(v)
    return v if math.isfinite(v) else None


def _list(a) -> list:
    return [_f(v) for v in np.asarray(a, dtype=float).ravel().tolist()]


def thin(x, y, keep: list[int], max_points: int = MAX_POINTS) -> tuple[list, list]:
    """Uniform stride plus the indices in `keep`, original order, at most max_points points."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    n = len(x)
    if n <= max_points:
        return _list(x), _list(y)
    keep_idx = sorted({int(i) for i in keep if 0 <= int(i) < n})
    n_uniform = max(max_points - len(keep_idx), 2)
    idx = np.unique(np.concatenate([np.linspace(0, n - 1, n_uniform).astype(int), keep_idx]))
    return _list(x[idx]), _list(y[idx])


def _models(a: Analysis) -> list[dict]:
    if len(a.eps_p) == 0:
        return []
    grid = np.linspace(max(a.eps_p[1] if len(a.eps_p) > 1 else 1e-4, 1e-4), a.eps_p.max(), MODEL_GRID)
    out = []
    for fit in (a.hollomon, a.ludwik):
        if fit is None:
            continue
        out.append({"model": fit.model, "params": {k: _f(v) for k, v in fit.params.items()},
                    "r2": _f(fit.r2), "x": _list(grid), "y": _list(predict(fit, grid))})
    return out


def _ext(a: Analysis) -> dict | None:
    x = a.extrap
    if x is None:
        return None
    g = np.concatenate([[x.eps_end], x.eps])
    return {
        "alpha": _f(x.alpha), "alpha_source": x.alpha_source, "alpha_status": x.alpha_status,
        "eps_end": _f(x.eps_end), "sig_end": _f(x.sig_end),
        "fracture": None if x.fracture is None else [_f(x.fracture[0]), _f(x.fracture[1])],
        "x": thin(g, g, [len(g) - 1])[0],
        "swift": thin(g, extend(x.eps_end, x.sig_end, x.swift, x.voce, 1.0, g), [len(g) - 1])[1],
        "voce": thin(g, extend(x.eps_end, x.sig_end, x.swift, x.voce, 0.0, g), [len(g) - 1])[1],
        "used": thin(g, extend(x.eps_end, x.sig_end, x.swift, x.voce, x.alpha, g), [len(g) - 1])[1],
    }


def analysis_json(a: Analysis, auto_range: tuple[float, float]) -> dict:
    c, el, p = a.curve, a.elastic, a.props
    brittle = a.yld is None
    ex, ey = thin(c.strain, c.stress, [p.idx_uts, len(c.strain) - 1])
    n = a.hollomon.params.get("n") if a.hollomon is not None else None
    return {
        "results": {
            "E": _f(el.E), "r2": _f(el.r2),
            "E_measured": _f(a.E_measured), "E_fixed": a.E_measured is not None, "E_source": a.e_source, "open_end": a.open_end,
            # ± from shifting the E window a little (one specimen); None for the average / fixed E
            "E_unc": _f(a.unc[0]) if a.unc else None,
            "rp02_unc": _f(a.unc[1]) if a.unc and not brittle else None,
            "rp02": None if brittle else _f(a.yld.rp02),
            "uts": _f(p.uts), "ag": _f(p.uniform_elongation), "af": _f(p.fracture_elongation),
            "n": _f(n),
            "upper_yield": None if brittle else _f(a.yld.upper_yield),
            "lower_yield": None if brittle else _f(a.yld.lower_yield),
        },
        "brittle": brittle,
        "auto_range": [_f(auto_range[0]), _f(auto_range[1])],
        "stress_max": _f(np.max(c.stress)),
        "charts": {
            "eng": {"strain": ex, "stress": ey, "stitch_strain": _f(c.stitch_strain)},
            "elastic": {"E": _f(el.E), "intercept": _f(el.intercept),
                        "range": [_f(el.stress_range[0]), _f(el.stress_range[1])]},
            "yield": None if brittle else {"strain": _f(a.yld.strain_at_rp02), "stress": _f(a.yld.rp02)},
            "uts": {"strain": _f(c.strain[p.idx_uts]), "stress": _f(c.stress[p.idx_uts])},
            "true": dict(zip(("eps_p", "sigma_p"),
                             thin(a.eps_p, a.sigma_p, [len(a.eps_p) - 1] if len(a.eps_p) else []))),
            "models": _models(a),
            "ext": _ext(a),
        },
        "nu": a.nu,
        "table": [{"eps": _f(r["Plastic Strain [-]"]), "sigma": _f(r["Stress [MPa]"]),
                   "source": str(r["Kaynak"])} for _, r in a.table.iterrows()],
        "notes": [{"text": str(w), "kind": getattr(w, "kind", "uyarı"), "area": getattr(w, "area", "genel")}
                  for w in a.warnings],
    }


def member_json(a: Analysis) -> dict:
    return {"E": _f(a.elastic.E), "uts": _f(a.props.uts), "error": None,
            "warn": any(getattr(w, "kind", "uyarı") == "uyarı" and getattr(w, "area", "genel") == "genel"
                        for w in a.warnings)}


def average_json(avg: Average, included: list[Analysis], members: list[dict]) -> dict:
    """Same shape as analysis_json, with means in `results`, plus sd, members and the single curves."""
    a = avg.analysis
    out = analysis_json(a, a.elastic.stress_range)
    out["results"].update({k: _f(v[0]) for k, v in avg.stats.items()}, r2=None)
    measured = [m.E_measured for m in included if m.E_measured is not None]
    out["results"].update(E_source="fixed" if measured else "unload" if all(m.e_source == "unload" for m in included) else "fit", E_fixed=bool(measured), E_measured=_f(np.mean(measured)) if measured else None,
                          E_unc=None, rp02_unc=None)
    out["stats"] = {"n_specimens": len(included), "sd": {k: _f(v[1]) for k, v in avg.stats.items()}}
    out["members"] = members
    out["charts"]["uts"] = {"strain": _f(avg.uts_strain), "stress": _f(a.props.uts)}
    out["charts"]["others"] = []
    # same index choice as thin() made for the mean curves above, so the band lines up with them
    out["charts"]["eng"]["sd"] = None if avg.eng_sd is None else thin(
        a.curve.strain, avg.eng_sd, [a.props.idx_uts, len(a.curve.strain) - 1])[1]
    out["charts"]["true"]["sd"] = None if avg.hard_sd is None else thin(
        a.eps_p, avg.hard_sd, [len(a.eps_p) - 1])[1]
    for m in included:
        x, y = thin(m.curve.strain - toe_offset(m), m.curve.stress, [m.props.idx_uts], MEMBER_POINTS)
        out["charts"]["others"].append({"strain": x, "stress": y})
    return out
