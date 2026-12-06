"""Force–elongation curves of the comparison tests (Karşılaştırma testi card)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from simlink.materials import _load

BROKEN = 0.1  # after the peak, force below 10 % of it: the specimen has broken
NOISE = 0.01  # a step back smaller than 1 % of the elongation range is noise


def read_test_curve(path, x_col: str, y_col: str) -> dict:
    """{"name", "points": [[elongation mm, force N], ...]} or a Turkish ValueError naming the file."""
    path = Path(path)
    df = _load(path)
    if x_col not in df.columns or y_col not in df.columns:
        raise ValueError(f"{path.name}: '{x_col}' ve '{y_col}' sütunları yok. Bütün test dosyaları aynı "
                         "sütun düzeninde olmalı.")
    xy = pd.DataFrame({"x": pd.to_numeric(df[x_col], errors="coerce"),
                       "y": pd.to_numeric(df[y_col], errors="coerce")}).dropna().to_numpy(float).copy()
    if len(xy) < 2:
        raise ValueError(f"{path.name}: seçilen sütunlarda sayı yok (en az iki satır gerekli).")
    if xy[:, 1].max() <= 0:
        raise ValueError(f"{path.name}: kuvvet değerleri pozitif olmalı (çekme pozitif). Kuvvet sütunu "
                         "eksi işaretliyse işaretini çevir.")
    k = int(np.argmax(xy[:, 1]))
    broken = np.nonzero(xy[k:, 1] < BROKEN * xy[k, 1])[0]
    if len(broken):  # after fracture the extensometer springs back or jumps: not part of the curve
        xy = xy[: k + broken[0] + 1]
    step_back = np.minimum.reduce(np.diff(xy[:, 0])) if len(xy) > 1 else 0.0
    if step_back < -NOISE * (xy[:, 0].max() - xy[:, 0].min()):
        raise ValueError(f"{path.name}: uzama sütunu bir yerde azalıyor; uzama satır satır artmalı. "
                         "Sütunları doğru seçtiğini kontrol et.")
    xy[:, 0] = np.maximum.accumulate(xy[:, 0])  # tiny backward steps are extensometer noise
    return {"name": path.name, "points": xy.tolist()}
