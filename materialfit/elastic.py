"""Elastic modulus, 0.2 % offset yield and yield-point (Lüders) detection."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import nnls
from scipy.special import stdtrit

from materialfit.notes import InputError, Note, dec

E_MIN, E_MAX = 40_000.0, 450_000.0  # MPa — outside this E is suspicious
# Too-low E almost always means the strain came from the machine's own travel (crosshead), which also
# stretches the machine and grips. The plastic part is still usable once the right E is given.
LOW_E = ("E çok düşük çıktı ({E:.0f} GPa). Uzama büyük ihtimalle traversin (makinenin hareketli başlığı) yer "
         "değiştirmesinden ölçülmüş; makine ve çeneler de esnediği için eğim düşük görünür. Malzemenin E'sini "
         "biliyorsan (el kitabı, ekstensometreli bir test ya da modal test) 'E hesap aralığı' satırındaki 'E sabit' kutusuna yaz; "
         "Rp0,2 ve ANSYS tablosu bu E ile hesaplanır. Ölçülen E girilenin yarısından azsa makinenin ve "
         "çenelerin esnemesi de uzamadan çıkarılır. Uzamalar yine de ekstensometre kadar kesin olmaz. Malzemenin E'si gerçekten "
         "bu kadar düşükse (ör. polimer) bu uyarıyı yok sayabilirsin.")
OUT_OF_RANGE = ("E beklenen aralığın dışında ({E:.0f} GPa; metallerde yaklaşık 40–450 GPa). Olası nedenler: hatalı "
                "gerinim ölçümü, yanlış birim, A₀ veya L₀ ya da uygun olmayan E hesap aralığı.")


@dataclass
class ElasticResult:
    E: float
    intercept: float
    r2: float
    stress_range: tuple[float, float]
    warnings: list[Note] = field(default_factory=list)


@dataclass
class YieldResult:
    rp02: float
    strain_at_rp02: float
    upper_yield: float | None
    lower_yield: float | None
    luders_end_strain: float | None = None  # engineering strain where the plateau ends


def _linfit(x, y):
    slope, icpt = np.polyfit(x, y, 1)
    pred = slope * x + icpt
    ss_res = float(np.sum((y - pred) ** 2))
    ss_tot = float(np.sum((y - y.mean()) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0
    return float(slope), float(icpt), r2


def _rising_part(stress, hi: float = 0.0):
    """Indices of the initial loading branch: up to the first point >= 60 % of max, or >= hi for a window that ends higher."""
    above = np.nonzero(stress >= max(0.6 * stress.max(), min(hi, stress.max())))[0]
    end = int(above[0]) + 1 if len(above) else len(stress)
    return np.arange(end)


def _straightest(s, t, starts, width):
    """The steepest of the straightest windows start..start+width with at least 8 points, or None."""
    cands = []
    for lo in starts:
        m = (t >= lo) & (t <= lo + width)
        if m.sum() >= 8:
            slope, _, r2 = _linfit(s[m], t[m])
            cands.append((slope, r2, lo))
    if not cands:
        return None
    best = max(c[1] for c in cands)
    lo = max((c for c in cands if c[1] >= best - 0.005), key=lambda c: c[0])[2]
    return (float(lo), float(lo + width))


def _window_search(s, t, ref):
    """Best straight window lo..lo+0.2·ref for lo in 0.10..0.40·ref, or None."""
    return _straightest(s, t, np.arange(0.10, 0.40 + 1e-9, 0.02) * ref, 0.2 * ref)


def _rp_estimate(s, t, rng):
    """0.2 % offset stress with the line fitted in rng; None if it can't be found.

    The line is fitted on the first loading only: the drop at fracture passes through the same
    stresses at large strain and would tilt it.
    """
    idx = _rising_part(t, rng[1])
    m = (t[idx] >= rng[0]) & (t[idx] <= rng[1])
    if m.sum() < 2:
        return None
    E, icpt, _ = _linfit(s[idx][m], t[idx][m])
    if E <= 0:
        return None
    neg = np.nonzero(t - (E * (s - 0.002) + icpt) < 0)[0]
    if not len(neg) or neg[0] == 0 or t[neg].max() < 0.5 * t.max():  # as offset_yield: a brittle fracture is no yielding
        return None
    return float(t[neg[0]])


def auto_elastic_range(strain, stress) -> tuple[float, float]:
    """Stress window for the E fit.

    First as a fraction of the peak; when that window reaches up to the yield (materials whose
    Rp0.2 is far below the UTS, e.g. annealed copper), it is searched again as a fraction of the
    estimated Rp0.2, so the fit never runs into plasticity.
    """
    strain, stress = np.asarray(strain, float), np.asarray(stress, float)
    smax = float(stress.max())
    idx = _rising_part(stress)
    s, t = strain[idx], stress[idx]
    ref = smax
    rng = _window_search(s, t, ref) or _sparse_window(s, t, 0.7 * smax) or (0.1 * smax, 0.3 * smax)
    for _ in range(6):
        rp = _rp_estimate(strain, stress, rng)
        if rp is not None and rng[1] <= 0.75 * rp:
            break
        if rp is not None and rp < ref:
            nxt = rp
        else:
            # no offset crossing: if a lower window is much steeper, this one sat on the plastic slope
            lower = _window_search(s, t, 0.5 * ref)
            if lower is None or _slope(s, t, lower) < 1.5 * _slope(s, t, rng):
                break
            nxt = 0.5 * ref
        new = _window_search(s, t, nxt)
        if new is None or new == rng:
            break
        rng, ref = new, nxt
    return _least_error(strain, stress, _rp_window(strain, stress, rng))


RP_LO = (0.10, 0.40)  # window start, as a fraction of Rp0.2 (ISO 6892-1 Annex G: about 10–40 %)
RP_WIDTH = 0.30
SPARSE = (0.20, 0.70)


def _rp_window(strain, stress, rng):
    """Final E window placed by the estimated Rp0.2: the straightest 0.3·Rp wide window starting at
    10–40 % of Rp. Alloys whose curve bends from the start (cast copper) need it low; the window
    found from the peak stress alone can sit where the curve is already bending."""
    for _ in range(4):
        rp = _rp_estimate(strain, stress, rng)
        if rp is None:
            break
        k = _rising_part(stress, (RP_LO[1] + RP_WIDTH) * rp)
        s, t = strain[k], stress[k]
        new = _straightest(s, t, np.arange(RP_LO[0], RP_LO[1] + 1e-9, 0.025) * rp, RP_WIDTH * rp)
        if new is None:  # a record with few points in its straight part
            new = _sparse_window(s, t, rp)
        if new is None or new == rng:
            break
        rng = new
    return rng


def _sparse_window(s, t, rp):
    """Few points before yield: all of them between SPARSE of Rp0.2, above the slack start and below the first yielding."""
    lo, hi = SPARSE[0] * rp, SPARSE[1] * rp
    return (float(lo), float(hi)) if ((t >= lo) & (t <= hi)).sum() >= 3 else None


SCATTER = 0.005  # share of E that the scatter of the points alone may cost before another window is looked for
SLACK = (0.02, 0.04, 0.07, 0.11)  # stress over which the grips settle, as a share of Rp0.2
BEND = (4, 6, 9, 14, 22, 40)  # how suddenly the curve bends at the yield
WAVES = 2.0  # times the point-to-point scatter: a record further off that description moves in a way it does not know


def _noise(v) -> float:
    """Standard deviation of the point-to-point scatter, from third differences: a smooth curve has next to none."""
    return float(np.median(np.abs(np.diff(v, 3))) / 0.6745 / np.sqrt(20)) if len(v) >= 8 else 0.0


def _least_error(strain, stress, rng):
    """A record whose points scatter: the window with the least error to be expected, or `rng`.

    Which window looks straightest is chance then. The whole start of the curve is described instead by
    strain = c + t/E − slack·exp(−t/s0) + p·(t/Rp)^n; it says for every window how much slack and yielding tilt its
    line, and how much the scatter does. Records with little scatter, and those that wander off that
    description, keep `rng`: slow waves in a real strain signal are nothing this can tell from a bend (validation/material).
    """
    k = _rising_part(stress, rng[1])
    s, t = strain[k], stress[k]
    m = (t >= rng[0]) & (t <= rng[1])
    e = _slope(s, t, rng)
    rp = _rp_estimate(strain, stress, rng)
    if m.sum() < 3 or e <= 0 or rp is None:
        return rng
    ns, nt = _noise(s), _noise(t)
    if np.hypot(ns, nt / e) <= SCATTER * np.sqrt(np.sum((s[m] - s[m].mean()) ** 2)):
        return rng
    end = int(np.argmax(stress >= min(rp, 0.98 * stress.max()))) + 1
    s, x = strain[:end], stress[:end] / rp
    s, x = s[x <= 0.95], np.maximum(x[x <= 0.95], 0)
    if len(x) < 8:
        return rng
    best = None
    for s0 in SLACK:
        for n in BEND:
            A, sd = np.stack([np.ones_like(x), -np.ones_like(x), x, -np.exp(-x / s0), x ** n], 1), np.ones_like(x)
            for _ in range(2):  # the scatter of the stress counts for more where the curve is flat
                c = nnls(A / sd[:, None], s / sd)[0]
                sd = np.sqrt(ns ** 2 + ((c[2] + c[3] / s0 * np.exp(-x / s0) + c[4] * n * x ** (n - 1)) * nt / rp) ** 2)
            miss = float(np.sum(((A @ c - s) / sd) ** 2) + 2 * np.log(sd).sum())
            if c[2] > 0 and (best is None or miss < best[0]):
                best = miss, c[2], A[:, 3] * c[3] + A[:, 4] * c[4], sd, float(np.sqrt(np.mean(((A @ c - s) / sd) ** 2)))
    if best is None or best[4] > WAVES:
        return rng
    _, slope, bent, sd, _ = best
    least = None
    for lo in np.arange(0.10, 0.60, 0.05):
        for hi in np.arange(lo + 0.15, 0.91, 0.05):
            m = (x >= lo) & (x <= hi)
            if m.sum() < 4:
                continue
            d = x[m] - x[m].mean()
            tilt, spread = d @ bent[m], np.sqrt(d ** 2 @ sd[m] ** 2)
            error = np.hypot(2 * tilt, spread) / (d @ d) / slope  # twice: the description of the curve is itself not exact
            if least is None or error < least[0]:
                least = error, lo * rp, hi * rp
    return rng if least is None else (float(least[1]), float(least[2]))


def _slope(s, t, rng):
    m = (t >= rng[0]) & (t <= rng[1])
    return _linfit(s[m], t[m])[0] if m.sum() >= 2 else 0.0


def fit_modulus(strain, stress, stress_range) -> ElasticResult:
    strain, stress = np.asarray(strain, float), np.asarray(stress, float)
    lo, hi = stress_range
    idx = _rising_part(stress, hi)
    s, t = strain[idx], stress[idx]
    m = (t >= lo) & (t <= hi)
    if m.sum() < 2:
        raise InputError("Seçilen aralıkta yeterli veri noktası yok.", "range")
    E, icpt, r2 = _linfit(s[m], t[m])
    warnings = []
    if E < E_MIN:
        warnings.append(Note(LOW_E.format(E=E / 1000)))
    elif E > E_MAX:
        warnings.append(Note(OUT_OF_RANGE.format(E=E / 1000)))
    return ElasticResult(E=E, intercept=icpt, r2=r2,
                         stress_range=(float(lo), float(hi)), warnings=warnings)


CLASS = 0.01  # ISO 9513, class 1
SHIFT = 0.15  # the E window's ends are moved by this share of its width to test the result


def sensitivity(strain, stress, el: ElasticResult) -> tuple[float, float | None] | None:
    """(± E, ± Rp0.2): how much the results move when the E window is shifted a little; for E at least the 95 %
    confidence of the line itself, which counts when so few points lie in the window that shifting it changes nothing.

    Both ends of the window are moved by ±SHIFT of its width, one at a time and together; the
    answer is half the spread of E and Rp0.2 over those windows (the window itself included).
    The share an extensometer of class 1 may be off by itself is added to ± E. What it measured wrong beyond that is in
    no point of the record and not in the ± either. None when no shifted window has enough points. ± Rp0.2 is None when no window reaches yield.
    """
    lo, hi = el.stress_range
    d = SHIFT * (hi - lo)
    Es, rps = [el.E], []
    try:
        rps.append(offset_yield(strain, stress, el).rp02)
    except ValueError:
        pass
    for a, b in ((lo - d, hi), (lo + d, hi), (lo, hi - d), (lo, hi + d), (lo - d, hi - d), (lo + d, hi + d)):
        if a < 0 or b <= a:
            continue
        try:
            v = fit_modulus(strain, stress, (a, b))
        except InputError:
            continue
        if v.E <= 0:
            continue
        Es.append(v.E)
        try:
            rps.append(offset_yield(strain, stress, v).rp02)
        except ValueError:
            pass
    if len(Es) < 3:
        return None
    half = lambda xs: (max(xs) - min(xs)) / 2  # noqa: E731
    return max(half(Es), _confidence(np.asarray(strain, float), np.asarray(stress, float), el)) + CLASS * el.E, (half(rps) if len(rps) >= 3 else None)


def _confidence(strain, stress, el: ElasticResult) -> float:
    """Half the 95 % confidence interval of the slope, from the scatter of the points around the line."""
    idx = _rising_part(stress, el.stress_range[1])
    s, t = strain[idx], stress[idx]
    m = (t >= el.stress_range[0]) & (t <= el.stress_range[1])
    n = int(m.sum())
    if n < 3:
        return 0.0
    left = t[m] - (el.E * s[m] + el.intercept)
    return float(stdtrit(n - 2, 0.975) * np.sqrt(left @ left / (n - 2) / np.sum((s[m] - s[m].mean()) ** 2)))


def _steepest_window(s, t):
    """Stress window (width 10 % of the peak) where the loading curve is steepest, or None."""
    smax = float(t.max())
    best = None
    for lo in np.arange(0.0, 0.5 + 1e-9, 0.02) * smax:
        m = (t >= lo) & (t <= lo + 0.1 * smax)
        if m.sum() < 8:
            continue
        slope = _linfit(s[m], t[m])[0]
        if best is None or slope > best[0]:
            best = (slope, float(lo), float(lo + 0.1 * smax))
    return None if best is None else best[1:]


def fixed_modulus(strain, stress, E: float, stress_range: tuple[float, float] | None = None,
                  note: str | None = None, note_area: str = "genel") -> ElasticResult:
    """E known from elsewhere (unloading loops, or typed in by the user): only place the line.

    The line goes through the steepest part of the first loading (or through stress_range when
    given), so a slack toe at the start shifts it the same way a fitted line would.
    """
    strain, stress = np.asarray(strain, float), np.asarray(stress, float)
    idx = _rising_part(stress, stress_range[1] if stress_range else 0.0)
    s, t = strain[idx], stress[idx]
    rng = stress_range or _steepest_window(s, t) or (0.0, 0.1 * float(t.max()))
    m = (t >= rng[0]) & (t <= rng[1])
    icpt = float(np.median(t[m] - E * s[m])) if m.any() else 0.0
    res = t[m] - (E * s[m] + icpt)
    ss = float(np.sum((t[m] - t[m].mean()) ** 2)) if m.any() else 0.0
    r2 = 1.0 - float(np.sum(res ** 2)) / ss if ss > 0 else 0.0
    warnings = [Note(note or (f"E = {E / 1000:.0f} GPa boşaltma eğimlerinden alındı (ilk yüklemedeki eğim yerine). "
                              "E hesap aralığını elle seçersen ilk yüklemeden hesaplanır."), "bilgi", note_area)]
    if not (E_MIN <= E <= E_MAX):
        warnings.append(Note(OUT_OF_RANGE.format(E=E / 1000) if note is None else
                             f"Girilen E ({dec(E / 1000, '.1f')} GPa) metaller için alışılmış aralığın (yaklaşık "
                             "40–450 GPa) dışında; değeri ve birimini (GPa) kontrol et."))
    return ElasticResult(E=float(E), intercept=icpt, r2=r2, stress_range=rng, warnings=warnings)


def _median5(x):
    pad = np.pad(x, 2, mode="edge")
    return np.median(np.lib.stride_tricks.sliding_window_view(pad, 5), axis=1)


def _luders(strain, stress, max_drop_strain=None, rp: float = 0.0):
    """Upper/lower yield and plateau-end strain, or (None, None, None).

    max_drop_strain: a yield drop must start before this strain (a dip later on, e.g. the
    test paused to take the extensometer off, is not an upper yield point).
    rp: Rp0.2; a dip well below it (the grips slip, the machine pauses) is no yielding either.
    """
    none = (None, None, None)
    region = strain < 0.05
    i_uts = int(np.argmax(stress))
    n = min(int(region.sum()), i_uts + 1)
    if n < 10:
        return none
    s = _median5(stress[:n])
    run_max = np.maximum.accumulate(s)
    # a yield drop only counts once the curve is well above toe/noise level
    drop = np.nonzero((s < 0.98 * run_max) & (run_max > max(0.3 * stress.max(), 0.9 * rp)))[0]
    if not len(drop):
        return none
    j = int(drop[0])
    if max_drop_strain is not None and strain[j] > max_drop_strain:
        return none
    upper = float(np.max(stress[:j + 1]))
    # plateau = after the drop transient, until hardening rises clearly above it
    tail = s[j:]
    lo_guess = float(np.min(tail[: max(len(tail) // 2, 1)]))
    mid = lo_guess + 0.5 * (upper - lo_guess)
    below = np.nonzero(tail <= mid)[0]
    if not len(below):
        return none
    k0 = j + int(below[0])
    above = np.nonzero(s[k0:] > mid)[0]
    end = k0 + int(above[0]) if len(above) else n
    lower = float(np.min(s[k0:end]))
    # plateau end = last point still near the lower yield before hardening resumes
    near = np.nonzero(s[k0:end] <= lower + 0.1 * (upper - lower))[0]
    last = k0 + int(near[-1]) if len(near) else end - 1
    return upper, lower, float(strain[last])


def offset_yield(strain, stress, elastic: ElasticResult, offset: float = 0.002) -> YieldResult:
    strain, stress = np.asarray(strain, float), np.asarray(stress, float)
    d = stress - (elastic.E * (strain - offset) + elastic.intercept)
    neg = np.nonzero(d < 0)[0]
    # crossed only by the falling load of a brittle fracture: that is no yielding
    if not len(neg) or neg[0] == 0 or stress[neg].max() < 0.5 * stress.max():
        raise ValueError("%0,2 offset doğrusu eğriyi kesmiyor.")
    i = int(neg[0])
    t = d[i - 1] / (d[i - 1] - d[i])
    rp = float(stress[i - 1] + t * (stress[i] - stress[i - 1]))
    ep = float(strain[i - 1] + t * (strain[i] - strain[i - 1]))
    upper, lower, end = _luders(strain, stress, max_drop_strain=ep + 0.01, rp=rp)
    return YieldResult(rp02=rp, strain_at_rp02=ep, upper_yield=upper, lower_yield=lower,
                       luders_end_strain=end)
