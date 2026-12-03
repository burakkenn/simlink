import pytest

from simlink.sweep import ParamSpec, grid


def test_single_sweep():
    cases = grid({"W": 50, "d": 5}, {"d": (5, 25, 5)})
    assert [c["d"] for c in cases] == [5, 10, 15, 20, 25]
    assert all(c["W"] == 50 for c in cases)


def test_two_param_grid():
    cases = grid({"W": 50, "d": 5, "t": 5}, {"d": (5, 15, 3), "t": (2, 4, 2)})
    assert len(cases) == 6
    assert {(c["d"], c["t"]) for c in cases} == {(5, 2), (5, 4), (10, 2), (10, 4), (15, 2), (15, 4)}


def test_one_step_uses_start_and_no_sweep_is_one_case():
    assert grid({"d": 5}, {"d": (7, 99, 1)}) == [{"d": 7}]
    assert grid({"d": 5}, {}) == [{"d": 5}]


def test_three_params_rejected():
    with pytest.raises(ValueError):
        grid({"a": 1, "b": 1, "c": 1}, {"a": (1, 2, 2), "b": (1, 2, 2), "c": (1, 2, 2)})


def test_unknown_or_bad_steps_rejected():
    with pytest.raises(ValueError):
        grid({"a": 1}, {"zz": (1, 2, 2)})
    with pytest.raises(ValueError):
        grid({"a": 1}, {"a": (1, 2, 0)})


def test_paramspec_fields():
    p = ParamSpec("d", "Delik çapı", "mm", 10.0, 1.0, 500.0)
    assert (p.name, p.unit, p.default) == ("d", "mm", 10.0)
