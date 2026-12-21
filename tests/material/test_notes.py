import numpy as np
import pandas as pd
import pytest

from materialfit.elastic import fit_modulus
from materialfit.io import CurveData, load_table, to_engineering
from materialfit.notes import InputError, Note
from materialfit.pipeline import analyze
from material.synthetic import make_curve


def _curve(mode="stress_strain", scale=1.0, **kw):
    s, t = make_curve(**kw)
    return to_engineering(pd.DataFrame({"e": s * scale, "s": t}), mode, "e", "s")


def _by(notes, text):
    return [n for n in notes if text in n]


def test_note_is_str_with_defaults():
    n = Note("x")
    assert n == "x" and n.kind == "uyarı" and n.area == "genel"


def test_cut_and_percent_notes_are_info():
    c = _curve(scale=100.0, after_fracture=True)
    notes = _by(c.warnings, "Kopma sonrası veri kesildi.") + _by(c.warnings, "yüzde")
    assert len(notes) == 2
    assert all(n.kind == "bilgi" and n.area == "genel" for n in notes)


def test_extrapolation_notes_area():
    notes = _by(analyze(_curve()).warnings, "tahmin")
    assert notes and all(n.area == "uzatma" for n in notes)
    z = _by(analyze(_curve(), reduction_area=0.01).warnings, "Z kullanılmadı")
    assert z and z[0].area == "uzatma" and z[0].kind == "uyarı"


@pytest.mark.parametrize("kw,field", [({"A0": None, "L0": 50}, "A0"), ({"A0": 10, "L0": 0}, "L0")])
def test_area_length_fields(kw, field):
    df = pd.DataFrame({"x": [0.0, 1.0, 2.0], "y": [0.0, 10.0, 20.0]})
    with pytest.raises(InputError) as ei:
        to_engineering(df, "force_extension", "x", "y", **kw)
    assert ei.value.field == field


def test_other_input_errors():
    with pytest.raises(InputError) as ei:
        analyze(_curve(), nu=0.5)
    assert ei.value.field == "nu"
    short = CurveData(strain=np.linspace(0, 0.01, 10), stress=np.linspace(0, 100, 10))
    with pytest.raises(InputError) as ei:
        analyze(short)
    assert ei.value.field == "columns"
    with pytest.raises(InputError) as ei:
        load_table(b"abc\ndef\n", "a.csv")
    assert ei.value.field == "file"
    c = _curve()
    with pytest.raises(InputError) as ei:
        fit_modulus(c.strain, c.stress, (1e9, 2e9))
    assert ei.value.field == "range"
