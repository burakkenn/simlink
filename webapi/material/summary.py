"""Result summary as an Excel workbook: "Özet" (results, settings, notes) and, for several specimens, "Numuneler"."""
from __future__ import annotations

import io
import math
from dataclasses import dataclass, field
from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .i18n import t, tr

HEAD_FILL = PatternFill("solid", fgColor="E7F5F2")
SECTION_FILL = PatternFill("solid", fgColor="F1F3F5")
BOLD = Font(bold=True)
WARN = Font(color="C8741F")

# key in analysis_json()["results"], label, unit, factor from the stored value, number format
ROWS = [
    ("E", "E", "GPa", 1e-3, "0.0"),
    ("rp02", "Rp0,2", "MPa", 1, "0"),
    ("upper_yield", "ReH (üst akma dayanımı)", "MPa", 1, "0"),
    ("lower_yield", "ReL (alt akma dayanımı)", "MPa", 1, "0"),
    ("uts", "UTS", "MPa", 1, "0"),
    ("ag", "Üniform uzama", "%", 100, "0.0"),
    ("af", "Kopma uzaması", "%", 100, "0.0"),
    ("n", "Hollomon n", "–", 1, "0.000"),
]
OPTIONAL = {"upper_yield", "lower_yield"}  # only shown when the material has them


@dataclass
class Specimen:
    """One line of the "Numuneler" sheet."""
    name: str
    included: bool
    results: dict | None  # analysis_json()["results"]; None when it could not be calculated
    e_range: tuple[float, float] | None = None
    A0: float | None = None
    L0: float | None = None
    mode: str | None = None
    error: str | None = None


@dataclass
class Summary:
    title: str
    files: list[str]
    results: dict
    settings: list[tuple[str, object]]
    notes: list[str] = field(default_factory=list)
    sd: dict | None = None  # sample sd per result key (several specimens)
    e_range: tuple[float, float] | None = None
    r2: float | None = None
    specimens: list[Specimen] = field(default_factory=list)
    placed: bool = False  # E was not fitted in e_range: the range only places the line of the given slope
    lang: str = "tr"  # of the labels and notes; `settings` values arrive already translated


def _num(v, factor=1.0):
    if v is None:
        return None
    v = float(v) * factor
    return v if math.isfinite(v) else None


def _fmt_range(r) -> str:
    return "—" if not r else f"{r[0]:.0f} – {r[1]:.0f} MPa"


def _decimals(fmt: str | None) -> int | None:
    return None if not fmt else (len(fmt.split(".")[1]) if "." in fmt else 0)


def _shown(v, fmt):
    """A tiny negative is written as 0, so Excel never prints "-0,0"; a tiny positive value is kept."""
    d = _decimals(fmt)
    if isinstance(v, float) and d is not None and v <= 0 and round(v, d) == 0:
        return 0.0
    return v


def _pm_format(v, fmt):
    """Enough digits for a ± value that the result's own format would show as 0."""
    if not isinstance(v, float) or v <= 0 or round(v, _decimals(fmt)) != 0:
        return fmt
    return "0.000" if v >= 0.0005 else "0.0E+00"


def _put(ws, row, values, *, font=None, fill=None, fmt=None):
    for col, v in enumerate(values, start=1):
        c = ws.cell(row=row, column=col, value=_shown(v, fmt))
        if font:
            c.font = font
        if fill:
            c.fill = fill
        if fmt and isinstance(v, float):
            c.number_format = fmt


def _widths(ws, widths):
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


