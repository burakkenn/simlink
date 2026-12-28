"""Force–elongation curves of the comparison tests (the row Test karşılaştırması)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from materialfit.io import column_unit

from simlink.materials import _load

BROKEN = 0.1  # after the peak, force below 10 % of it: the specimen has broken
NOISE = 0.01  # a step back smaller than 1 % of the elongation range is noise
BACK = 0.1  # further back than this below the furthest point, however slowly: not an elongation


def _factor(col: str, kind: str, name: str) -> float:
    """To mm or N from the unit in the column's name (1 when it has none); another quantity is refused."""
    unit = column_unit(col)
    if unit is None:
        return 1.0
    if unit.kind != kind:
        raise ValueError(f"{name}: '{col}' sütunu kuvvet değil; kuvvet sütununu seç." if kind == "force" else
                         f"{name}: '{col}' sütunu uzama değil; uzama sütununu seç.")
    return float(unit.factor)


def read_test_curve(path, x_col: str, y_col: str) -> dict:
    """{"name", "points": [[elongation mm, force N], ...]} or a Turkish ValueError naming the file."""
    path = Path(path)
    df = _load(path)
    missing = [c for c in dict.fromkeys((x_col, y_col)) if c not in df.columns]
    if len(missing) == 2:
        raise ValueError(f"{path.name}: '{x_col}' ve '{y_col}' sütunları yok. Bütün test dosyaları aynı "
                         "sütun düzeninde olmalı.")
    if missing:
        raise ValueError(f"{path.name}: '{missing[0]}' sütunu yok. Bütün test dosyaları aynı sütun düzeninde olmalı.")
    to_mm, to_n = _factor(x_col, "length", path.name), _factor(y_col, "force", path.name)
    if x_col == y_col:
        raise ValueError(f"{path.name}: uzama ve kuvvet için farklı sütunlar seç.")
    xy = pd.DataFrame({"x": pd.to_numeric(df[x_col], errors="coerce"),
                       "y": pd.to_numeric(df[y_col], errors="coerce")}).dropna().to_numpy(float).copy()
    if len(xy) < 2:
        raise ValueError(f"{path.name}: seçilen sütunlarda en az iki sayısal satır olmalı.")
    xy *= (to_mm, to_n)
    if xy[:, 1].max() <= 0:
        raise ValueError(f"{path.name}: kuvvet sütununda pozitif değer yok (çekme pozitif olmalı). Sütun "
                         "eksi işaretliyse işaretini çevir.")
    k = int(np.argmax(xy[:, 1]))
    broken = np.nonzero(xy[k:, 1] < BROKEN * xy[k, 1])[0]
    if len(broken):  # after fracture the extensometer springs back or jumps: not part of the curve
        xy = xy[: k + broken[0] + 1]
        if xy[-1, 0] < xy[-2, 0]:  # it sprang back within that one reading
            xy = xy[:-1]
    step_back = np.minimum.reduce(np.diff(xy[:, 0])) if len(xy) > 1 else 0.0
    span = xy[:, 0].max() - xy[:, 0].min()
    back = np.max(np.maximum.accumulate(xy[:, 0]) - xy[:, 0])  # in small steps, as when the two columns are swapped
    if step_back < -NOISE * span or back > BACK * span or span <= 0:
        raise ValueError(f"{path.name}: uzama sütunu bir yerde belirgin şekilde azalıyor; uzama satır satır artmalı. "
                         "Sütunları doğru seçtiğini kontrol et.")
    xy[:, 0] = np.maximum.accumulate(xy[:, 0])  # tiny backward steps are extensometer noise
    return {"name": path.name, "points": xy.tolist()}
