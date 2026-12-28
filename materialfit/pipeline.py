"""One-call analysis: engineering curve -> all results. Used by the Malzeme step."""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

from materialfit.ansys_export import COLS, multilinear_table
from materialfit.elastic import (ElasticResult, YieldResult, auto_elastic_range, sensitivity,
                                 fit_modulus, fixed_modulus, offset_yield)
from materialfit.extrapolate import alpha_for_point, extend, fracture_point, fracture_stress
from materialfit.hardening import FitError, FitResult, fit_hollomon, fit_ludwik, fit_swift, fit_voce
from materialfit.io import CurveData
from materialfit.notes import InputError, Note, dec
from materialfit.tensile import TensileProps, plastic_true, open_ended, tensile_props, true_curve


@dataclass
class Extrapolation:
    swift: FitResult
    voce: FitResult
    alpha: float
    alpha_source: str  # "Z" | "varsayılan" | "kullanıcı"
    eps_end: float
    sig_end: float
    fracture: tuple[float, float] | None
    eps_max: float
    eps: np.ndarray
    sigma: np.ndarray
    alpha_status: str = "ok"  # with Z: "ok" | "clipped" | "undetermined" (0.50 used)


@dataclass
class Analysis:
    curve: CurveData
    elastic: ElasticResult
    yld: YieldResult | None  # None: brittle, fractured before the 0.2 % offset
    props: TensileProps
    true_strain: np.ndarray
    true_stress: np.ndarray
    eps_p: np.ndarray
    sigma_p: np.ndarray
    hollomon: FitResult | None
    ludwik: FitResult | None
    table: pd.DataFrame
    nu: float
    warnings: list[Note]
    extrap: Extrapolation | None = None
    E_measured: float | None = None  # only when E was fixed: the slope the data itself gives
    e_source: str = "fit"  # "fit" | "unload" (unloading slopes) | "fixed" (typed in)
    compliance: bool = False  # machine stretch was taken out of the strain
    open_end: bool = False  # the load never clearly fell (tensile.open_ended)
    unc: tuple[float, float | None] | None = None  # (± E, ± Rp0.2) from shifting the E window; None: E not fitted


OPEN_END = ("Yük kaydın sonuna kadar belirgin biçimde düşmüyor: UTS ve kopma doğrulanamadı. Gösterilen UTS kayıttaki en "
            "yüksek gerilmedir; gerçek UTS ve uzamalar daha büyük olabilir.")
MIN_POINTS = 20
# Measured E below this share of the typed-in E is taken as machine stretch (corrected); above it, as a
# curve that bends from the start (not corrected). S355 crosshead: 7 vs 199 GPa; Cu extensometer: 86 vs 104.
COMPLIANCE_RATIO = 0.5
E_FIXED_MIN, E_FIXED_MAX = 1_000.0, 1_000_000.0  # MPa: 1 GPa (soft polymers) to 1000 GPa (diamond-like)


def check_E_fixed(E_fixed: float | None) -> None:
    if E_fixed is not None and not E_FIXED_MIN <= E_fixed <= E_FIXED_MAX:
        raise InputError(f"Sabit E {E_FIXED_MIN / 1000:.0f} ile {E_FIXED_MAX / 1000:.0f} GPa arasında olmalı "
                         "(boş bırakırsan ölçülür).", "E_fixed")


def check_points(curve: CurveData) -> None:
    """Raise a readable error for curves too short to analyse."""
    if len(curve.stress) < MIN_POINTS:
        raise InputError(f"Çok az veri noktası ({len(curve.stress)}); analiz için en az {MIN_POINTS} "
                         "nokta gerekli. Sütun seçimini kontrol et.", "columns")


def _reason(exc: Exception) -> str:
    """Our own message, or a plain sentence instead of SciPy's English one."""
    return str(exc) if isinstance(exc, FitError) else "Eğri uydurma hesabı sonuç vermedi."


