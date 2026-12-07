from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from simlink.materials import material_from_csv

AP50 = Path(__file__).resolve().parents[1] / "docs" / "veri" / "AP50"
TAGS = ("r1.52", "r3.18", "r6.35")


def _curve(name):
    return pd.read_csv(AP50 / name)


def test_material_csv_loads():
    m = material_from_csv(AP50 / "AP50_malzeme.csv", E=200000, nu=0.3)
    assert m.table.iloc[0, 1] == pytest.approx(344.7, abs=0.1)
    assert len(m.table) == 7


def test_no_simulation_curves():
    assert not list(AP50.glob("*abaqus*"))  # only real tests: every uploaded curve counts as a test


def test_curves_shape():
    names = [f"AP50_{t}_{k}.csv" for t in TAGS for k in ("test1", "test2")]
    for n in names:
        df = _curve(n)
        assert list(df.columns) == ["uzama_mm", "kuvvet_N"], n
        assert (np.diff(df.uzama_mm) >= 0).all(), n
        assert df.uzama_mm.iloc[0] == 0 and df.kuvvet_N.iloc[0] == 0, n


@pytest.mark.parametrize("tag, lo, hi", [("r3.18", 23e3, 25.5e3), ("r1.52", 27e3, 28e3), ("r6.35", 19.5e3, 22.5e3)])
def test_peaks(tag, lo, hi):
    for k in ("test1", "test2"):
        assert lo <= _curve(f"AP50_{tag}_{k}.csv").kuvvet_N.max() <= hi