def summary_xlsx(s: Summary, now: datetime | None = None) -> bytes:
    w = s.lang
    wb = Workbook()
    ws = wb.active
    ws.title = t(w, "Özet")
    multi = len(s.specimens) > 1
    r = 1
    ws.cell(row=r, column=1, value=t(w, "{ad} — MaterialFit sonuç özeti", ad=s.title) if s.title else t(w, "MaterialFit sonuç özeti")).font = Font(bold=True, size=13)
    for c in range(1, 5):
        ws.cell(row=r, column=c).fill = HEAD_FILL
    r += 1
    _put(ws, r, [t(w, "Tarih"), (now or datetime.now()).strftime("%Y-%m-%d %H:%M" if w == "en" else "%d.%m.%Y %H:%M")]); r += 1
    files = s.files[0] if len(s.files) == 1 else t(w, "{n} dosya: {adlar}", n=len(s.files), adlar=", ".join(s.files))
    if multi:
        chosen = sum(p.included for p in s.specimens)
        used = sum(p.included and not p.error for p in s.specimens)
        files += " " + (t(w, "({n} numune ortalamada)", n=used) if used == chosen else
                        t(w, "({s} numune seçildi, {n} numune ortalamada)", s=chosen, n=used))
    _put(ws, r, [t(w, "Dosyalar"), files]); r += 2

    # one specimen: ± is how much E / Rp0.2 move when the E window shifts a little (if computed)
    unc = {} if multi else {k: s.results.get(f"{k}_unc") for k in ("E", "rp02")
                            if s.results.get(f"{k}_unc") is not None}
    _put(ws, r, [t(w, "Sonuç"), t(w, "Ortalama" if multi else "Değer"),
                 t(w, "± std. sapma") if multi else (t(w, "± duyarlılık") if unc else ""), t(w, "Birim")],
         font=BOLD, fill=SECTION_FILL); r += 1
    for key, label, unit, factor, fmt in ROWS:
        v = _num(s.results.get(key), factor)
        if key in OPTIONAL and v is None:
            continue
        if multi:
            sd = _num((s.sd or {}).get(key), factor)
            pm = sd if sd is not None else "—"
        else:
            pm = _num(unc[key], factor) if key in unc else None
        _put(ws, r, [t(w, label), v if v is not None else "—", pm, unit], fmt=fmt)
        ws.cell(row=r, column=3).number_format = _pm_format(pm, fmt) if isinstance(pm, float) else "General"
        r += 1
    if multi:
        _put(ws, r, [t(w, "E doğrusunun aralığı / R²" if s.placed else "E hesap aralığı / R² (E)"), t(w, "her numunede ayrı: Numuneler sayfasında")]); r += 1
    else:
        _put(ws, r, [t(w, "E doğrusunu konumlandırma aralığı" if s.placed else "E hesap aralığı"), _fmt_range(s.e_range)]); r += 1
        _put(ws, r, [t(w, "R² (sabit eğimli doğru)") if s.placed else "R² (E)", _num(s.r2) if s.r2 is not None else "—"], fmt="0.0000"); r += 1
    if unc:
        ws.cell(row=r, column=1, value=t(w, "± duyarlılık: E hesap aralığı biraz kaydırılınca sonucun oynama payı; güven aralığı değildir.")); r += 1
    r += 1

    _put(ws, r, [t(w, "Ayarlar")], font=BOLD, fill=SECTION_FILL)
    for c in range(2, 5):
        ws.cell(row=r, column=c).fill = SECTION_FILL
    r += 1
    for label, value in s.settings:
        _put(ws, r, [t(w, label), value]); r += 1
    r += 1

    _put(ws, r, [t(w, "Uyarılar ve notlar")], font=BOLD, fill=SECTION_FILL)
    for c in range(2, 5):
        ws.cell(row=r, column=c).fill = SECTION_FILL
    r += 1
    for text in s.notes or ["—"]:
        cell = ws.cell(row=r, column=1, value=tr(w, text))
        if s.notes:
            cell.font = WARN
        r += 1
    _widths(ws, [36, 18, 14, 10])
    for row in ws.iter_rows(min_col=2, max_col=3):
        for c in row:
            if isinstance(c.value, float):
                c.alignment = Alignment(horizontal="right")

    if multi:
        _specimen_sheet(wb.create_sheet(t(w, "Numuneler")), s.specimens, w, s.placed)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _specimen_sheet(ws, specimens: list[Specimen], w: str, placed: bool = False):
    with_a0 = any(p.A0 is not None for p in specimens)
    modes = len({p.mode for p in specimens if p.mode}) > 1
    head = [t(w, "Numune"), "E (GPa)", t(w, "R² (sabit eğimli doğru)") if placed else "R² (E)",
            t(w, "E doğrusunu konumlandırma aralığı (MPa)" if placed else "E hesap aralığı (MPa)"), t(w, "Rp0,2 (MPa)"), "UTS (MPa)",
            t(w, "Üniform uzama (%)"), t(w, "Kopma uzaması (%)"), "Hollomon n"]
    if with_a0:
        head += ["A₀ (mm²)", "L₀ (mm)"]
    if modes:
        head.append(t(w, "Veri türü"))
    head.append(t(w, "Ortalamada"))
    _put(ws, 1, head, font=BOLD, fill=SECTION_FILL)
    for i, p in enumerate(specimens, start=2):
        res = p.results or {}
        row = [p.name,
               _num(res.get("E"), 1e-3), _num(res.get("r2")),
               "—" if not p.e_range else f"{p.e_range[0]:.0f} – {p.e_range[1]:.0f}",
               _num(res.get("rp02")), _num(res.get("uts")),
               _num(res.get("ag"), 100), _num(res.get("af"), 100), _num(res.get("n"))]
        row = [("—" if v is None else v) for v in row]
        if with_a0:
            row += ["—" if v is None else float(v) for v in (p.A0, p.L0)]
        if modes:
            row.append(t(w, p.mode) if p.mode else "—")
        row.append(t(w, "hesaplanamadı" if p.error else "evet" if p.included else "hayır"))
        _put(ws, i, row)
        for col, fmt in zip(range(2, 10), ["0.0", "0.0000", None, "0", "0", "0.0", "0.0", "0.000"]):
            cell = ws.cell(row=i, column=col)
            if fmt and isinstance(cell.value, float):
                cell.value = _shown(cell.value, fmt)
                cell.number_format = fmt
    _widths(ws, [24, *(max(11, len(h) + 2) for h in head[1:])])  # headings differ in length by language
