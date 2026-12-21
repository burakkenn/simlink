"""Extensometer drop-out, column units and the percent guess (design: 2026-12-06-saglam-girdi)."""
import numpy as np
import pandas as pd
import pytest

from materialfit.dropout import find_dropout, stitch
from materialfit.io import to_engineering
from materialfit.notes import InputError
from materialfit.pipeline import analyze
from materialfit.units import column_unit
from tests.synthetic import make_curve

E, A0, L0, LC = 200_000.0, 80.0, 50.0, 70.0  # LC: length the crosshead "sees" (parallel length)


def machine_file(drop_at=0.03, junk="nan", x_unit="", y_unit="", with_crosshead=True):
    """A force-extension export whose extensometer is taken off at `drop_at` strain.

    Extensometer elongation (mm) over L0; crosshead (mm) over LC plus a slack offset; force in N.
    """
    strain, stress = make_curve(E=E, eps_end=0.25, n_points=1500)
    ext = strain * L0
    cross = strain * LC + 0.4 + stress / E * 30.0  # slack + machine compliance
    force = stress * A0
    k = int(np.argmax(strain > drop_at)) if strain.max() > drop_at else len(strain)
    ext = ext.copy()
    if junk == "nan":
        ext[k:] = np.nan
    elif junk == "negative":
        ext[k:] = -0.11
    elif junk == "frozen":
        ext[k:] = ext[k - 1]
    df = pd.DataFrame({f"Ext{x_unit}": ext, f"Load{y_unit}": force})
    if with_crosshead:
        df["Crosshead (mm)"] = cross
    return df, strain, stress, k


# ---------------------------------------------------------------- detection

@pytest.mark.parametrize("junk", ["nan", "negative", "frozen"])
def test_dropout_found_where_extensometer_stops(junk):
    df, _, _, k = machine_file(junk=junk)
    assert find_dropout(df["Ext"].to_numpy(), df["Load"].to_numpy()) == k


def test_no_dropout_on_clean_curve_or_fracture_tail():
    strain, stress = make_curve(after_fracture=True)
    assert find_dropout(strain, stress) is None


def test_gradual_unloading_is_not_a_dropout():
    e1 = np.linspace(0, 0.02, 400)
    s1 = np.minimum(E * e1, 300 + 2000 * e1)
    e_un = np.linspace(e1[-1], e1[-1] - s1[-1] / E, 50)  # elastic unloading
    s_un = s1[-1] - E * (e1[-1] - e_un)
    e2 = np.linspace(e_un[-1], 0.05, 400)
    s2 = np.minimum(E * (e2 - e_un[-1]), 300 + 2000 * e2)
    x, y = np.concatenate([e1, e_un, e2]), np.concatenate([s1, s_un, s2])
    assert find_dropout(x, y) is None


def test_sporadic_missing_cell_is_not_a_dropout():
    strain, stress = make_curve()
    strain = strain.copy()
    strain[700] = np.nan
    assert find_dropout(strain, stress) is None


def test_stitch_continues_with_crosshead():
    df, strain, _, k = machine_file()
    x, a = stitch(df["Ext"].to_numpy(), df["Crosshead (mm)"].to_numpy(), k)
    assert a == pytest.approx(L0 / LC, rel=0.03)
    # beyond the drop-out the stitched extension follows the true one closely (plastic part)
    assert np.allclose(x[k + 100:] / L0, strain[k + 100:], rtol=0.03)


def test_stitch_refuses_unrelated_column():
    df, _, _, k = machine_file()
    noise = np.random.default_rng(1).normal(size=len(df))
    assert stitch(df["Ext"].to_numpy(), noise, k) is None


# ---------------------------------------------------------------- to_engineering

def test_dropout_without_second_column_cuts_and_says_uts_is_missing():
    df, _, stress, k = machine_file(drop_at=0.02, with_crosshead=False)
    c = to_engineering(df, "force_extension", "Ext", "Load", A0=A0, L0=L0)
    assert len(c.strain) == k
    text = " ".join(c.warnings)
    assert "Ekstensometre" in text and "UTS" in text
    assert str(round(stress.max())) in text  # the true peak is still known from the force column


def test_dropout_with_second_column_reaches_true_uts():
    df, _, stress, _ = machine_file(junk="negative")
    c = to_engineering(df, "force_extension", "Ext", "Load", A0=A0, L0=L0, x2_col="Crosshead (mm)")
    assert c.stress.max() == pytest.approx(stress.max(), rel=1e-6)
    assert c.stitch_strain == pytest.approx(0.03, abs=0.002)
    assert c.strain.min() >= 0
    assert any("sürdürüldü" in w for w in c.warnings)


