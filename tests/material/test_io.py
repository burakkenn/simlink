import numpy as np
import pandas as pd
import pytest

from materialfit.io import load_table, to_engineering
from material.synthetic import make_curve


def test_semicolon_decimal_comma_csv(tmp_path):
    p = tmp_path / "d.csv"
    p.write_text("strain;stress\n0,001;200,5\n0,002;401,0\n", encoding="utf-8")
    df = load_table(str(p), "d.csv")
    assert np.allclose(df["strain"], [0.001, 0.002])
    assert np.allclose(df["stress"], [200.5, 401.0])


def test_xlsx_roundtrip(tmp_path):
    p = tmp_path / "d.xlsx"
    src = pd.DataFrame({"F": [0.0, 100.0], "dL": [0.0, 0.01]})
    src.to_excel(p, index=False)
    df = load_table(str(p), "d.xlsx")
    assert np.allclose(df["F"], src["F"]) and np.allclose(df["dL"], src["dL"])


def test_load_from_file_like(tmp_path):
    import io
    buf = io.BytesIO(b"a,b\n1,2\n3,4\n")
    df = load_table(buf, "x.csv")
    assert list(df.columns) == ["a", "b"] and df["b"].tolist() == [2, 4]


def test_force_extension_conversion():
    df = pd.DataFrame({"F": [0.0, 7850.0], "ext": [0.0, 0.05]})
    c = to_engineering(df, "force_extension", "ext", "F", A0=78.5, L0=50.0)
    assert np.allclose(c.stress, [0.0, 100.0])
    assert np.allclose(c.strain, [0.0, 0.001])


def test_missing_A0_raises():
    df = pd.DataFrame({"F": [0.0, 1.0], "ext": [0.0, 0.1]})
    with pytest.raises(ValueError):
        to_engineering(df, "force_extension", "ext", "F", A0=None, L0=50.0)


def test_percent_strain_converted():
    df = pd.DataFrame({"e": [0.0, 10.0, 25.0], "s": [0.0, 300.0, 400.0]})
    c = to_engineering(df, "stress_strain", "e", "s")
    assert c.strain.max() == pytest.approx(0.25)
    assert len(c.warnings) == 1


def test_truncates_after_fracture():
    strain, stress = make_curve(after_fracture=True)
    df = pd.DataFrame({"e": strain, "s": stress})
    c = to_engineering(df, "stress_strain", "e", "s")
    assert c.stress[-1] > 0.1 * c.stress.max()
    assert any("Kopma" in w for w in c.warnings)


def test_clean_curve_has_no_warnings():
    strain, stress = make_curve()
    df = pd.DataFrame({"e": strain, "s": stress})
    c = to_engineering(df, "stress_strain", "e", "s")
    assert c.warnings == [] and len(c.strain) == len(strain)


def test_metadata_lines_before_header(tmp_path):
    p = tmp_path / "m.csv"
    p.write_text("Numune: A1\nTarih: 01.12.2026\nKuvvet (N);Uzama (mm)\n10,5;0,01\n20,25;0,02\n", encoding="utf-8")
    df = load_table(str(p), "m.csv")
    assert list(df.columns) == ["Kuvvet (N)", "Uzama (mm)"]
    assert np.allclose(df["Kuvvet (N)"], [10.5, 20.25])


def test_units_row_after_header(tmp_path):
    p = tmp_path / "u.csv"
    p.write_text("Kuvvet;Uzama\nN;mm\n10,5;0,01\n30;0,02\n", encoding="utf-8")
    df = load_table(str(p), "u.csv")
    assert list(df.columns) == ["Kuvvet (N)", "Uzama (mm)"]
    assert np.allclose(df["Kuvvet (N)"], [10.5, 30.0]) and np.allclose(df["Uzama (mm)"], [0.01, 0.02])


def test_thousands_separator(tmp_path):
    p = tmp_path / "t.csv"
    p.write_text("F;dL\n1.234,5;0,01\n2.000,0;0,02\n", encoding="utf-8")
    df = load_table(str(p), "t.csv")
    assert np.allclose(df["F"], [1234.5, 2000.0])


def test_excel_text_cells_with_decimal_comma(tmp_path):
    p = tmp_path / "x.xlsx"
    pd.DataFrame({"F": ["10,5", "20,5"], "dL": ["0,01", "0,02"]}).to_excel(p, index=False)
    df = load_table(str(p), "x.xlsx")
    assert np.allclose(df["F"], [10.5, 20.5]) and np.allclose(df["dL"], [0.01, 0.02])


def test_no_numeric_data_gives_turkish_error(tmp_path):
    p = tmp_path / "e.csv"
    p.write_text("a;b\nx;y\n", encoding="utf-8")
    with pytest.raises(ValueError, match="sayısal"):
        load_table(str(p), "e.csv")


def test_guess_columns_with_time_column():
    from materialfit.io import guess_columns
    assert guess_columns(["Zaman (s)", "Kuvvet (N)", "Uzama (mm)"]) == (2, 1)
    assert guess_columns(["a", "b"]) == (0, 1)


def test_junk_after_fracture_does_not_trigger_percent():
    strain, stress = make_curve()
    strain = np.append(strain, [5.0])
    stress = np.append(stress, [1.0])
    c = to_engineering(pd.DataFrame({"e": strain, "s": stress}), "stress_strain", "e", "s")
    assert c.strain.max() < 1.0
    assert not any("yüzde" in w for w in c.warnings)


def test_negative_stress_rejected():
    import numpy as np
    e = np.linspace(0, 0.1, 300)
    with pytest.raises(ValueError, match="pozitif"):
        to_engineering(pd.DataFrame({"e": e, "s": -200_000 * e}), "stress_strain", "e", "s")

