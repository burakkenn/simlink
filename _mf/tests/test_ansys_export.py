import numpy as np
import pytest

from materialfit.ansys_export import apdl_snippet, multilinear_table, workbench_csv


def _data():
    ep = np.concatenate([[0.0], np.linspace(0.0005, 0.2, 400)])
    sp = 350 + 600 * ep**0.4
    sp[0] = 350.0
    return ep, sp


def test_table_starts_at_zero_and_monotonic():
    t = multilinear_table(*_data())
    assert t.iloc[0, 0] == 0.0 and t.iloc[0, 1] == pytest.approx(350.0)
    assert np.all(np.diff(t.iloc[:, 0]) > 0) and np.all(np.diff(t.iloc[:, 1]) > 0)


def test_table_max_points():
    assert len(multilinear_table(*_data())) <= 25


def test_table_drops_non_increasing_stress():
    ep = np.array([0.0, 0.01, 0.02, 0.03])
    sp = np.array([300.0, 320.0, 319.0, 340.0])
    t = multilinear_table(ep, sp)
    assert np.all(np.diff(t.iloc[:, 1]) > 0)


def test_csv_header_and_decimal():
    text = workbench_csv(multilinear_table(*_data()))
    lines = text.splitlines()
    assert lines[0] == "Plastic Strain [-],Stress [MPa]"
    assert ";" not in text and "." in lines[2]


def test_apdl_snippet_lines():
    t = multilinear_table(*_data())
    s = apdl_snippet(200000.0, 0.3, t)
    assert "MP,EX,1,200000" in s and "MP,PRXY,1,0.3" in s
    assert f"TB,PLAS,1,1,{len(t)},MISO" in s
    assert s.count("TBPT,DEFI,") == len(t)
    assert s.startswith("! Units: N, mm, MPa")


def test_apdl_without_plasticity_table():
    import pandas as pd
    s = apdl_snippet(200000.0, 0.3, pd.DataFrame(columns=["Plastic Strain [-]", "Stress [MPa]", "Kaynak"]))
    assert "MP,EX,1,200000" in s and "TB,PLAS" not in s and "TBPT" not in s
