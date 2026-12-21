"""A0 and L0 read from the specimen information that machines write above the data."""
import math

import pytest

from materialfit.io import load_tables
from material.test_blocks import shimadzu

DATA = "\n".join(f"{i * 0.1}\t{i * 0.05}\t{i * 0.2}" for i in range(40))


def test_bam_lis_header():
    text = ("Probenbezeichnung\t\t\t\tB_01\n"
            "Probenquerschnitt\t\t\tmm²\t19,695\n"
            "Prüftemperatur\t\t\t°C\t26\n"
            "Anfangsmesslänge\t\t\tmm\t25\n"
            "[Daten]\nZeit\tWeg\tKraft\nsec\tmm\tkN\n" + DATA)
    df = load_tables(text.encode("cp1252"), "b.lis")[0]
    assert df.attrs["A0"] == pytest.approx(19.695)
    assert df.attrs["L0"] == pytest.approx(25)


def test_shimadzu_sizes_table_per_specimen():
    dfs = load_tables(shimadzu(3), "t.csv")
    assert [d.attrs["A0"] for d in dfs] == pytest.approx([10.25] * 3)
    assert [d.attrs["L0"] for d in dfs] == pytest.approx([50.0] * 3)


def test_diameter_and_colon_style():
    text = "Specimen: R1\nDiameter: 6 mm\nGauge length = 30 mm\nStrain (%);Load (N)\n" + "\n".join(
        f"{i * 0.1};{i * 50}" for i in range(40))
    df = load_tables(text.encode(), "r.csv")[0]
    assert df.attrs["A0"] == pytest.approx(math.pi * 36 / 4)
    assert df.attrs["L0"] == pytest.approx(30)


def test_units_are_converted():
    text = "Cross-section area;0,1963;cm²\nL0;5;cm\nStrain (%);Load (N)\n" + "\n".join(
        f"{i * 0.1};{i * 50}" for i in range(40))
    df = load_tables(text.encode(), "c.csv")[0]
    assert df.attrs["A0"] == pytest.approx(19.63)
    assert df.attrs["L0"] == pytest.approx(50)


def test_turkish_width_thickness():
    text = "Genişlik (mm);12,5\nKalınlık (mm);2\nÖlçü boyu (mm);50\nUzama (mm);Kuvvet (N)\n" + "\n".join(
        f"{i * 0.01};{i * 50}" for i in range(40))
    df = load_tables(text.encode(), "t.csv")[0]
    assert df.attrs["A0"] == pytest.approx(25)
    assert df.attrs["L0"] == pytest.approx(50)


def test_nothing_known_gives_nothing():
    text = "Calc. at Entire Areas;1;2\nStrain (%);Stress (MPa)\n" + "\n".join(f"{i * 0.1};{i * 3}" for i in range(40))
    df = load_tables(text.encode(), "n.csv")[0]
    assert "A0" not in df.attrs and "L0" not in df.attrs


def test_api_uses_them_as_defaults(tmp_path):
    from material.test_api_analyze import make_client
    c = make_client(tmp_path)
    j = c.post("/api/mat/load", files={"file": ("t.csv", shimadzu(2))}).json()
    assert j["defaults"] == {"A0": pytest.approx(10.25), "L0": pytest.approx(50.0)}
    assert j["defaults_from_file"] is True
    assert j["more"][0]["defaults"]["A0"] == pytest.approx(10.25)
    plain = c.post("/api/mat/sample").json()
    assert plain["defaults_from_file"] is False