def test_second_column_has_no_effect_without_dropout():
    df, _, _, _ = machine_file(drop_at=10.0)  # never taken off
    a = to_engineering(df, "force_extension", "Ext", "Load", A0=A0, L0=L0)
    b = to_engineering(df, "force_extension", "Ext", "Load", A0=A0, L0=L0, x2_col="Crosshead (mm)")
    assert np.array_equal(a.strain, b.strain) and b.stitch_strain is None


def test_junk_after_dropout_does_not_fake_negative_elongation():
    """BAM files: strain in %, extensometer off at ~2.9 %, then a negative constant."""
    strain, stress = make_curve(eps_end=0.35)
    pct = strain * 100
    k = int(np.argmax(strain > 0.029))
    pct[k:] = -0.22
    df = pd.DataFrame({"Dehnung (%)": pct, "Spannung (MPa)": stress})
    a = analyze(to_engineering(df, "stress_strain", "Dehnung (%)", "Spannung (MPa)"))
    assert a.yld is not None  # not "brittle"
    assert a.props.uniform_elongation > 0 and a.props.fracture_elongation > 0
    assert a.elastic.E == pytest.approx(E, rel=0.05)


# ---------------------------------------------------------------- units

@pytest.mark.parametrize("name,kind,factor", [
    ("Load (kN)", "force", 1000.0), ("Kraft [kN]", "force", 1000.0), ("Load ((kN))", "force", 1000.0),
    ("F (N)", "force", 1.0), ("Force (lbf)", "force", 4.448222),
    ("Spannung (MPa)", "stress", 1.0), ("S (N/mm²)", "stress", 1.0), ("S (ksi)", "stress", 6.894757),
    ("Ext (mm)", "length", 1.0), ("dL (in)", "length", 25.4),
    ("Dehnung (%)", "strain", 0.01), ("e (mm/mm)", "strain", 1.0),
])
def test_column_unit(name, kind, factor):
    u = column_unit(name)
    assert u.kind == kind and u.factor == pytest.approx(factor)


def test_unknown_or_missing_unit():
    assert column_unit("Strain") is None
    assert column_unit("Sütun 3") is None
    assert column_unit("25C (2)") is None


def test_kN_and_percent_extensometer_in_force_mode():
    """S355 export: Load (kN), Extensometer elongation (%) — no L0 needed for a strain column."""
    strain, stress = make_curve()
    df = pd.DataFrame({"Ext (%)": strain * 100, "Load (kN)": stress * A0 / 1000})
    c = to_engineering(df, "force_extension", "Ext (%)", "Load (kN)", A0=A0, L0=None)
    assert np.allclose(c.stress, stress) and np.allclose(c.strain, strain)
    assert any("kN" in w for w in c.warnings)


def test_inch_extension_converted():
    strain, stress = make_curve()
    df = pd.DataFrame({"dL (in)": strain * L0 / 25.4, "F (N)": stress * A0})
    c = to_engineering(df, "force_extension", "dL (in)", "F (N)", A0=A0, L0=L0)
    assert np.allclose(c.strain, strain)


def test_ksi_stress_converted():
    strain, stress = make_curve()
    df = pd.DataFrame({"e (-)": strain, "S (ksi)": stress / 6.894757})
    c = to_engineering(df, "stress_strain", "e (-)", "S (ksi)")
    assert np.allclose(c.stress, stress)


def test_force_column_in_stress_mode_is_a_clear_error():
    df = pd.DataFrame({"e (%)": [0, 1, 2], "Load (kN)": [0, 10, 12]})
    with pytest.raises(InputError, match="Kuvvet–Uzama"):
        to_engineering(df, "stress_strain", "e (%)", "Load (kN)")


def test_stress_column_in_force_mode_is_a_clear_error():
    df = pd.DataFrame({"Strain": [0, 1, 2], "S (MPa)": [0, 100, 120]})
    with pytest.raises(InputError, match="Gerilme–Gerinim"):
        to_engineering(df, "force_extension", "Strain", "S (MPa)", A0=A0, L0=L0)


def test_unitless_tiny_stress_warns_about_kN():
    strain, stress = make_curve()
    df = pd.DataFrame({"ext": strain * L0, "F": stress * A0 / 1000})  # kN without a label
    c = to_engineering(df, "force_extension", "ext", "F", A0=A0, L0=L0)
    assert any("kN" in w for w in c.warnings)


# ---------------------------------------------------------------- percent guess

def test_percent_unit_wins_over_the_guess():
    """Extensometer off at 0.9 %: max < 1, but the header says %."""
    strain, stress = make_curve(eps_end=0.009)
    df = pd.DataFrame({"e (%)": strain * 100, "s (MPa)": stress})
    c = to_engineering(df, "stress_strain", "e (%)", "s (MPa)")
    assert np.allclose(c.strain, strain)


