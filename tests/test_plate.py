import pytest

from simlink.references import kt_net_heywood
from simlink.templates.plate import PLATE

BASE = {p.name: p.default for p in PLATE.params}


def test_params_and_defaults():
    assert BASE == {"W": 50, "L": 200, "t": 5, "d": 10, "F": 10000, "E": 210000, "nu": 0.3}
    assert PLATE.main_output == "kt_net" and PLATE.tolerance == 0.03 and PLATE.key == "plate"


def test_validate():
    assert PLATE.validate(BASE) is None
    assert "delik" in PLATE.validate({**BASE, "d": 50})
    assert "delik" in PLATE.validate({**BASE, "d": 0})
    assert PLATE.validate({**BASE, "L": 90}) is not None
    assert PLATE.validate({**BASE, "t": 0}) is not None
    assert PLATE.validate({**BASE, "nu": 0.5}) is not None


def test_reference():
    assert PLATE.reference(BASE) == pytest.approx(kt_net_heywood(10, 50))


def test_explanation():
    for word in ("çeyrek simetri", "PLANE183", "düzlem gerilme"):
        assert word in PLATE.explanation_md


@pytest.mark.mapdl
def test_plate_matches_heywood():
    from simlink.session import start_mapdl
    m = start_mapdl()
    try:
        o0 = PLATE.solve(m, BASE, 0)
        o1 = PLATE.solve(m, BASE, 1)
    finally:
        m.exit()
    ref = kt_net_heywood(10, 50)
    assert abs(o1["kt_net"] - ref) / ref < 0.03
    assert abs(o1["kt_net"] - o0["kt_net"]) / o0["kt_net"] < 0.02
    assert o1["sigma_net"] == pytest.approx(10000 / (40 * 5))
    assert o1["u_end"] > 0
    assert 0 < o0["n_elem"] < o1["n_elem"]


@pytest.mark.mapdl
def test_plate_pictures(tmp_path):
    from simlink.session import start_mapdl
    m = start_mapdl()
    try:
        PLATE.solve(m, BASE, 1)
        got = PLATE.save_pictures(m, BASE, tmp_path, 1)
    finally:
        m.exit()
    assert got == {"vonmises": "case_001_vonmises.png", "deform": "case_001_deform.png"}
    for name in got.values():
        assert (tmp_path / name).stat().st_size > 10_000
