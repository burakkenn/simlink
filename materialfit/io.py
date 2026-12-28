"""Loading tensile-test files and building the engineering stress-strain curve."""
from __future__ import annotations

import csv
import io as _io
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Literal

import numpy as np
import pandas as pd

from materialfit.dropout import find_dropout, stitch
from materialfit.meta import specimen_sizes
from materialfit.loops import envelope_mask, find_loops, unload_modulus
from materialfit.notes import InputError, Note, dec
from materialfit.units import column_unit, low

Mode = Literal["stress_strain", "force_extension"]
X2_HINTS = ("crosshead", "cross", "stroke", "traverse", "travers", "weg", "position", "piston",
            "makine", "machine", "ram", "deplasman", "displacement")
# Words that mark an extensometer (contact or video) column: it measures the specimen itself, so it
# beats a plain "Uzama"/"Elongation" column, which on most machines is the crosshead.
# "Extension" alone is the crosshead on Instron exports, so plain "ext" must not be followed by "ension".
EXT_RE = re.compile(r"\bext(?!ension)|extenso|ekstan|ekstens|video|\bdic\b")
STRAIN_HINTS = ("strain", "gerinim", "birim şekil", "dehnung")
LENGTH_HINTS = ("uzama", "ext", "dl", "disp", "elong", "längenänderung", "laengenaenderung",
                "verlängerung", "verlaengerung") + X2_HINTS
STRESS_HINTS = ("stress", "gerilme", "spannung")
FORCE_HINTS = ("kuvvet", "force", "load", "yük", "yuk", "kraft")
LAST_RE = re.compile(r"last(?![a-z\u00e4\u00f6\u00fc])")  # German "Last", "Prüflast"; not "plastic", "elastisch"
TIME_HINTS = ("time", "zeit", "zaman", "süre", "count", "segment", "(s)", "(sec)", "(ms)", "(min)")
TIME_UNITS = ("s", "sec", "ms", "min", "h", "segments")


@dataclass
class CurveData:
    strain: np.ndarray
    stress: np.ndarray
    warnings: list[Note] = field(default_factory=list)
    stitch_strain: float | None = None  # where the extensometer stopped and the crosshead took over
    strain_guess: str | None = None  # "oran"/"yüzde" when the scale was guessed (no unit in the header)
    end: str = "open"  # how the record ends: "fracture" (load collapsed), "cut" (extensometer stopped) or "open"
    unload_E: float | None = None  # MPa, median slope of the unload–reload loops (taken out of the curve)


def _read_bytes(source) -> bytes:
    if isinstance(source, bytes):
        return source
    if isinstance(source, str):
        with open(source, "rb") as f:
            return f.read()
    if hasattr(source, "getvalue"):
        return source.getvalue()
    return source.read()


