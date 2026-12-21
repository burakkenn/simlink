"""Material input for SimLink: from a raw tensile test (via MaterialFit) or a Workbench CSV."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from materialfit.ansys_export import COLS
from materialfit.io import load_table, to_engineering
from materialfit.pipeline import analyze


@dataclass
class Material:
    E: float  # MPa
    nu: float
    table: pd.DataFrame  # MaterialFit COLS only: plastic strain, true stress
    eng_strain: np.ndarray | None  # measured engineering curve (None when loaded from CSV)
    eng_stress: np.ndarray | None
    source: str
    # other specimens of an average, drawn grey beside the test: [{name, strain, stress}], engineering
    extra: list[dict] | None = None


def _readable(fn, *args, **kw):
    """Any failure becomes a Turkish ValueError, so the app never shows a raw traceback."""
    try:
        return fn(*args, **kw)
    except Exception as exc:  # noqa: BLE001 — corrupt Excel, missing columns, odd data
        tb = exc.__traceback__
        while tb.tb_next:
            tb = tb.tb_next
        if isinstance(exc, ValueError) and "materialfit" in tb.tb_frame.f_code.co_filename.lower():
            raise  # MaterialFit's own messages are already Turkish and specific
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


def material_from_fit(analysis, strain, stress, nu: float, source: str, extra: list[dict] | None = None) -> Material:
    """The material of a MaterialFit analysis the Malzeme step already shows (E, table and curve as they are there)."""
    _need_plastic(analysis)
    return Material(E=float(analysis.elastic.E), nu=nu, table=analysis.table[COLS].reset_index(drop=True),
                    eng_strain=np.asarray(strain, float), eng_stress=np.asarray(stress, float),
                    source=source, extra=extra)


def material_from_test(path, mode: str, x_col: str, y_col: str, nu: float,
                       A0: float | None = None, L0: float | None = None) -> Material:
    path = Path(path)
    df = _load(path)
    curve = _readable(to_engineering, df, mode, x_col, y_col, A0=A0, L0=L0)
    a = _readable(analyze, curve, nu=nu)
    _need_plastic(a)
    return Material(E=float(a.elastic.E), nu=nu, table=a.table[COLS].reset_index(drop=True),
                    eng_strain=np.asarray(curve.strain, float), eng_stress=np.asarray(curve.stress, float),
                    source=f"MaterialFit: {path.name}")


def material_from_csv(path, E: float, nu: float) -> Material:
    path = Path(path)
    df = _readable(pd.read_csv, path)
    missing = [c for c in COLS if c not in df.columns]
    if missing:
        raise ValueError(f"CSV başlıkları eksik: {', '.join(missing)}. Beklenen başlıklar: "
                         f"'{COLS[0]}' ve '{COLS[1]}' (MaterialFit'in Workbench CSV çıktısı).")
    if df.empty:
        raise ValueError("Tablo boş: başlıkların altında hiç satır yok.")
    table = df[COLS].apply(pd.to_numeric, errors="coerce").astype(float).reset_index(drop=True)
    if (table.isna() & df[COLS].reset_index(drop=True).notna()).to_numpy().any():
        raise ValueError("Gerinim ya da gerilme sütununda sayı olmayan bir hücre var; iki sütunu da kontrol et.")
    if not np.isfinite(table.to_numpy()).all():
        raise ValueError("Tabloda boş ya da sonsuz (inf/nan) bir hücre var; her satırda iki sayı olmalı.")
    if (np.diff(table.to_numpy(), axis=0) <= 0).any():
        raise ValueError("Tablodaki gerinim ve gerilme değerleri satır satır kesin artan olmalı.")
    if not 0 <= nu < 0.5 or E <= 0:
        raise ValueError("E sıfırdan büyük, ν 0 ile 0.5 arasında olmalı (0.5 hariç).")
    return Material(E=float(E), nu=float(nu), table=table, eng_strain=None, eng_stress=None,
                    source=f"CSV: {path.name}")
