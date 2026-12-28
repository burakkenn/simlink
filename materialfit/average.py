"""Average of repeated tests of the same material, shaped like a single Analysis."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from materialfit.ansys_export import COLS
from materialfit.elastic import ElasticResult, YieldResult
from materialfit.extrapolate import fracture_stress
from materialfit.io import CurveData
from materialfit.notes import InputError, Note
from materialfit.pipeline import Analysis, harden
from materialfit.tensile import TensileProps, true_curve

GRID = 400
MAX_UTS_CV = 0.15  # UTS scatter above this is unlikely for one material

Stat = tuple[float | None, float | None, int]  # mean, sample sd (None below 2 values), count


@dataclass
class Average:
    analysis: Analysis
    stats: dict[str, Stat]
    uts_strain: float  # mean engineering strain at UTS (the mean curve may end earlier)
    eng_sd: np.ndarray | None = None  # sample sd of the stress at each mean-curve point (2+ specimens)
    hard_sd: np.ndarray | None = None  # same for the true hardening curve (eps_p, sigma_p)


def toe_offset(a: Analysis) -> float:
    """Strain where the elastic line hits zero stress (grip slack)."""
    return -a.elastic.intercept / a.elastic.E


def _stat(values) -> Stat:
    v = [float(x) for x in values if x is not None]
    if not v:
        return None, None, 0
    return float(np.mean(v)), (float(np.std(v, ddof=1)) if len(v) > 1 else None), len(v)


def _mean_sd(rows) -> tuple[np.ndarray, np.ndarray | None]:
    rows = np.asarray(rows, float)
    return rows.mean(axis=0), (rows.std(axis=0, ddof=1) if len(rows) > 1 else None)


def _stats(items: list[Analysis]) -> dict[str, Stat]:
    return {
        "E": _stat(a.elastic.E for a in items),
        "rp02": _stat(a.yld.rp02 if a.yld else None for a in items),
        "uts": _stat(a.props.uts for a in items),
        "ag": _stat(a.props.uniform_elongation for a in items),
        "af": _stat(a.props.fracture_elongation for a in items),
        "n": _stat(a.hollomon.params["n"] if a.hollomon else None for a in items),
    }


def _mean_engineering(items: list[Analysis]) -> tuple[CurveData, np.ndarray | None]:
    """Mean engineering curve (grip slack removed) up to the earliest UTS."""
    curves = []
    for a in items:
        i = a.props.idx_uts + 1
        x = np.maximum.accumulate(a.curve.strain[:i] - toe_offset(a))  # np.interp needs rising x
        x, first = np.unique(x, return_index=True)
        curves.append((x, a.curve.stress[:i][first]))
    end = min(x[-1] for x, _ in curves)
    grid = np.unique(np.concatenate([np.linspace(0.0, min(0.01, end), GRID), np.linspace(0.0, end, GRID)]))
    mean, sd = _mean_sd([np.interp(grid, x, y) for x, y in curves])
    return CurveData(strain=grid, stress=mean), sd


def _mean_hardening(items: list[Analysis]):
    """Mean true stress at equal plastic strain, up to where every specimen still has data.

    Sampled at the earliest-ending specimen's own points, so the fits weigh the curve
    the same way as for a single test.
    """
    ref = min(items, key=lambda a: a.eps_p[-1]).eps_p
    start = min(max(a.eps_p[1] for a in items), ref[-1])  # longest Lüders plateau
    grid = np.concatenate([[0.0, start], ref[ref > start]])
    return (grid, *_mean_sd([np.interp(grid, a.eps_p, a.sigma_p) for a in items]))


def average(items: list[Analysis], names: list[str], nu: float = 0.3,
            reduction_area: float | None = None, alpha: float | None = None) -> Average:
    if not 0.0 <= nu < 0.5:
        raise InputError("Poisson oranı 0 ile 0,5 arasında olmalı (0,5 dahil değil).", "nu")
    st = _stats(items)
    warnings: list[Note] = []
    uts, uts_sd, _ = st["uts"]
    if uts_sd is not None and uts_sd > MAX_UTS_CV * uts:
        warnings.append(Note("Numunelerin çekme dayanımı birbirinden çok farklı. Hepsi aynı malzeme mi, "
                             "sütunlar ve A₀ doğru mu?"))
    open_ends = sum(a.open_end for a in items)
    if open_ends:
        warnings.append(Note(f"{open_ends} numunenin kaydı yük düşmeden bitiyor; ortalama UTS ve uzamalar olduğundan düşük olabilir."))
    cut = sum(a.curve.end == "cut" for a in items)
    if cut:
        warnings.append(Note(f"{cut} numunede ekstensometre verisi yarıda bitiyor ve sonrası kullanılmadı; ortalama UTS ve uzamalar "
                             "olduğundan düşük olabilir."))
    corrected = sum(a.compliance for a in items)
    if corrected:
        warnings.append(Note(f"{corrected} numunede makine ve çenelerin esnemesi gerinimden çıkarıldı (makine esnekliği "
                             "düzeltmesi).", "bilgi"))
    E = st["E"][0]
    el = ElasticResult(E=E, intercept=0.0, r2=float("nan"),
                       stress_range=tuple(np.mean([a.elastic.stress_range for a in items], axis=0)))
    curve, eng_sd = _mean_engineering(items)
    props = TensileProps(uts=uts, uniform_elongation=st["ag"][0], fracture_elongation=st["af"][0],
                         idx_uts=len(curve.strain) - 1)
    ts, tt = true_curve(curve.strain, curve.stress, props.idx_uts)
    common = dict(curve=curve, elastic=el, props=props, true_strain=ts, true_stress=tt, nu=nu, warnings=warnings)
    uts_strain = float(np.mean([a.curve.strain[a.props.idx_uts] - toe_offset(a) for a in items]))

    # a specimen needs at least one point past yield to have a hardening curve
    ductile = [(a, n) for a, n in zip(items, names) if a.yld is not None and len(a.eps_p) > 1]
    if not ductile:
        warnings.append(Note("Bu kayıtlardan pekleşme eğrisi oluşturulamadı: eğriler %0,2 offset doğrusunu kesmiyor ya da sonrasında "
                             "yeterli veri yok. Plastisite tablosu oluşturulmadı; ANSYS için yalnızca E ve ν var."))
        return Average(Analysis(**common, yld=None, eps_p=np.array([]), sigma_p=np.array([]), hollomon=None,
                                ludwik=None, table=pd.DataFrame(columns=COLS + ["Kaynak"])), st, uts_strain, eng_sd)
    if len(ductile) < len(items):
        no_yield = sum(a.yld is None for a in items)
        if no_yield:
            warnings.append(Note(f"{no_yield} numunede Rp0,2 belirlenemedi; akma ortalamasına ve ANSYS tablosuna girmedi."))
        if len(items) - len(ductile) - no_yield:
            warnings.append(Note(f"{len(items) - len(ductile) - no_yield} numunede pekleşme eğrisi için yeterli veri yok; "
                                 "ANSYS tablosuna girmedi, Rp0,2 değeri ortalamada."))
    plastic = [a for a, _ in ductile]
    ends = [a.eps_p[-1] for a in plastic]
    k = int(np.argmin(ends))
    if ends[k] < 0.7 * float(np.median(ends)):
        warnings.append(Note(f"{ductile[k][1]} en yüksek yüke diğerlerinden çok daha düşük gerinimde ulaştı; ortalama "
                             "eğri orada bitiyor, sonrası tahmin. Deney hatalıysa Numuneler listesinden işaretini kaldır."))
    luders = [a for a in plastic if a.yld.upper_yield is not None and a.yld.luders_end_strain is not None]
    both = len(luders) == len(plastic)
    yld = YieldResult(rp02=st["rp02"][0], strain_at_rp02=st["rp02"][0] / E + 0.002,
                      upper_yield=float(np.mean([a.yld.upper_yield for a in luders])) if both else None,
                      lower_yield=float(np.mean([a.yld.lower_yield for a in luders])) if both else None)
    ep, sp, hard_sd = _mean_hardening(plastic)
    broke = [fracture_stress(a.curve.stress, a.props.idx_uts) for a in plastic if a.curve.end != "cut"]
    hollomon, ludwik, ext, table = harden(
        ep, sp, bool(luders), float(np.mean(broke)) if broke else None,
        float(np.mean([np.log1p(a.props.uniform_elongation) for a in plastic])), reduction_area, alpha, warnings)
    return Average(Analysis(**common, yld=yld, eps_p=ep, sigma_p=sp, hollomon=hollomon, ludwik=ludwik,
                            table=table, extrap=ext), st, uts_strain, eng_sd, hard_sd)
