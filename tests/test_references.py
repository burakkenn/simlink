import pytest

from simlink.references import elastic_force, kt_net_heywood


def test_kt_small_hole_tends_to_three():
    assert kt_net_heywood(0.0001, 1.0) == pytest.approx(3.0, abs=1e-3)


def test_kt_half_width():
    assert kt_net_heywood(0.5, 1.0) == pytest.approx(2.125)


@pytest.mark.parametrize("d, W", [(1.0, 1.0), (2.0, 1.0), (0.0, 1.0), (-1.0, 1.0)])
def test_kt_invalid(d, W):
    with pytest.raises(ValueError):
        kt_net_heywood(d, W)


def test_elastic_force():
    assert elastic_force(200000, 100, 0.05, 50) == pytest.approx(20000)
