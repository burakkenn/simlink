from pathlib import Path

import numpy as np
import pytest

from simlink.materials import COLS, material_from_csv, material_from_test

SAMPLE = Path(__file__).resolve().parents[2] / "materialfit" / "samples" / "ornek_celik.csv"


def test_from_test_file():
    m = material_from_test(SAMPLE, "force_extension", "Uzama (mm)", "Kuvvet (N)", nu=0.3, A0=78.5, L0=50)
    assert m.E == pytest.approx(200000, rel=0.02)
    assert m.nu == 0.3 and list(m.table.columns) == COLS
    assert m.table.iloc[0, 0] == 0.0 and (np.diff(m.table.iloc[:, 0]) > 0).all()
    assert m.eng_strain is not None and len(m.eng_strain) == len(m.eng_stress) > 20
    assert "ornek_celik" in m.source


def test_brittle_raises(tmp_path):
    e = np.linspace(0, 0.002, 60)
    f = tmp_path / "gevrek.csv"
    f.write_text("Gerinim;Gerilme\n" + "\n".join(f"{a:.6f};{200000 * a:.3f}" for a in e) + "\n0.00201;1\n",
                 encoding="utf-8")
    with pytest.raises(ValueError, match="akma noktası"):
        material_from_test(f, "stress_strain", "Gerinim", "Gerilme", nu=0.3)


def test_from_csv(tmp_path):
    f = tmp_path / "wb.csv"
    f.write_text("Plastic Strain [-],Stress [MPa]\n0,300\n0.01,350\n0.05,420\n", encoding="utf-8")
    m = material_from_csv(f, E=200000, nu=0.29)
    assert m.E == 200000 and m.nu == 0.29 and m.eng_strain is None and m.eng_stress is None
    assert m.table.shape == (3, 2) and m.table.iloc[2, 1] == 420


def test_from_csv_bad_headers(tmp_path):
    f = tmp_path / "bad.csv"
    f.write_text("a,b\n0,300\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Plastic Strain"):
        material_from_csv(f, E=200000, nu=0.3)


def test_from_csv_not_increasing(tmp_path):
    f = tmp_path / "wb.csv"
    f.write_text("Plastic Strain [-],Stress [MPa]\n0,300\n0.01,290\n", encoding="utf-8")
    with pytest.raises(ValueError, match="artan"):
        material_from_csv(f, E=200000, nu=0.3)


def test_corrupt_xlsx_gives_turkish_valueerror(tmp_path):
    f = tmp_path / "bozuk.xlsx"
    f.write_bytes(b"not a zip")
    with pytest.raises(ValueError, match="okunamadı"):
        material_from_test(f, "stress_strain", "a", "b", nu=0.3)
    from simlink.materials import read_columns
    with pytest.raises(ValueError, match="okunamadı"):
        read_columns(f)


@pytest.mark.parametrize("bad", ["inf", "", "nan"])
def test_from_csv_rejects_infinite_or_empty_values(tmp_path, bad):
    f = tmp_path / "wb.csv"
    f.write_text(f"Plastic Strain [-],Stress [MPa]\n0,300\n0.01,350\n0.05,{bad}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="boş ya da sonsuz"):
        material_from_csv(f, E=200000, nu=0.3)


@pytest.mark.parametrize("rows, match", [("0,300\n0.1,bad\n", "sayı olmayan"), ("", "Tablo boş"), ("0,300\n0.1,\n", "boş ya da sonsuz")])
def test_from_csv_bad_cells_are_explained(tmp_path, rows, match):
    f = tmp_path / "wb.csv"
    f.write_text("Plastic Strain [-],Stress [MPa]\n" + rows, encoding="utf-8")
    with pytest.raises(ValueError, match=match):
        material_from_csv(f, E=200000, nu=0.3)
