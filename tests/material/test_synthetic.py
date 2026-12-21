import numpy as np

from material.synthetic import make_curve, rp02_true_value


def test_curve_is_monotonic_elastic_start():
    strain, stress = make_curve()
    ratio = stress[1:10] / strain[1:10]
    assert np.allclose(ratio, 200_000.0, rtol=0.005)


def test_max_stress_before_end():
    strain, stress = make_curve()
    assert int(np.argmax(stress)) < len(stress) - 1


def test_after_fracture_tail():
    strain, stress = make_curve(after_fracture=True)
    assert np.all(stress[-20:] < 5.0)


def test_rp02_true_value_is_above_sigma0():
    v = rp02_true_value(200_000.0, 300.0, 600.0, 0.4)
    assert 300.0 < v < 360.0