def _extrapolate(eng_f, eps_u, ep, sp, fe, fs, reduction_area, alpha, warnings):
    try:
        sw, vo = fit_swift(fe, fs), fit_voce(fe, fs)
    except (ValueError, RuntimeError) as exc:
        warnings.append(Note(f"Eğri UTS sonrasına uzatılamadı: {_reason(exc)}", area="uzatma"))
        return None
    eps_end, sig_end = float(ep[-1]), float(sp[-1])
    frac, status = None, "ok"
    if reduction_area is not None and eng_f is None:
        warnings.append(Note("Z kullanılmadı: kayıt kopmadan önce kesildiği için kopma kuvveti bilinmiyor. 'Devam sütunu' "
                             "seçersen kullanılabilir.", area="uzatma"))
    elif reduction_area is not None:
        frac = fracture_point(reduction_area, eng_f, eps_u)
        if frac is None or frac[0] <= eps_end:
            frac = None
            warnings.append(Note("Z kullanılmadı: kopmadaki gerçek gerinim, gerçek üniform gerinimden büyük olmalı "
                                 "(Z %0 ile %100 arasında ve yeterince büyük olmalı).", area="uzatma"))
    if frac is not None and frac[1] < sig_end:
        warnings.append(Note(f"Z'den bulunan, Bridgman düzeltmeli kopma gerilmesi ({frac[1]:.0f} MPa) UTS'deki gerçek "
                             f"gerilmeden ({sig_end:.0f} MPa) düşük; Z değerini veya kopma verisini kontrol et.",
                             area="uzatma"))
    if frac is not None:
        a, status = alpha_for_point(eps_end, sig_end, sw, vo, *frac)
        source = "Z"
        if status == "undetermined":
            warnings.append(Note("α belirlenemedi: Swift ve Voce'nin kopma noktasına kadar öngördüğü gerilme "
                                 "artışları ayırt edilemiyor; α = 0,50 kullanıldı.", area="uzatma"))
        elif status == "clipped":
            warnings.append(Note(f"Kopma noktası Swift–Voce aralığının dışında; α = {dec(a, '.2f')} ile sınırlandı.",
                                 area="uzatma"))
    elif alpha is not None:
        a, source = float(min(max(alpha, 0.0), 1.0)), "kullanıcı"
    else:
        a, source = 0.5, "varsayılan"
    if source == "Z":
        warnings.append(Note("Kopma noktası Z'den Bridgman düzeltmesiyle bulundu. Bu düzeltme yuvarlak "
                             "numune için geliştirildi; yassı numunede sonuç yaklaşıktır.", "bilgi", area="uzatma"))
    if source != "Z":
        kind = "ortalaması" if source == "varsayılan" else "karışımı"
        warnings.append(Note(f"UTS sonrası kısım tahmindir (Swift–Voce {kind}, α = {dec(a, '.2f')}). Kesit daralması Z "
                             "ölçüldüyse girerek tahmini bu ölçüme dayandırabilirsin.", area="uzatma"))
    eps_max = max(1.0, frac[0] if frac else 0.0)
    if frac is not None and frac[0] < eps_max:
        warnings.append(Note("Tablo, Z'den tahmin edilen kopma noktasından sonra da εp = 1,0'a kadar sürer; pekleşme "
                             "verisi kopma ölçütü içermez.", "bilgi", area="uzatma"))
    grid = np.geomspace(eps_end * 1.15, eps_max, 10) if eps_end * 1.15 < eps_max else np.array([])
    if frac is not None:  # put the fracture point itself in the table
        grid = np.unique(np.append(grid[np.abs(grid - frac[0]) > 1e-3 * frac[0]], frac[0]))
    return Extrapolation(swift=sw, voce=vo, alpha=a, alpha_source=source, alpha_status=status, eps_end=eps_end,
                         sig_end=sig_end, fracture=frac, eps_max=eps_max, eps=grid,
                         sigma=extend(eps_end, sig_end, sw, vo, a, grid))


def harden(ep, sp, luders: bool, eng_f: float | None, eps_u: float, reduction_area, alpha, warnings):
    """Hardening fits, past-UTS extension and ANSYS table for one (measured or averaged) curve.

    eng_f: engineering stress at fracture, None when the record was cut before it; eps_u: true uniform strain
    (both only used with Z).
    """
    # hardening fits use only the work-hardening branch (Lüders plateau excluded)
    fe, fs = (ep[2:], sp[2:]) if luders else (ep, sp)
    fits = {}
    for name, fn in (("hollomon", fit_hollomon), ("ludwik", fit_ludwik)):
        try:
            fits[name] = fn(fe, fs)
        except (ValueError, RuntimeError) as exc:
            fits[name] = None
            warnings.append(Note(f"{name.capitalize()} modeli eğriye uydurulamadı: {_reason(exc)}"))
    ext = _extrapolate(eng_f, eps_u, ep, sp, fe, fs, reduction_area, alpha, warnings)
    extra = (ext.eps, ext.sigma) if ext is not None else None
    return fits["hollomon"], fits["ludwik"], ext, multilinear_table(ep, sp, extra=extra)


