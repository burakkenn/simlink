"""Specimen size (A0, L0) from the information machines write above the data.

Recognised: key–value lines ("Probenquerschnitt  mm²  19,695", "Diameter: 6 mm",
"Gauge length = 30 mm") and size tables with one row per specimen (Shimadzu:
Name / Thickness / Width / Gauge_Length).
"""
from __future__ import annotations

import math
import re

from materialfit.units import low

WORDS = {
    "area": ("querschnitt", "cross-section", "cross section", "cross sectional", "kesit alan", "kesit"),  # not "kesit daralması", see NOT_SIZE
    "L0": ("anfangsmesslänge", "messlänge", "gauge length", "gauge_length", "gage length", "gage_length",
           "ölçü boyu", "olcu boyu", "initial length", "ilk boy"),
    "d": ("durchmesser", "diameter"),
    "w": ("breite", "width", "genişlik", "genislik"),
    "t": ("dicke", "thickness", "kalınlık", "kalinlik"),
}
# sizes after the test, and words that only hold one of the above ("Kesit daralması", "Crosshead speed at gauge length")
NOT_SIZE = re.compile(r"\bfinal\b|nach (dem )?bruch|after|kopma|kopuş|daralma|reduction|einschnürung|\bspeed\b|\brate\b|hız|geschwindigkeit")
CAP = re.compile(r"\bçap[ıi]?\b")  # not "çapraz başlık"
TOKENS = {"area": ("s0", "so", "a0", "s_0", "a_0", "area"), "L0": ("l0", "lo", "l_0"),
          "d": ("d0", "d_0"), "w": ("b0", "w0"), "t": ("t0", "a0_t")}
AREA_UNITS = {"mm²": 1.0, "mm2": 1.0, "mm^2": 1.0, "cm²": 100.0, "cm2": 100.0, "cm^2": 100.0,
              "m²": 1e6, "m2": 1e6, "m^2": 1e6, "in²": 645.16, "in2": 645.16, "in^2": 645.16}
LEN_UNITS = {"mm": 1.0, "cm": 10.0, "m": 1000.0, "in": 25.4, "µm": 1e-3, "μm": 1e-3, "um": 1e-3}  # both signs for micro
_BRACKET = re.compile(r"[\(\[]\s*([^()\[\]]+?)\s*[\)\]]")
_INLINE = re.compile(r"^\s*([^:=]+?)\s*[:=]\s*(-?[\d.,]+)\s*([^\s\d][^\s]*)?\s*$")

_BOTH = re.compile(r"^\s*(-?[\d.,]+)\s*([^\s\d]\S*)\s*$")


def _kind(cell) -> str | None:
    text = low(cell).strip()
    if not text:
        return None
    name = _BRACKET.sub("", text).strip(" :=")
    if NOT_SIZE.search(name):
        return None
    for kind, words in WORDS.items():
        if any(w in name for w in words) or (kind == "d" and CAP.search(name)):
            return kind
    for kind, toks in TOKENS.items():
        if name in toks:
            return kind
    return None


def _unit_of(cell) -> str | None:
    for u in _BRACKET.findall(str(cell)) or [str(cell)]:  # "Cross-section (S0) [cm²]"
        u = u.strip().lower().replace(" ", "")
        if u in AREA_UNITS or u in LEN_UNITS:
            return u
    return None


def _empty(cell) -> bool:
    return cell is None or str(cell).strip() in ("", "nan", "None")


def _scale(kind: str, value: float, unit: str | None) -> float:
    if unit is None:
        return value
    table = AREA_UNITS if kind == "area" else LEN_UNITS
    return value * table.get(unit, 1.0)


def _record(raw: dict) -> dict:
    out = {}
    if raw.get("area"):
        out["A0"] = raw["area"]
    elif raw.get("d"):
        out["A0"] = math.pi * raw["d"] ** 2 / 4
    elif raw.get("w") and raw.get("t"):
        out["A0"] = raw["w"] * raw["t"]
    if raw.get("L0"):
        out["L0"] = raw["L0"]
    return {k: v for k, v in out.items() if v > 0 and math.isfinite(v)}


def _table(rows, num) -> list[dict]:
    """Rows of the first size table (header with ≥ 2 size words), one dict per specimen."""
    rows = [r for r in rows if not all(_empty(c) for c in r)]
    for h, row in enumerate(rows):
        cols: dict[int, str] = {}
        for k, c in enumerate(row):  # the first column of a kind: what follows it was measured after the test
            if _kind(c) and _kind(c) not in cols.values():
                cols[k] = _kind(c)
        if len(cols) < 2 or any(num(c) is not None for c in row):
            continue
        units = {k: _unit_of(row[k]) for k in cols}
        recs = []
        for j, r in enumerate(rows[h + 1:]):
            vals = {k: num(r[k]) if k < len(r) else None for k in cols}
            if all(v is None for v in vals.values()):
                if j == 0:  # units row under the header
                    units = {k: units[k] or (_unit_of(r[k]) if k < len(r) else None) for k in cols}
                    continue
                break
            raw = {cols[k]: _scale(cols[k], v, units[k]) for k, v in vals.items() if v is not None}
            recs.append(_record(raw))
        if recs:
            return recs
    return []


def _pairs(rows, num) -> dict:
    """One dict from key–value lines."""
    raw = {}
    for r in rows:
        cells = [c for c in r if not _empty(c)]
        if not cells:
            continue
        m = _INLINE.match(str(cells[0])) if len(cells) == 1 else None
        if m:
            kind, val, unit = _kind(m.group(1)), num(m.group(2)), m.group(3)
            unit = unit.lower() if unit and unit.lower() in (*AREA_UNITS, *LEN_UNITS) else _unit_of(m.group(1))
        else:
            kind = _kind(cells[0])
            nums = [num(c) for c in cells[1:]]
            val = next((v for v in nums if v is not None), None)
            unit = _unit_of(cells[0]) or next((_unit_of(c) for c in cells[1:] if _unit_of(c)), None)
            both = _BOTH.match(str(cells[1])) if val is None and len(cells) == 2 else None
            if both:  # "6 mm" in one cell
                val, unit = num(both.group(1)), _unit_of(both.group(2)) or unit
        if kind and val is not None and kind not in raw:
            raw[kind] = _scale(kind, val, unit)
    return _record(raw)


def specimen_sizes(rows, n_specimens: int, num) -> list[dict]:
    """{A0?, L0?} for each specimen; empty dicts when nothing is found."""
    table = _table(rows, num)
    if table and (len(table) == n_specimens or all(t == table[0] for t in table)):
        return table if len(table) == n_specimens else [table[0]] * n_specimens
    return [_pairs(rows, num)] * n_specimens
