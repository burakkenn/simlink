"""Column names from multi-row headers, and column/mode guesses for German and English exports."""
import pytest

from materialfit.io import guess_columns, guess_continuation, guess_mode, load_table
from materialfit.units import column_unit

DATA = "\n".join(f"{i * 1e-4},{i * 2.0},{i * 1.1e-4},{i * 1.9}" for i in range(40))


def test_name_unit_and_tag_rows_are_combined():
    text = ("Eng. Strain,Eng. Stress,Eng. Strain,Eng. Stress\n"
            ",MPa,,MPa\n"
            "25C,25C,300C,300C\n"
            ",,,\n" + DATA)
    df = load_table(text.encode(), "e.csv")
    assert list(df.columns) == ["Eng. Strain 25C", "Eng. Stress 25C (MPa)",
                                "Eng. Strain 300C", "Eng. Stress 300C (MPa)"]
    assert column_unit(df.columns[1]).kind == "stress"


def test_units_row_with_a_word_in_it():
    text = ("Tensile curve with unloadings\n\n"
            "Axial Count;Axial Strain;Axial Stress recounted\n"
            "segments;mm/mm;MPa\n" + "\n".join(f"0;{i * 1e-4};{i * 2.0}" for i in range(40)))
    df = load_table(text.encode(), "c.csv")
    assert list(df.columns) == ["Axial Count (segments)", "Axial Strain (mm/mm)",
                                "Axial Stress recounted (MPa)"]
    assert column_unit(df.columns[1]).kind == "strain"


def test_plain_header_unchanged():
    df = load_table(("Kuvvet (N);Uzama (mm)\n" + "\n".join(f"{i};{i * 0.01}" for i in range(30))).encode(), "a.csv")
    assert list(df.columns) == ["Kuvvet (N)", "Uzama (mm)"]


@pytest.mark.parametrize("cols, guess, mode", [
    (["Zeit (sec)", "Weg (mm)", "Kraft (kN)", "Dehnung (%)", "Spannung (MPa)"], (3, 4), "stress_strain"),
    (["Zeit (s)", "Kraft (kN)", "Längenänderung (mm)"], (2, 1), "force_extension"),
    (["Time (sec)", "Crosshead separation (mm)", "Load (kN)", "Extensometer elongation (%)"], (3, 2),
     "force_extension"),
    (["Time (s)", "Force (N)", "Position (mm)"], (2, 1), "force_extension"),
    (["Axial Count (segments)", "Axial Strain (mm/mm)", "Axial Stress recounted (MPa)"], (1, 2),
     "stress_strain"),
    (["Eng. Strain 25C", "Eng. Stress 25C (MPa)", "Eng. Strain 300C", "Eng. Stress 300C (MPa)"], (0, 1),
     "stress_strain"),
    (["Kuvvet (N)", "Uzama (mm)"], (1, 0), "force_extension"),
    (["Zaman (s)", "Kuvvet (N)", "Uzama (mm)"], (2, 1), "force_extension"),
    (["Strain (%)", "Stress (MPa)"], (0, 1), "stress_strain"),
])
def test_guesses(cols, guess, mode):
    xi, yi = guess_columns(cols)
    assert (xi, yi) == guess
    assert guess_mode(cols, yi) == mode


def test_german_crosshead_is_the_continuation():
    cols = ["Zeit (sec)", "Weg (mm)", "Kraft (kN)", "Dehnung (%)", "Spannung (MPa)"]
    assert guess_continuation(cols, guess_columns(cols)) == 1


def test_extensometer_beats_plain_uzama():
    """Shimadzu export: 'Uzama' is the crosshead, 'Ext.1' the (video) extensometer."""
    cols = ["Zaman (sec)", "Kuvvet (N)", "Uzama (mm)", "Ext.1 (mm)"]
    xi, yi = guess_columns(cols)
    assert (xi, yi) == (3, 1)
    assert guess_continuation(cols, (xi, yi)) == 2  # the crosshead carries on if the extensometer stops


def test_one_length_column_is_still_chosen():
    cols = ["Zaman (s)", "Kuvvet (N)", "Uzama (mm)"]
    assert guess_columns(cols) == (2, 1)
    assert guess_continuation(cols, (2, 1)) is None


def test_title_above_header_is_not_taken_as_names():
    import io as _io
    import openpyxl
    wb = openpyxl.Workbook(); ws = wb.active
    ws.append([]); ws.append([None, None, "TR_Grup_8__51Cr"])
    ws.append([None, None, "Zaman", "Kuvvet", "Uzama", "Ext.1"])
    ws.append([None, None, "sec", "N", "mm", "mm"])
    for k in range(40):
        ws.append([None, None, k * 0.05, 50.0 + 100 * k, 0.004 * k, 0.0005 * k])
    buf = _io.BytesIO(); wb.save(buf)
    df = load_table(buf.getvalue(), "grup.xlsx")
    assert list(df.columns) == ["Zaman (sec)", "Kuvvet (N)", "Uzama (mm)", "Ext.1 (mm)"]


@pytest.mark.parametrize("cols, x", [
    (["Time (s)", "Extension (mm)", "Load (N)", "Strain (Exten.) (%)"], 3),   # Instron: Extension is the crosshead
    (["Zeit (s)", "Kraft (kN)", "Weg (mm)", "Extensometer (mm)"], 3),
    (["Zaman (s)", "Kuvvet (N)", "Uzama (mm)", "Ekstansometre (mm)"], 3),
])
def test_extensometer_names(cols, x):
    assert guess_columns(cols)[0] == x
