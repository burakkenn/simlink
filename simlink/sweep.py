"""Template parameters and the case grid of a parameter study."""
from __future__ import annotations

import itertools
from dataclasses import dataclass

import numpy as np

MAX_SWEPT = 2


@dataclass(frozen=True)
class ParamSpec:
    name: str
    label: str  # Turkish label shown in the app
    unit: str
    default: float
    min: float
    max: float


def grid(base: dict, sweep: dict[str, tuple[float, float, int]]) -> list[dict]:
    """All cases: base values with up to two parameters stepped from start to stop
    in n equal steps (n = 1 -> start only)."""
    if len(sweep) > MAX_SWEPT:
        raise ValueError(f"En fazla {MAX_SWEPT} parametre taranabilir.")
    axes = []
    for name, (start, stop, n) in sweep.items():
        if name not in base:
            raise ValueError(f"Bilinmeyen parametre: {name}")
        if int(n) < 1:
            raise ValueError("Değer sayısı en az 1 olmalı.")
        vals = [float(start)] if int(n) == 1 else [float(v) for v in np.linspace(start, stop, int(n))]
        axes.append([(name, v) for v in vals])
    cases = []
    for combo in itertools.product(*axes):
        c = dict(base)
        c.update(combo)
        cases.append(c)
    return cases
