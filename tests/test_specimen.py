import pytest

from simlink.specimen import FLAT, MISSING, Specimen, prefill


def test_area_round_and_flat():
    assert Specimen(D=10).area() == pytest.approx(78.54, abs=0.01)
    assert Specimen(shape="flat", width=20, thickness=5).area() == 100
    assert Specimen(shape="flat", width=20).area() is None
    assert Specimen().area() is None


def test_validate_rejects_non_positive():
    assert Specimen(D=10, L0=50).validate() is None
    assert "D" in Specimen(D=-1).validate()
    assert Specimen(shape="flat", width=0, thickness=2).validate() is not None


def test_prefill_tensile_round():
    fills, missing = prefill("tensile", Specimen(D=10, L0=50), E=200000, nu=0.3)
    assert fills == {"D": 10, "L0": 50}
    assert missing == {"Lc": MISSING, "R": MISSING, "Dg": MISSING}


def test_prefill_tensile_flat():
    fills, missing = prefill("tensile", Specimen(shape="flat", width=20, thickness=5, L0=80, R=12), E=None, nu=None)
    assert fills == {"L0": 80, "R": 12}
    assert missing == {"D": FLAT, "Lc": MISSING, "Dg": MISSING}


def test_prefill_plate_material():
    assert prefill("plate", Specimen(D=10), E=205000, nu=0.29) == ({"E": 205000, "nu": 0.29}, {})
    assert prefill("plate", None, E=None, nu=None) == ({}, {})


def test_prefill_no_specimen():
    assert prefill("tensile", None, E=200000, nu=0.3) == ({}, {})


def test_prefill_notched():
    from simlink.specimen import Notch, prefill_notched
    fills, missing = prefill_notched(Notch(D=12.7, d=6.35, r=3.18, Le=25.4), pull=1.07)
    assert fills == {"D": 12.7, "d": 6.35, "r": 3.18, "Le": 25.4, "pull": 1.07}
    assert missing == {"Lc": MISSING, "R": MISSING, "Dg": MISSING}
    fills, missing = prefill_notched(Notch(D=12.7, d=None, r=None, Le=None), pull=None)
    assert fills == {"D": 12.7} and missing == {"d": MISSING, "r": MISSING, "Le": MISSING, "pull": MISSING,
                                                "Lc": MISSING, "R": MISSING, "Dg": MISSING}
    assert prefill_notched(None, None) == ({}, {})
    assert prefill_notched(None, 1.0) == ({"pull": 1.0}, {"D": MISSING, "d": MISSING, "r": MISSING, "Le": MISSING,
                                                          "Lc": MISSING, "R": MISSING, "Dg": MISSING})
