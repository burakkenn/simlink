"""Material input for SimLink: from the Malzeme step (a tensile test) or a Workbench CSV."""
from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
from materialfit.ansys_export import COLS
from materialfit.average import toe_offset
from materialfit.io import load_table, to_engineering
from materialfit.pipeline import E_FIXED_MAX, E_FIXED_MIN, analyze


@dataclass
class Material:
    E: float  # MPa
    nu: float
    table: pd.DataFrame  # materialfit COLS only: plastic strain, true stress
    eng_strain: np.ndarray | None  # measured engineering curve (None when loaded from CSV)
    eng_stress: np.ndarray | None
    source: str
    # other specimens of an average, drawn grey beside the test: [{name, strain, stress}], engineering
    extra: list[dict] | None = None
    # digests of the materials a found curve (ters çözüm) came from: what was solved with them is still this test's
    came_from: tuple[str, ...] = ()
    # which object this is: a page names the material it shows, so a run never solves another page's.
    # Not an init field: dataclasses.replace (a found curve) gives the copy an id of its own.
    id: str = field(default_factory=lambda: uuid.uuid4().hex, init=False, repr=False)

    @property
    def digest(self) -> str:
        """Equal for the same material in every value (as same_as), also after a reload built it again under a new id."""
        h = hashlib.sha1(repr((self.E, self.nu, self.source, [e["name"] for e in self.extra or []])).encode())
        for a in (self.table[COLS].to_numpy(float), self.eng_strain, self.eng_stress,
                  *(e[k] for e in self.extra or [] for k in ("strain", "stress"))):
            h.update(b"-" if a is None else np.ascontiguousarray(a, dtype=float).tobytes() + b"|")
        return h.hexdigest()

    def same_as(self, other: Material) -> bool:
        """The same material in every value, whichever request built it."""
        def equal(a, b):
            return (a is None and b is None) or (a is not None and b is not None and np.array_equal(a, b, equal_nan=True))

        def curves(m):
            return [] if m.extra is None else m.extra
        return (self.E == other.E and self.nu == other.nu and self.source == other.source
                and equal(self.table[COLS].to_numpy(float), other.table[COLS].to_numpy(float))
                and equal(self.eng_strain, other.eng_strain) and equal(self.eng_stress, other.eng_stress)
                and (self.extra is None) == (other.extra is None) and len(curves(self)) == len(curves(other))
                and all(a["name"] == b["name"] and equal(a["strain"], b["strain"]) and equal(a["stress"], b["stress"])
                        for a, b in zip(curves(self), curves(other))))


def _readable(fn, *args, **kw):
    """Any failure becomes a Turkish ValueError, so the app never shows a raw traceback."""
    try:
        return fn(*args, **kw)
    except Exception as exc:  # noqa: BLE001 — corrupt Excel, missing columns, odd data
        tb = exc.__traceback__
        while tb.tb_next:
            tb = tb.tb_next
        if isinstance(exc, ValueError) and "materialfit" in tb.tb_frame.f_code.co_filename.lower():
            raise  # materialfit's own messages are already Turkish and specific
        raise ValueError(f"Dosya okunamadı veya analiz edilemedi ({type(exc).__name__}: {exc}). "
                         "Dosyanın bozuk olmadığını ve doğru sütunları seçtiğini kontrol et.") from exc


def _load(path: Path):
    return _readable(load_table, path.read_bytes(), path.name)


def read_columns(path) -> list[str]:
    return list(_load(Path(path)).columns)


def _need_plastic(a) -> None:
    if a.yld is None or len(a.table) == 0:
        raise ValueError("Bu veride akma noktası ya da kullanılabilir bir plastik bölge bulunamadı; çekme simülasyonu "
                         "için ikisi de gerekli. Seçtiğin sütunları ve testin nereye kadar gittiğini kontrol et.")


def from_zero(analysis, strain, stress) -> tuple[np.ndarray, np.ndarray]:
    """The test's curve without the slack of the grips: it starts where the elastic line does, as the table and ANSYS do."""
    e, s = np.asarray(strain, float) - toe_offset(analysis), np.asarray(stress, float)
    on = np.maximum.accumulate(e) >= 0
    return e[on], s[on]


def material_from_fit(analysis, strain, stress, nu: float, source: str, extra: list[dict] | None = None) -> Material:
    """The material of an analysis the Malzeme step already shows (E, table and curve as they are there)."""
    _need_plastic(analysis)
    e, s = from_zero(analysis, strain, stress)
    return Material(E=float(analysis.elastic.E), nu=nu, table=analysis.table[COLS].reset_index(drop=True),
                    eng_strain=e, eng_stress=s,
                    source=source, extra=extra)


def material_from_test(path, mode: str, x_col: str, y_col: str, nu: float,
                       A0: float | None = None, L0: float | None = None) -> Material:
    path = Path(path)
    df = _load(path)
    curve = _readable(to_engineering, df, mode, x_col, y_col, A0=A0, L0=L0)
    a = _readable(analyze, curve, nu=nu)
    return material_from_fit(a, curve.strain, curve.stress, nu, path.name)


def _check_table_E(E: float) -> None:
    """The limits of a test's fixed E (materialfit's check_E_fixed), with a table's own sentence."""
    if not E_FIXED_MIN <= E <= E_FIXED_MAX:
        shown = f"{E / 1000:.10g}".replace(".", ",")
        raise ValueError(f"E {shown} GPa olamaz: {E_FIXED_MIN / 1000:.0f} ile {E_FIXED_MAX / 1000:.0f} GPa arasında "
                         "olmalı. Değeri GPa olarak yaz, MPa olarak değil.")


def material_from_csv(path, E: float, nu: float) -> Material:
    path = Path(path)
    df = _readable(pd.read_csv, path)
    missing = [c for c in COLS if c not in df.columns]
    if missing:
        raise ValueError(f"CSV başlıkları eksik: {', '.join(missing)}. Beklenen başlıklar: "
                         f"'{COLS[0]}' ve '{COLS[1]}' (Malzeme adımının Workbench CSV çıktısı).")
    if df.empty:
        raise ValueError("Tablo boş: başlıkların altında hiç satır yok.")
    table = df[COLS].apply(pd.to_numeric, errors="coerce").astype(float).reset_index(drop=True)
    if (table.isna() & df[COLS].reset_index(drop=True).notna()).to_numpy().any():
        raise ValueError("Gerinim ya da gerilme sütununda sayı olmayan bir hücre var; iki sütunu da kontrol et.")
    if not np.isfinite(table.to_numpy()).all():
        raise ValueError("Tabloda boş ya da sonsuz (inf/nan) bir hücre var; her satırda iki sayı olmalı.")
    if (np.diff(table.to_numpy(), axis=0) <= 0).any():
        raise ValueError("Tablodaki gerinim ve gerilme değerleri satır satır kesin artan olmalı.")
    if table.iloc[0, 0] != 0 or table.iloc[0, 1] <= 0:
        raise ValueError("Tablonun ilk satırında plastik gerinim 0, gerilme de sıfırdan büyük (akma gerilmesi) olmalı.")
    _check_table_E(E)
    if not 0 <= nu < 0.5:
        raise ValueError("E sıfırdan büyük, ν 0 ile 0,5 arasında olmalı (0,5 hariç).")
    return Material(E=float(E), nu=float(nu), table=table, eng_strain=None, eng_stress=None,
                    source=f"CSV: {path.name}")