def test_unlabelled_percent_below_one_gets_a_warning():
    strain, stress = make_curve(eps_end=0.009)
    df = pd.DataFrame({"e": strain * 100, "s": stress})
    a = analyze(to_engineering(df, "stress_strain", "e", "s"))
    assert any("yüzde olabilir" in w for w in a.warnings)


def test_labelled_fraction_gets_no_percent_warning():
    strain, stress = make_curve()
    df = pd.DataFrame({"e (mm/mm)": strain, "s (MPa)": stress})
    a = analyze(to_engineering(df, "stress_strain", "e (mm/mm)", "s (MPa)"))
    assert not any("yüzde" in w for w in a.warnings)


# ---------------------------------------------------------------- E range for a low yield/UTS ratio

@pytest.mark.parametrize("E_,s0,K,n", [(120e3, 80, 700, 0.45), (200e3, 150, 1200, 0.5)])
def test_elastic_range_stays_below_yield_when_yield_ratio_is_low(E_, s0, K, n):
    """Annealed copper / austenitic steel: Rp0.2 is ~25 % of UTS; the E window must not reach plasticity."""
    from materialfit.io import CurveData
    strain, stress = make_curve(E=E_, sigma0=s0, K=K, n=n, eps_end=0.4, noise=0.5)
    a = analyze(CurveData(strain, stress))
    assert a.elastic.E == pytest.approx(E_, rel=0.05)
    assert a.yld is not None and a.elastic.stress_range[1] < a.yld.rp02


# ---------------------------------------------------------------- API: "Devam sütunu"

def _upload_machine_file(c, name="m.csv"):
    df, _, stress, _ = machine_file(junk="nan", x_unit=" (mm)", y_unit=" (N)")
    df = df.rename(columns={"Ext (mm)": "Extensometer (mm)"})
    csv = df.to_csv(sep=";", index=False, na_rep="")
    return c.post("/api/load", files={"file": (name, csv.encode("utf-8"))}).json(), stress


def test_load_guesses_the_continuation_column(tmp_path):
    from tests.test_api_analyze import make_client
    j, _ = _upload_machine_file(make_client(tmp_path))
    assert j["columns"][j["guess_x2"]] == "Crosshead (mm)"
    assert j["columns"][j["guess"][0]] == "Extensometer (mm)"


def test_analyze_and_average_use_the_continuation_column(tmp_path):
    from tests.test_api_analyze import make_client
    c = make_client(tmp_path)
    j, stress = _upload_machine_file(c)
    req = {"file_id": j["file_id"], "mode": "force_extension", "x_col": "Extensometer (mm)",
           "y_col": "Load (N)", "A0": A0, "L0": L0}
    cut = c.post("/api/analyze", json=req).json()
    full = c.post("/api/analyze", json={**req, "x2_col": "Crosshead (mm)"}).json()
    assert cut["results"]["uts"] < 0.99 * stress.max()
    assert full["results"]["uts"] == pytest.approx(stress.max(), rel=1e-4)
    assert cut["charts"]["eng"]["stitch_strain"] is None
    assert full["charts"]["eng"]["stitch_strain"] == pytest.approx(0.03, abs=0.002)
    j2, _ = _upload_machine_file(c, "m2.csv")
    sp = [{**req, "included": True, "x2_col": "Crosshead (mm)"},
          {**req, "file_id": j2["file_id"], "included": True, "x2_col": "Crosshead (mm)"}]
    avg = c.post("/api/average", json={"specimens": sp}).json()
    assert avg["results"]["uts"] == pytest.approx(stress.max(), rel=1e-4)


def test_extensometer_preferred_over_crosshead_for_x():
    from materialfit.io import guess_columns
    assert guess_columns(["Crosshead displacement (mm)", "Strain (%)", "Force (kN)"]) == (1, 2)


def test_pause_dip_far_after_yield_is_not_a_yield_drop():
    """S355: the test is paused to take the extensometer off at ~4 %; the force relaxes a little."""
    from materialfit.io import CurveData
    strain, stress = make_curve(n_points=3000)
    stress = stress.copy()
    i = int(np.argmax(strain > 0.04))
    stress[i:i + 15] *= 0.96  # relaxation dip, then the curve picks up again
    a = analyze(CurveData(strain, stress))
    assert a.yld.upper_yield is None


def test_unit_row_already_in_brackets_is_not_wrapped_twice(tmp_path):
    from materialfit.io import load_table
    p = tmp_path / "m.csv"
    p.write_text("Time;Load\n(sec);(kN)\n0;0,1\n1;0,2\n", encoding="utf-8")
    assert list(load_table(str(p), "m.csv").columns) == ["Time (sec)", "Load (kN)"]
