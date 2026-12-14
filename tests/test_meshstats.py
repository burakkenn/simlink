import pytest

from simlink.meshstats import change_pct, next_seconds, richardson


def test_change_pct():
    assert change_pct(100.0, 103.1) == pytest.approx(3.1)
    assert change_pct(0.0, 1.0) is None and change_pct(None, 1.0) is None and change_pct(1.0, None) is None


def test_richardson_recovers_known_limit_2d():
    # f = 10 + 4 h^2, h halves each step (2D: elements x4)
    h = [1.0, 0.5, 0.25]
    f = [10 + 4 * x ** 2 for x in h]
    assert richardson(f, [100, 400, 1600], 2) == pytest.approx(10.0, rel=1e-9)


def test_richardson_uneven_ratio_3d():
    # f = 5 - 2 h, element counts follow h^-3 with uneven steps
    h = [1.0, 0.7, 0.45]
    f = [5 - 2 * x for x in h]
    n = [round(1000 / x ** 3) for x in h]
    assert richardson(f, n, 3) == pytest.approx(5.0, rel=1e-3)


def test_richardson_none_when_oscillating_or_short():
    assert richardson([10, 11, 10.5], [100, 400, 1600], 2) is None
    assert richardson([10, 11], [100, 400], 2) is None
    assert richardson([10, 11, 11], [100, 400, 1600], 2) is None
    assert richardson([10, 11, 11.5], [100, None, 1600], 2) is None


def test_richardson_uses_last_three():
    h = [2.0, 1.0, 0.5, 0.25]
    f = [3 + x ** 2 for x in h]
    assert richardson(f, [25, 100, 400, 1600], 2) == pytest.approx(3.0, rel=1e-9)


def test_next_seconds():
    mesh = [{"n_elem": 400, "seconds": 2.0}, {"n_elem": 1600, "seconds": 8.0}]
    assert next_seconds(mesh) == pytest.approx(8.0 * 4 ** 1.2)
    assert next_seconds(mesh[:1]) is None
    assert next_seconds([{"n_elem": 400}, {"n_elem": 1600}]) is None


def test_richardson_none_when_change_grows():
    assert richardson([10, 10.1, 10.5], [100, 400, 1600], 2) is None


def test_richardson_uneven_ratios_never_raise():
    # r21 far bigger than r32: the fixed-point iteration diverged here; f = 100 - 2000/N has the limit 100
    n = [100, 1600, 2600]
    assert richardson([100 - 2000 / x for x in n], n, 2) == pytest.approx(100.0, rel=1e-9)
    n = [100, 400, 650]
    assert richardson([100 - 2000 / x for x in n], n, 2) == pytest.approx(100.0, rel=1e-9)
    assert richardson([0, 1.01, 2], [100, 10000, 10100], 2) is None  # no positive order fits
