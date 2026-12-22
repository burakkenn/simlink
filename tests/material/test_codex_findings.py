"""Inputs that once gave a wrong value without a word (found by an outside review of the calculations)."""
import io as sio

import numpy as np
import pytest

from materialfit import io
from materialfit.elastic import fixed_modulus, offset_yield
from materialfit.pipeline import analyze


def tables(text):
    return io.load_tables(sio.BytesIO(text.encode()), "a.csv")


CURVE = "Extension (mm);Load (N)\n" + "\n".join(f"{i * .01:.2f};{i * 40}" for i in range(100))


def test_the_second_column_of_a_name_keeps_its_unit():
    assert io.column_unit("Load (kN) (2)").factor == 1000
    assert io.column_unit("Load (2)") is None


@pytest.mark.parametrize("line, key, value", [
    ("Area (in²) = 0.1", "A0", 64.516), ("Area = 0.1 in²", "A0", 64.516), ("Gauge length (in): 2", "L0", 50.8), ("Area = 12", "A0", 12)])
def test_a_size_in_one_cell_is_read_in_its_unit(line, key, value):
    assert tables(f"{line}\n\n{CURVE}")[0].attrs[key] == pytest.approx(value)


def test_every_specimen_of_a_file_keeps_its_own_size():
    got = [d.attrs for d in tables(f"A0;10\nL0;50\n{CURVE}\n\nA0;20\n{CURVE}")]
    assert got == [{"A0": 10, "L0": 50}, {"A0": 20, "L0": 50}]


def test_a_blank_last_cell_in_the_first_reading_does_not_cost_the_column():
    d = tables("Crosshead (mm);Load (N);Extensometer (mm)\n0;0;\n" + "\n".join(f"{i * .001:.3f};{i * 20};{i * .0005:.4f}" for i in range(1, 101)))[0]
    assert list(d.columns) == ["Crosshead (mm)", "Load (N)", "Extensometer (mm)"]
    assert len(d) == 101


def test_a_brittle_fracture_is_no_yielding():
    e = np.linspace(0, .004, 41)
    a = analyze(io.CurveData(strain=np.r_[e, .0041, .0043], stress=np.r_[e * 2e5, 200, 90], warnings=[]))
    assert a.yld is None and len(a.table) == 0
    assert a.props.uts == pytest.approx(800)


def test_a_yield_drop_still_gives_the_yield():
    e = np.linspace(0, .002, 21)
    x, y = np.r_[e, .0022, np.linspace(.003, .03, 28)], np.r_[e * 2e5, 330, np.full(28, 330.)]
    assert offset_yield(x, y, fixed_modulus(x, y, 2e5)).rp02 == pytest.approx(330, rel=.01)
