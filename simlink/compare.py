"""Force–elongation curves of the comparison tests (Karşılaştırma testi card)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from simlink.materials import _load


def read_test_curve(path, x_col: str, y_col: str) -> dict:
    """{"name", "points": [[elongation mm, force N], ...]} or a Turkish ValueError naming the file."""
    path = Path(path)
    df = _load(path)
    if x_col not in df.columns or y_col not in df.columns:
        raise ValueError(f"{path.name}: '{x_col}' ve '{y_col}' sütunları yok. Bütün test dosyaları aynı "
                         "sütun düzeninde olmalı.")
    xy = pd.DataFrame({"x": pd.to_numeric(df[x_col], errors="coerce"),
                       "y": pd.to_numeric(df[y_col], errors="coerce")}).dropna().to_numpy(float)
    if len(xy) < 2:
        raise ValueError(f"{path.name}: seçilen sütunlarda sayı yok (en az iki satır gerekli).")
    if (np.diff(xy[:, 0]) < 0).any():
        raise ValueError(f"{path.name}: uzama sütunu bir yerde azalıyor; uzama satır satır artmalı. "
                         "Sütunları doğru seçtiğini kontrol et.")
    return {"name": path.name, "points": xy.tolist()}
