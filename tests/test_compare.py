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
