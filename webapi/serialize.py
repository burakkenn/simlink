"""SimLink objects -> plain JSON."""
from __future__ import annotations

import math

from simlink.materials import Material
from simlink.runner import MAX_REFINE_LEVEL, CaseResult


def _clean(v):
    if isinstance(v, float) and not math.isfinite(v):
        return None
    if isinstance(v, (list, tuple)):
        return [_clean(x) for x in v]
    if isinstance(v, dict):
        return {k: _clean(x) for k, x in v.items()}
    if hasattr(v, "item"):  # numpy scalar
        return _clean(v.item())
    return v


def case_json(r: CaseResult) -> dict:
    return {"params": _clean(dict(r.params)), "status": r.status,
            "outputs": {k: _clean(v) for k, v in r.outputs.items()},
            "reference": _clean(r.reference), "ref_error_pct": _clean(r.ref_error_pct),
            "mesh_change_pct": _clean(r.mesh_change_pct), "flags": list(r.flags), "message": r.message,
            "pictures": dict(r.pictures), "scene": r.scene, "mesh": _clean([dict(h) for h in r.mesh]) if r.mesh else [],
            "mesh_level": r.mesh_level, "unsettled": list(r.unsettled),
            "richardson": {k: _clean(v) for k, v in r.richardson.items()}, "next_seconds": _clean(r.next_seconds),
            "can_refine": r.can_refine, "refine_failed": r.refine_failed,
            "at_limit": r.mesh_level is not None and r.mesh_level >= MAX_REFINE_LEVEL}


def material_json(m: Material) -> dict:
    curve = None
    if m.eng_strain is not None:
        curve = [[_clean(float(e)), _clean(float(s))] for e, s in zip(m.eng_strain, m.eng_stress)]
    return {"id": m.id, "digest": m.digest, "E": float(m.E), "nu": float(m.nu), "yield_stress": float(m.table.iloc[0, 1]),
            "source": m.source, "test_curve": curve}
