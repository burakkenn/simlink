"""Analysis core of the Malzeme step: request models and the cached, error-friendly runners."""
from __future__ import annotations

import logging
from functools import lru_cache
from typing import Literal

from materialfit.average import average
from materialfit.elastic import auto_elastic_range, fixed_modulus
from materialfit.io import to_engineering
from materialfit.notes import InputError, Note
from materialfit.pipeline import analyze, check_E_fixed, check_points
from pydantic import BaseModel

from . import store
from .serialize import member_json

log = logging.getLogger("uvicorn.error")  # ends up in server.log


class AnalyzeIn(BaseModel):
    file_id: str
    mode: Literal["stress_strain", "force_extension"]
    x_col: str
    y_col: str
    A0: float | None = None
    L0: float | None = None
    nu: float = 0.3
    z_pct: float | None = None
    alpha: float | None = None
    range: tuple[float, float] | None = None
    x2_col: str | None = None
    E_fixed: float | None = None  # MPa; typed in by the user, replaces the measured E


class SpecimenIn(BaseModel):
    file_id: str
    mode: Literal["stress_strain", "force_extension"]
    x_col: str
    y_col: str
    A0: float | None = None
    L0: float | None = None
    range: tuple[float, float] | None = None
    included: bool = True
    x2_col: str | None = None


class AverageIn(BaseModel):
    specimens: list[SpecimenIn]
    E_fixed: float | None = None  # MPa; the same for every specimen
    nu: float = 0.3
    z_pct: float | None = None
    alpha: float | None = None


def readable(exc: Exception) -> InputError:
    """An unexpected numeric failure (e.g. LinAlgError) as a message the user can act on."""
    log.error("analysis failed", exc_info=exc)
    return InputError("Bu veriyle hesap yapılamadı. "
                      "Sütun seçimini, veri türünü ve E hesap aralığını kontrol et.", "genel")


def run_analysis(body: AnalyzeIn):
    try:
        return _run_analysis(body)
    except InputError:
        raise
    except Exception as exc:  # noqa: BLE001 — shown to the user instead of a bare 500
        raise readable(exc) from exc


def _run_analysis(body: AnalyzeIn):
    entry = store.get(body.file_id)
    curve = to_engineering(entry.df, body.mode, body.x_col, body.y_col, A0=body.A0, L0=body.L0,
                           x2_col=body.x2_col)
    check_points(curve)
    a = analyze(curve, stress_range=body.range, nu=body.nu, reduction_area=z_fraction(body), alpha=body.alpha,
                E_fixed=body.E_fixed)
    # the range the automatic analysis would use (with unloading loops: where the E line sits)
    auto = a.elastic.stress_range if body.range is None or body.E_fixed is not None else (
        fixed_modulus(curve.strain, curve.stress, curve.unload_E).stress_range if curve.unload_E
        else auto_elastic_range(curve.strain, curve.stress))
    return a, auto


def z_fraction(body) -> float | None:
    if body.z_pct is None:
        return None
    if not 0 < body.z_pct < 100:
        raise InputError("Z 0 ile 100 arasında olmalı.", "Z")
    return body.z_pct / 100


@lru_cache(maxsize=128)
def analyze_specimen(file_id, mode, x_col, y_col, A0, L0, stress_range, x2_col=None, E_fixed=None):
    """Cached: ν, Z and α only affect the average, so changing them must not redo every specimen."""
    curve = to_engineering(store.get(file_id).df, mode, x_col, y_col, A0=A0, L0=L0, x2_col=x2_col)
    return analyze(curve, stress_range=stress_range, E_fixed=E_fixed)


def run_average(body: AverageIn):
    """(average, included analyses, one summary per specimen). Unusable specimens are skipped and noted."""
    check_E_fixed(body.E_fixed)  # the same for every specimen: an input error, not a bad specimen
    members, included, names, notes, first_error = [], [], [], [], None
    for s in body.specimens:
        try:
            try:
                a = analyze_specimen(s.file_id, s.mode, s.x_col, s.y_col, s.A0, s.L0, s.range, s.x2_col,
                                     body.E_fixed)
            except InputError:
                raise
            except Exception as exc:  # noqa: BLE001 — one bad specimen must not stop the average
                raise readable(exc) from exc
            name = store.get(s.file_id).name
        except InputError as exc:
            members.append({"E": None, "uts": None, "warn": True, "error": str(exc)})
            if s.included:
                first_error = first_error or exc
                notes.append(Note(f"{len(members)}. numune hesaplanamadı, ortalamaya girmedi: {exc}"))
            continue
        members.append(member_json(a))
        if s.included:
            included.append(a)
            names.append(name)
    if not included:
        raise first_error or InputError("En az bir numune seçili olmalı.", "genel")
    avg = average(included, names, nu=body.nu, reduction_area=z_fraction(body), alpha=body.alpha)
    avg.analysis.warnings[:0] = notes
    return avg, included, members