def analyze(curve: CurveData, stress_range: tuple[float, float] | None = None,
            nu: float = 0.3, reduction_area: float | None = None,
            alpha: float | None = None, E_fixed: float | None = None) -> Analysis:
    """reduction_area: Z as a fraction (0..1); alpha: user blend weight, ignored if Z is valid.

    E_fixed (MPa): E typed in by the user; it replaces the measured slope everywhere
    (Rp0.2, plastic strain, ANSYS table). The measured E is kept in `E_measured` for comparison.
    """
    if not 0.0 <= nu < 0.5:
        raise InputError("Poisson oranı 0 ile 0,5 arasında olmalı (0,5 dahil değil).", "nu")
    check_E_fixed(E_fixed)
    s, t = curve.strain, curve.stress
    check_points(curve)
    fitted = not (stress_range is None and curve.unload_E) and E_fixed is None
    if stress_range is None and curve.unload_E:
        el = fixed_modulus(s, t, curve.unload_E)
    else:
        el = fit_modulus(s, t, stress_range if stress_range is not None else auto_elastic_range(s, t))
    if E_fixed is None and not el.E > 0:
        raise InputError("Seçilen aralıkta gerilme uzamayla artmıyor; E hesaplanamadı. E hesap aralığını değiştir.", "range")
    unc = sensitivity(s, t, el) if fitted else None
    E_measured, compliance = None, False
    if E_fixed is not None:
        E_measured = el.E
        gap = (E_measured - E_fixed) / E_fixed * 100
        note = (f"E = {dec(E_fixed / 1000, '.1f')} GPa elle girildi ve bütün hesaplarda kullanıldı. "
                f"Veriden ölçülen E {dec(E_measured / 1000, '.1f')} GPa (fark %{gap:+.0f}).")
        if 0 < E_measured < COMPLIANCE_RATIO * E_fixed:
            # Far too soft: the strain holds the machine's own stretch (crosshead data). That part
            # grows with the load, so it is taken out: strain − σ·(1/E_measured − 1/E_fixed).
            # A curve that is only bent at the start (E a bit low) must NOT get this: it would
            # move every plastic point and overstate Rp0.2.
            stitch = curve.stitch_strain
            at = None if stitch is None else int(np.argmin(np.abs(s - stitch)))
            curve = replace(curve, strain=s - t * (1 / E_measured - 1 / E_fixed))
            if at is not None:  # the transition mark moves with its point
                curve.stitch_strain = float(curve.strain[at])
            s = curve.strain
            compliance = True
        el = fixed_modulus(s, t, E_fixed, stress_range, note=note, note_area="E_sabit")
        if compliance:
            el.warnings.append(Note(
                "Ölçülen E girilenin yarısından az: gerinimin makine ve çenelerin esnemesini de içerdiği varsayıldı ve bu "
                "elastik pay çıkarıldı (makine esnekliği düzeltmesi). Grafik düzeltilmiş veriyi gösteriyor.", "bilgi"))
    props = tensile_props(s, t, el)
    open_end = open_ended(t, props.idx_uts, curve.end)
    unit_notes = [Note(OPEN_END)] if open_end else []
    extra = dict(E_measured=E_measured, compliance=compliance, open_end=open_end, e_source=(
        "fixed" if E_fixed is not None else "unload" if stress_range is None and curve.unload_E else "fit"))
    read = el.E if E_measured is None else E_measured  # a typed-in E hides nothing, and a typed-in polymer is no mistake
    if (curve.strain_guess == "oran" and read < 5_000 and 10_000 <= 100 * read <= 500_000
            and (E_fixed is None or E_fixed >= 10_000)):
        unit_notes.append(Note(f"E çok düşük ({dec(read / 1000, '.2g')} GPa) çıktı: gerinim yüzde olabilir. "
                               "Sütun adına (%) yazarsan doğru okunur."))
    eps0 = -el.intercept / el.E  # toe offset; true values use toe-free strain
    ts, tt = true_curve(s, t, props.idx_uts, eps0)
    try:
        yld = offset_yield(s, t, el)
    except ValueError:
        warnings = list(curve.warnings) + unit_notes + list(el.warnings) + [
            Note("Rp0,2 bu kayıttan belirlenemedi: eğri %0,2 offset doğrusunu kesmiyor (gevrek kopma ya da erken biten "
                 "kayıt olabilir). Plastisite tablosu oluşturulmadı; ANSYS için yalnızca E ve ν var.")]
        return Analysis(curve=curve, elastic=el, yld=None, props=props, true_strain=ts,
                        true_stress=tt, eps_p=np.array([]), sigma_p=np.array([]), hollomon=None,
                        ludwik=None, table=pd.DataFrame(columns=COLS + ["Kaynak"]), nu=nu,
                        warnings=warnings, extrap=None, **extra,
                        unc=None if unc is None else (unc[0], None))
    luders = None
    if yld.upper_yield is not None and yld.luders_end_strain is not None:
        luders = (yld.lower_yield, yld.luders_end_strain - eps0)
    ep, sp = plastic_true(ts, tt, el.E, yld.rp02, 0.0, luders=luders)
    warnings = list(curve.warnings) + unit_notes + list(el.warnings)
    hollomon, ludwik, ext, table = harden(
        ep, sp, luders is not None, None if curve.end == "cut" else fracture_stress(curve.stress, props.idx_uts),
        float(np.log1p(props.uniform_elongation)), reduction_area, alpha, warnings)
    return Analysis(curve=curve, elastic=el, yld=yld, props=props,
                    true_strain=ts, true_stress=tt, eps_p=ep, sigma_p=sp,
                    hollomon=hollomon, ludwik=ludwik, table=table, nu=nu,
                    warnings=warnings, extrap=ext, unc=unc, **extra)