def _decode(raw: bytes) -> str:
    for enc in ("utf-8-sig", "cp1254"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


def _kind(name) -> str | None:
    """"force" / "stress" / "length" / "strain" / "time" for a column name, from its unit or words."""
    text = low(name)
    u = column_unit(name)
    if u:
        return u.kind
    if any(h in text for h in TIME_HINTS):
        return "time"
    for kind, hints in (("strain", STRAIN_HINTS), ("stress", STRESS_HINTS), ("force", FORCE_HINTS),
                        ("length", LENGTH_HINTS)):
        if any(h in text for h in hints) or (kind == "force" and LAST_RE.search(text)):
            return kind
    return None


def guess_columns(cols) -> tuple[int, int]:
    """Best guess for (x = extension/strain, y = force/stress) column indices.

    x: an extensometer/strain column beats the machine's crosshead; time is never x.
    y: stress when x is a strain and a stress column exists, otherwise force.
    """
    kinds = [_kind(c) for c in cols]
    names = [low(c) for c in cols]
    xs = [i for i, k in enumerate(kinds) if k in ("strain", "length")]
    own = [i for i in xs if not any(h in names[i] for h in X2_HINTS)]
    ext = [i for i in own if EXT_RE.search(names[i])]
    strain = [i for i in own if kinds[i] == "strain"]
    rest = [i for i, k in enumerate(kinds) if k != "time"]
    xi = (ext or strain or own or xs or rest or [0])[0]
    if kinds[xi] == "length" and strain and "stress" in kinds and "force" not in kinds:
        xi = strain[0]  # an elongation goes with a force only
    stress = [i for i, k in enumerate(kinds) if k == "stress" and i != xi]
    force = [i for i, k in enumerate(kinds) if k == "force" and i != xi]
    if kinds[xi] == "strain" and stress:
        yi = stress[0]
    else:
        yi = next(iter(force or stress), None)
    if yi is None:
        yi = next((i for i in rest if i != xi), next((i for i in range(len(cols)) if i != xi), 0))
    return xi, yi


def guess_mode(cols, yi: int) -> Mode:
    """force_extension when the y column holds a force, stress_strain when it holds a stress."""
    k = _kind(cols[yi]) if 0 <= yi < len(cols) else None
    if k in ("force", "stress"):
        return "force_extension" if k == "force" else "stress_strain"
    return "force_extension" if any(_kind(c) == "force" for c in cols) else "stress_strain"


def guess_continuation(cols, taken=()) -> int | None:
    """Column of the machine's own extension (crosshead/stroke), used when the extensometer stops."""
    names = [low(c) for c in cols]
    named = next((i for i, c in enumerate(names) if i not in taken and any(h in c for h in X2_HINTS)
                  and _kind(cols[i]) not in ("force", "stress", "time")), None)
    if named is not None or not any(EXT_RE.search(names[i]) for i in taken if 0 <= i < len(names)):
        return named
    # x is an extensometer: another plain length column ("Uzama (mm)") is then the crosshead
    return next((i for i, c in enumerate(cols) if i not in taken and _kind(c) == "length"), None)


def _num(cell) -> float | None:
    """Parse a cell written as 10.5, 10,5, 1.234,5 or 1,234.5; None if not a number."""
    if cell is None or isinstance(cell, bool):
        return None
    if isinstance(cell, (int, float, np.integer, np.floating)):
        return None if np.isnan(cell) else float(cell)
    t = str(cell).strip().strip('"').replace(" ", "").replace(" ", "")
    if not t:
        return None
    if "," in t and "." in t:
        if t.rfind(",") > t.rfind("."):
            t = t.replace(".", "").replace(",", ".")
        else:
            t = t.replace(",", "")
    elif "," in t:
        t = t.replace(",", ".") if t.count(",") == 1 else t.replace(",", "")
    elif t.count(".") > 1:
        t = t.replace(".", "")
    try:
        return float(t)
    except ValueError:
        return None


def _rows_from_text(text: str) -> list[list[str]]:
    lines = [ln for ln in text.splitlines() if ln.strip()]
    half = max(len(lines) // 2, 1)
    if sum(";" in ln for ln in lines) >= half:
        sep = ";"
    elif sum("\t" in ln for ln in lines) >= half:
        sep = "\t"
    else:
        sep = ","
    rows = [[c.strip().strip('"') for c in r] for r in csv.reader(text.splitlines(), delimiter=sep)]
    # a blank line parts the lines above the data (specimen info, then the header); beside numbers it means nothing
    out, words = [], [bool(r) and not _is_numeric_row(r) for r in rows]
    for i, r in enumerate(rows):
        if any(r) or (out and any(out[-1]) and not _is_numeric_row(out[-1])
                      and next((words[k] for k in range(i + 1, len(rows)) if any(rows[k])), False)):
            out.append(r if any(r) else [])
    return out


def _blank(c) -> bool:
    return c is None or str(c).strip() in ("", "nan", "None")


def _filled(row) -> list:
    out = list(row)
    while out and _blank(out[-1]):
        out.pop()
    return out


def _is_numeric_row(row) -> bool:
    cells = [c for c in row if not _blank(c)]
    return len(cells) >= 2 and all(_num(c) is not None for c in cells)


MIN_BLOCK = 20  # rows; shorter numeric runs before the data are tables of specimen info


def _runs(rows) -> list[tuple[int, int]]:
    """(start, end) of each run of consecutive numeric rows."""
    out, lo = [], None
    for i, r in enumerate(rows):
        if _is_numeric_row(r):
            lo = i if lo is None else lo
        elif lo is not None:
            out.append((lo, i))
            lo = None
    if lo is not None:
        out.append((lo, len(rows)))
    return out


def _unitish(cell) -> bool:
    c = str(cell).strip()
    c = c.strip("()[] ")
    return bool(c) and not any(ch in c for ch in "()[]") and (
        c.lower() in TIME_UNITS or column_unit(f"x ({c})") is not None)


def _is_units_row(row) -> bool:
    cells = [c for c in row if not _blank(c)]
    return bool(cells) and 2 * sum(_unitish(c) for c in cells) >= len(cells)


def _header(rows, pre: list[int], lo: int) -> tuple[int, list]:
    """(names row index, rows under it: units and tags) for the header right above row lo.

    Up to three adjacent rows ending just above the data (blank rows in between allowed) form
    the header; the one with most long words is the names row, rows under it are units or tags.
    """
    h = pre[-1]
    if any(rows[i] for i in range(h + 1, lo)):
        return h, []  # something else sits between: no units row
    width = len(rows[lo])
    block = [h]
    while len(block) < 3:
        k = block[0] - 1
        while k > 0 and not rows[k] and _is_units_row(rows[block[0]]):
            k -= 1  # units belong to the names above, also over a blank row
        if k not in pre:
            break
        block.insert(0, k)
    if len(block) == 1:
        return h, []
    def score(i):
        cells = [str(c) for c in rows[i] if not _blank(c)]
        if _is_units_row(rows[i]):
            return (-1, 0, 0, 0)
        # a single cell over a wider table is a title ("TR_Grup_8__51Cr"), not the column names
        return (len(cells) >= 2 or width < 2, sum(len(c) > 6 and any(ch.isalpha() for ch in c) for c in cells),
                len(cells), i)
    names = max(block, key=score)
    return names, [rows[i] for i in block if i > names]


def _frame(rows, gap_start: int, lo: int, hi: int) -> tuple[pd.DataFrame, list | None]:
    """DataFrame of rows[lo:hi], named from the header found in rows[gap_start:lo]; also the header row."""
    # the first reading may lack its last cells: as wide as the widest row that is no exception
    lengths = sorted(len(r) for r in rows[lo:hi])
    width = max(len(rows[lo]), lengths[int(0.95 * (len(lengths) - 1))])
    names = [f"Sütun {k + 1}" for k in range(width)]
    pre = [i for i in range(gap_start, lo) if (len(rows[i]) >= 2 or _is_units_row(rows[i])) and not _is_numeric_row(rows[i])]
    hdr = None
    if pre:
        h, below = _header(rows, pre, lo)
        hdr = rows[h]
        for k in range(width):
            if k < len(hdr) and not _blank(hdr[k]):
                names[k] = str(hdr[k]).strip()
            unit = None
            for r in below:  # tags (e.g. a test temperature) go before the unit
                if k < len(r) and not _blank(r[k]):
                    c = str(r[k]).strip()
                    if _is_units_row(r):
                        unit = c
                    else:
                        names[k] = f"{names[k]} {c}"
            if unit:
                names[k] = f"{names[k]} {unit}" if unit[:1] in "([" else f"{names[k]} ({unit})"
    seen: dict[str, int] = {}
    for k, n in enumerate(names):
        seen[n] = seen.get(n, 0) + 1
        if seen[n] > 1:
            names[k] = f"{n} ({seen[n]})"
    data = [[_num(r[k]) if k < len(r) else None for k in range(width)] for r in rows[lo:hi]]
    df = pd.DataFrame(data, columns=names, dtype=float)
    df = df.dropna(axis=1, how="all").dropna(axis=0, how="all")
    return df.reset_index(drop=True), hdr


def _data_end(rows, hi: int) -> int:
    """Where the last specimen ends: readings with an empty cell or a word that keeps coming back ("---", "OVER") go on,
    a line of results under the data ("Rm; 490; MPa") does not."""
    def words(r):
        return [(k, str(c).strip()) for k, c in enumerate(r) if not _blank(c) and _num(c) is None]

    seen = Counter(w for r in rows[hi:] for w in words(r))
    for i in range(hi, len(rows)):
        if any(seen[w] < 3 and any(ch.isalpha() for ch in w[1]) for w in words(rows[i])):
            return i
    return len(rows)


def load_tables(source, filename: str) -> list[pd.DataFrame]:
    """Read CSV/TXT/XLSX into one DataFrame of numeric columns per specimen.

    Handles lines before the header (specimen info, small tables of sizes or results), an
    optional units row under the header, `;`/tab/`,` separators, quoted cells, decimal commas
    and thousands separators. Machines that write several specimens into one file repeat the
    header before each one; every such block becomes its own table.
    """
    raw = _read_bytes(source)
    if filename.lower().endswith((".xlsx", ".xls")):
        try:
            xl = pd.read_excel(_io.BytesIO(raw), header=None, dtype=object)
        except Exception as exc:  # noqa: BLE001 — broken or mislabelled file; pandas' own text is in English
            raise InputError("Excel dosyası okunamadı. Dosyanın bozuk olmadığını ve biçimini kontrol et.", "file") from exc
        rows = [list(r) for r in xl.itertuples(index=False)]
    else:
        rows = _rows_from_text(_decode(raw))
    rows = [_filled(r) for r in rows]
    runs = _runs(rows)
    if not runs:
        raise InputError("Dosyada sayısal veri bulunamadı. Sütunlarda sayı olduğundan "
                         "ve ayraç olarak ; , veya sekme kullanıldığından emin ol.", "file")
    need = min(MIN_BLOCK, max(b - a for a, b in runs))
    runs = [r for r in runs if r[1] - r[0] >= need]
    blocks, gap = [], 0  # [gap_start, lo, hi]
    header = None
    for lo, hi in runs:
        if blocks:
            between = [_filled(r) for r in rows[blocks[-1][2]:lo]]
            if header is None or not any(r == header for r in between):
                blocks[-1][2] = hi  # same specimen: stray lines inside
                continue
            gap = blocks[-1][2]
        blocks.append([gap, lo, hi])
        if header is None:
            header = _frame(rows, gap, lo, lo + 1)[1]
    blocks[-1][2] = _data_end(rows, blocks[-1][2])
    dfs = [_frame(rows, *b)[0] for b in blocks]
    for df, size, (start, lo, _) in zip(dfs, specimen_sizes(rows[:blocks[0][1]], len(dfs), _num), blocks):
        # A0 / L0 written in the file, offered as defaults; what stands above a later specimen is its own
        df.attrs.update({**size, **(specimen_sizes(rows[start:lo], 1, _num)[0] if start else {})})
    return dfs


def load_table(source, filename: str) -> pd.DataFrame:
    """The first specimen of the file (see load_tables)."""
    return load_tables(source, filename)[0]


def _wrong_column(what: str, mode_name: str) -> InputError:
    return InputError(f"Seçilen {what}; bu dosya için 'Dosya ve numune bilgisi' satırında '{mode_name}' seç.", "columns")


# "True strain (-)", "Gerçek gerilme (MPa)", "Plastic strain": not what the stress–strain mode expects
_NOT_ENGINEERING = re.compile(r"\btrue\b|ger\wek|\bwahre|plasti[ck]", re.I)


def _check_columns(mode: Mode, x_col: str, y_col: str, x2_col: str | None) -> None:
    """Stop when the units in the column names show that the selection cannot be right."""
    if x_col == y_col:
        raise InputError("X ve Y için farklı sütunlar seç.", "columns")
    ux, uy = column_unit(x_col), column_unit(y_col)
    kx, ky = ux.kind if ux else None, uy.kind if uy else None
    if kx in ("force", "stress") or ky in ("length", "strain"):
        raise InputError("X ve Y sütunları ters ya da uyumsuz görünüyor: X uzama veya gerinim, Y kuvvet veya gerilme "
                         "olmalı.", "columns")
    if kx == "length" and ky == "stress":  # neither mode fits: changing the mode alone cannot help
        raise InputError("X uzama, Y gerilme sütunu. X için gerinim ya da Y için kuvvet sütunu seç.", "columns")
    if mode == "stress_strain":
        if ky == "force":
            raise _wrong_column(f"Y sütunu kuvvet ({uy.label})", "Kuvvet–Uzama")
        if kx == "length":
            raise _wrong_column(f"X sütunu uzama ({ux.label}), gerinim değil", "Kuvvet–Uzama")
    elif ky == "stress":
        raise _wrong_column(f"Y sütunu gerilme ({uy.label})", "Gerilme–Gerinim")
    u2 = column_unit(x2_col) if x2_col else None
    if u2 and u2.kind in ("force", "stress"):
        raise InputError("Devam sütunu uzama ya da gerinim olmalı.", "columns")


def to_engineering(df: pd.DataFrame,
                   mode: Literal["stress_strain", "force_extension"],
                   x_col: str, y_col: str,
                   A0: float | None = None, L0: float | None = None,
                   x2_col: str | None = None) -> CurveData:
    """x_col = strain or extension, y_col = stress or force; units come from the column names
    when they carry one (else MPa/strain, or N/mm). x2_col: machine extension used to continue
    the curve if the extensometer (x_col) stops mid-test."""
    warnings: list[Note] = []
    ux, uy = column_unit(x_col), column_unit(y_col)
    _check_columns(mode, x_col, y_col, x2_col)
    if mode == "stress_strain" and any(_NOT_ENGINEERING.search(c) for c in (x_col, y_col)):
        warnings.append(Note("Seçilen sütunların adı gerçek ya da plastik değerlere işaret ediyor. Bu mod mühendislik "
                             "gerilmesi ve toplam mühendislik gerinimi bekler; veri öyle değilse sonuçlar yanlış olur."))
    end = "open"
    cols = [x_col, y_col] + ([x2_col] if x2_col and x2_col not in (x_col, y_col) else [])
    sub = df[cols].dropna(subset=[y_col])
    x = sub[x_col].to_numpy(dtype=float)
    y = sub[y_col].to_numpy(dtype=float)
    if len(y) == 0 or not np.isfinite(x).any():
        raise InputError("Seçilen sütunlarda sayısal veri yok.", "columns")

    # extensometer taken off mid-test: continue with the machine's extension, or stop there
    stitch_x = None
    k = find_dropout(x, y)
    if k is not None:
        done = stitch(x, sub[x2_col].to_numpy(dtype=float), k) if len(cols) == 3 else None
        if done is not None:
            x, scale = done
            stitch_x = float(x[:k][np.isfinite(x[:k])][-1])
            warnings.append(Note(
                f"Ekstensometre verisi bir noktada bitiyor (çıkarılmış ya da kayıt durmuş); eğri oradan '{x2_col}' sütunuyla "
                f"sürdürüldü (ölçek {dec(scale, '.3g')}). Bu kısım travers yer değiştirmesinden geldiği için yaklaşıktır.", "bilgi"))
        else:
            peak_after = float(np.nanmax(y[k:])) if np.isfinite(y[k:]).any() else -np.inf
            peak_before = float(np.nanmax(y[:k]))
            x, y = x[:k], y[:k]
            end = "cut"
            msg = ("Ekstensometre verisi bir noktada bitiyor (çıkarılmış ya da bozulmuş); sonrası kullanılmadı. "
                   "Eğriyi oradan sürdürmek için makinenin travers yer değiştirmesi sütununu 'Devam sütunu' olarak seç.")
            if peak_after > 1.01 * peak_before:
                f = (uy.factor if uy else 1.0) / (A0 if mode == "force_extension" and A0 else 1.0)
                msg += (f" Dikkat: yük bu noktadan sonra da arttı; asıl UTS en az {peak_after * f:.0f} MPa, "
                        "gösterilen çekme dayanımı ve uzamalar olduğundan düşük.")
            warnings.append(Note(msg))
    keep = np.isfinite(x) & np.isfinite(y)
    x, y = x[keep], y[keep]
    if len(y) == 0:
        raise InputError("Seçilen sütunlarda sayısal veri yok.", "columns")

    strain_guess = None
    bare_strain = mode == "force_extension" and ux is None and _kind(x_col) == "strain"  # "Strain" with no unit: no elongation
    if mode == "force_extension":
        if not A0 or A0 <= 0:
            raise InputError("A₀ girilmeli (sıfırdan büyük).", "A0")
        force = y * (uy.factor if uy else 1.0)
        if uy and uy.factor != 1.0:
            warnings.append(Note(f"Kuvvet {uy.label} olarak okundu, N'ye çevrildi.", "bilgi"))
        stress = force / A0
        if ux and ux.kind == "strain" or bare_strain:
            strain = x * (ux.factor if ux else 1.0)
            warnings.append(Note(f"X sütunu gerinim ({ux.label if ux else x_col}); L₀ kullanılmadı.", "bilgi"))
        else:
            if not L0 or L0 <= 0:
                raise InputError("L₀ girilmeli (sıfırdan büyük).", "L0")
            strain = x * (ux.factor if ux else 1.0) / L0
        if stitch_x is not None:
            stitch_x = stitch_x * (1.0 if bare_strain else ux.factor if ux and ux.kind == "strain" else (ux.factor if ux else 1.0) / L0)
        if not uy and 0 < stress.max() < 2.0:
            warnings.append(Note(f"En büyük gerilme çok küçük ({dec(stress.max(), '.3g')} MPa). Kuvvet kN mi? "
                                 "Kuvvet N, uzama mm olmalı ya da sütun adında birim yazmalı."))
    else:
        stress = y * (uy.factor if uy else 1.0)
        if uy and uy.factor != 1.0:
            warnings.append(Note(f"Gerilme {uy.label} olarak okundu, MPa'ya çevrildi.", "bilgi"))
        strain = x * (ux.factor if ux else 1.0)
        if stitch_x is not None and ux:
            stitch_x *= ux.factor

    if stress.max() <= 0:
        raise InputError("Kuvvet/gerilme değerleri pozitif değil. Sütun seçimini ve veri türünü kontrol et.",
                         "columns")
    # cut post-fracture data first, so junk after fracture can't fake "percent" strain
    i_max = int(np.argmax(stress))
    loops = find_loops(strain, stress)  # an unloading that comes back is no fracture
    gone = np.nonzero((stress[i_max:] < 0.1 * stress[i_max]) & envelope_mask(len(stress), loops)[i_max:])[0]
    if len(gone):
        stop = i_max + int(gone[0])
        strain, stress = strain[:stop], stress[:stop]
        end = "fracture"
        warnings.append(Note("Kopma sonrası veri kesildi.", "bilgi"))
    if mode == "stress_strain" and ux is None or bare_strain:
        if strain.max() > 1.0:
            strain = strain / 100.0
            if stitch_x is not None:
                stitch_x /= 100.0
            strain_guess = "yüzde"
            warnings.insert(0, Note("Gerinim yüzde olarak algılandı, 100'e bölündü.", "bilgi"))
        else:
            strain_guess = "oran"
    elif mode == "stress_strain" and ux.kind == "strain" and ux.factor == 0.01:
        warnings.insert(0, Note("Gerinim yüzde (%) olarak okundu, 100'e bölündü.", "bilgi"))
    unload_E = None
    if loops:
        unload_E = unload_modulus(strain, stress, loops)
        keep = envelope_mask(len(stress), loops)
        strain, stress = strain[keep], stress[keep]
        warnings.append(Note(f"{len(loops)} boşaltma–yükleme döngüsü ayıklandı; akma, UTS ve "
                             f"pekleşme kesintisiz eğriden hesaplandı.", "bilgi"))
    return CurveData(strain=strain, stress=stress, warnings=warnings,
                     stitch_strain=stitch_x, strain_guess=strain_guess, unload_E=unload_E, end=end)
