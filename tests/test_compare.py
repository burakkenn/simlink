import pytest

from simlink.compare import read_test_curve


def _f(tmp_path, rows):
    p = tmp_path / "t.csv"
    p.write_text("uzama_mm,kuvvet_N\n" + "\n".join(f"{x},{y}" for x, y in rows) + "\n", encoding="utf-8")
    return p


def test_small_backward_step_is_noise(tmp_path):
    rows = [(0, 0), (0.5, 100), (0.499, 101), (1.0, 120), (2.0, 125)]
    c = read_test_curve(_f(tmp_path, rows), "uzama_mm", "kuvvet_N")
    xs = [x for x, _ in c["points"]]
    assert xs == sorted(xs) and len(xs) == 5


def test_springback_after_fracture_is_cut(tmp_path):
    rows = [(0, 0), (1, 100), (2, 110), (2.5, 50), (2.6, 5), (1.0, 0), (0.9, 0)]
    c = read_test_curve(_f(tmp_path, rows), "uzama_mm", "kuvvet_N")
    assert c["points"][-1] == [2.6, 5.0]


def test_real_decrease_still_rejected(tmp_path):
    with pytest.raises(ValueError, match="azal"):
        read_test_curve(_f(tmp_path, [(0, 0), (2, 50), (1, 60), (3, 70)]), "uzama_mm", "kuvvet_N")


def test_negative_forces_rejected_readably(tmp_path):
    with pytest.raises(ValueError, match="pozitif"):
        read_test_curve(_f(tmp_path, [(0, 0), (1, -50), (2, -60)]), "uzama_mm", "kuvvet_N")


def test_units_in_the_header_are_converted(tmp_path):
    p = tmp_path / "t.csv"
    p.write_text("Uzama [in],F [kN]\n0,0\n0.1,40\n1,49\n", encoding="utf-8")
    assert read_test_curve(p, "Uzama [in]", "F [kN]")["points"][-1] == pytest.approx([25.4, 49000.0])
    with pytest.raises(ValueError, match="kuvvet değil"):
        read_test_curve(p, "Uzama [in]", "Uzama [in]")


def test_only_the_missing_column_is_named(tmp_path):
    with pytest.raises(ValueError, match="'yok' sütunu yok"):
        read_test_curve(_f(tmp_path, [(0, 0), (1, 5)]), "uzama_mm", "yok")


def test_the_extensometer_springing_back_in_the_broken_reading_is_left_out(tmp_path):
    f = tmp_path / "t.csv"
    f.write_text("Extension (mm);Load (N)\n0;0\n1;10000\n1.2;9500\n0.2;0\n", encoding="utf-8")
    assert read_test_curve(f, "Extension (mm)", "Load (N)")["points"] == [[0, 0], [1, 10000], [1.2, 9500]]


def test_swapped_or_falling_columns_are_refused_however_small_the_steps(tmp_path):
    import numpy as np
    x = np.linspace(0, 1.5, 500)
    f = np.r_[np.linspace(0, 10000, 300), np.linspace(10000, 5000, 200)]
    p = tmp_path / "a.csv"
    p.write_text("dl;F\n" + "\n".join(f"{a};{b}" for a, b in zip(x, f)), encoding="utf-8")
    assert len(read_test_curve(p, "dl", "F")["points"]) == 500
    with pytest.raises(ValueError, match="azalıyor"):
        read_test_curve(p, "F", "dl")
    with pytest.raises(ValueError, match="farklı sütun"):
        read_test_curve(p, "dl", "dl")
    p.write_text("dl;F\n" + "\n".join(f"{-a};{b}" for a, b in zip(x, f)), encoding="utf-8")
    with pytest.raises(ValueError, match="azalıyor"):
        read_test_curve(p, "dl", "F")
