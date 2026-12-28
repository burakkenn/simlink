"""Rare records that used to be read wrongly without a word."""
import numpy as np
import pandas as pd
import pytest

from material.synthetic import make_curve
from materialfit.average import average
from materialfit.dropout import find_dropout
from materialfit.elastic import auto_elastic_range, fit_modulus, fixed_modulus, offset_yield
from materialfit.io import CurveData, to_engineering
from materialfit.notes import InputError
from materialfit.pipeline import analyze


def strong(E=110_000.0, rp=900.0, uts=950.0):
    """Titanium-like: straight nearly up to its UTS."""
    e = np.r_[np.linspace(0, rp / E, 400), np.linspace(rp / E, 0.08, 400)[1:]]
    return e, np.where(e <= rp / E, E * e, uts - (uts - rp) * np.exp(-(e - rp / E) / 0.01))


def test_a_typed_range_above_60_percent_of_the_uts_is_used_whole():
    s, t = strong()
    bent = t + np.where(t > 580, 0.02 * (t - 580), 0)  # the upper part has a slope of its own
    low, high = fit_modulus(s, bent, (300, 560)).E, fit_modulus(s, bent, (600, 800)).E
    assert low == pytest.approx(110e3, rel=1e-3) and high == pytest.approx(110e3 * 1.02, rel=1e-3)
    assert fixed_modulus(s + 0.001, t, 110e3, (600, 800)).intercept == pytest.approx(-110, rel=0.01)


def test_a_dip_while_still_elastic_is_no_upper_yield():
    s, t = make_curve(sigma0=350.0)[:2]
    k = int(np.argmax(t > 290))
    t = t.copy()
    t[k:k + 8] *= 0.9
    c = CurveData(strain=s, stress=t, warnings=[])
    a = analyze(c)
    assert a.yld.upper_yield is None and a.sigma_p[0] == pytest.approx(a.yld.rp02)
    assert np.all(np.diff(a.eps_p) > 0)


def test_a_brittle_record_with_one_point_of_the_collapse_keeps_its_straight_part():
    t = np.linspace(0, 400, 300)
    s = t / 120e3 + 0.0004 * (1 - np.exp(-t / 20))  # grips settle first
    s, t = np.r_[s, 0.006], np.r_[t, 60.0]
    lo, hi = auto_elastic_range(s, t)
    assert lo > 60 and fit_modulus(s, t, (lo, hi)).E == pytest.approx(120e3, rel=0.02)


def test_a_range_in_which_the_stress_does_not_rise_is_refused():
    s, t = make_curve()[:2]
    s = np.r_[np.linspace(0.001, 0.0, 10), s[1:]]
    t = np.r_[np.linspace(0, 5, 10), t[1:] + 5]
    with pytest.raises(InputError, match="artmıyor"):
        analyze(CurveData(strain=s, stress=t, warnings=[]), stress_range=(0.0, 4.9))
    assert analyze(CurveData(strain=s, stress=t, warnings=[]), stress_range=(0.0, 4.9), E_fixed=200e3).elastic.E == 200e3


def test_a_coarse_extensometer_reading_is_not_a_dead_one():
    """0.01 % steps at 50 readings a second: a hundred equal readings in a row while the stress climbs 20 MPa."""
    s = np.linspace(0, 0.03, 30_000)
    t = np.minimum(200e3 * s, 500 + 3000 * (s - 0.0025))
    assert find_dropout(np.round(s * 100, 2), t) is None
    dead = np.where(np.arange(len(s)) > 20_000, s[20_000], s)
    t2 = np.minimum(200e3 * s, 300 + 20_000 * s)
    assert find_dropout(dead, t2) == 20_001


def test_an_extensometer_that_starts_below_zero_may_wobble_at_zero():
    rng = np.random.default_rng(1)
    s = np.linspace(0, 0.02, 2000)
    t = np.minimum(200e3 * s, 500 + 3000 * (s - 0.0025))
    assert find_dropout(s - 0.001 + rng.normal(0, 5e-6, 2000), t) is None
    y = np.r_[np.full(100, 5.0), t + 5]  # waits under a small preload
    assert find_dropout(np.r_[np.zeros(100), s] + rng.normal(0, 5e-6, 2100), y) is None


def cut_record(end="cut"):
    s, t = make_curve()[:2]
    k = int(np.argmax(t)) - 20
    return CurveData(strain=s[:k], stress=t[:k], warnings=[], end=end)


def test_z_needs_the_force_at_fracture():
    a = analyze(cut_record(), reduction_area=0.6)
    assert a.extrap.fracture is None and any("kopma kuvveti bilinmiyor" in str(w) for w in a.warnings)
    assert analyze(cut_record("fracture"), reduction_area=0.6).extrap.fracture is not None


def test_the_mean_tells_that_records_were_cut():
    a = [analyze(cut_record()) for _ in range(2)]
    m = average(a, ["1", "2"], reduction_area=0.6).analysis
    assert any("2 numunede ekstensometre verisi yarıda" in str(w) for w in m.warnings)
    assert m.extrap.fracture is None


def test_percent_strain_is_told_with_a_typed_in_E_too():
    s, t = make_curve()[:2]
    df = pd.DataFrame({"a": s[s < 0.0095] * 100, "b": t[s < 0.0095]})
    c = to_engineering(df, "stress_strain", "a", "b")
    assert c.strain_guess == "oran"
    assert any("yüzde olabilir" in str(w) for w in analyze(c, E_fixed=200e3).warnings)
    assert not any("yüzde olabilir" in str(w) for w in analyze(c, E_fixed=2.5e3).warnings)


# --------------------------------------------------------------- reading files
def table(text):
    from materialfit.io import load_table
    return load_table(text.encode("utf-8"), "a.csv")


def lines(*rows, sep=";"):
    return "\n".join(sep.join(map(str, r)) for r in rows)


ROWS = [(i / 10000, i * 20) for i in range(30)]


def test_unloading_past_the_highest_stress_is_no_fracture():
    s1, s2 = np.linspace(0, 0.14, 600), np.linspace(0.14, 0.22, 300)
    env = lambda e: np.minimum(200e3 * e, 500 - 2000 * np.maximum(e - 0.12, 0))  # noqa: E731
    down = np.linspace(0.14, 0.14 - 460 / 200e3, 60)[1:]
    un = 460 - 200e3 * (0.14 - down)
    s = np.concatenate([s1, down, down[::-1], s2, [0.2205, 0.221]])
    t = np.concatenate([env(s1), un, un[::-1], env(s2), [5.0, 1.0]])
    c = to_engineering(pd.DataFrame({"Strain (-)": s, "Stress (MPa)": t}), "stress_strain", "Strain (-)", "Stress (MPa)")
    assert c.end == "fracture" and c.strain[-1] == pytest.approx(0.22) and c.stress.min() >= 0
    assert np.all(c.stress[np.argmax(c.stress):] > 290)


def test_units_row_with_an_empty_cell_for_the_strain():
    assert list(table(lines(("Stress", "Strain"), ("kPa", ""), *[(b, a) for a, b in ROWS])).columns) == ["Stress (kPa)", "Strain"]


def test_a_strain_without_a_unit_is_not_divided_by_the_gauge_length():
    s, t = make_curve()[:2]
    for scale, guess in ((1.0, "oran"), (100.0, "yüzde")):
        c = to_engineering(pd.DataFrame({"Strain": s * scale, "Force (N)": t * 20}), "force_extension", "Strain", "Force (N)", A0=20, L0=50)
        assert c.strain_guess == guess and c.strain[-1] == pytest.approx(s[-1])
        assert analyze(c).elastic.E == pytest.approx(200e3, rel=0.02)


def test_blank_lines_keep_the_specimen_info_out_of_the_header():
    df = table(lines(("Probenquerschnitt", "mm²", "19,695"), ("Anfangsmesslänge", "mm", "30"), (), ("Kraft", "Weg"), ("kN", "mm"), *ROWS))
    assert list(df.columns) == ["Kraft (kN)", "Weg (mm)"] and df.attrs == {"A0": 19.695, "L0": 30.0}
    df = table(lines(("Kraft", "Weg"), (), ("kN", "mm"), (), *ROWS))
    assert list(df.columns) == ["Kraft (kN)", "Weg (mm)"]
    assert len(table("\n\n".join(lines(r) for r in [("Kraft (kN)", "Weg (mm)"), *ROWS]))) == 30  # every second line blank


def test_results_under_the_data_are_no_readings():
    head = ("Extension (mm)", "Load (N)")
    df = table(lines(head, *ROWS, ("E-Modulus", 210000, "MPa"), ("Rm", 490, "MPa")))
    assert len(df) == 30 and df["Load (N)"].max() == 580
    df = table(lines(head, *ROWS, *[("---", 600 + i) for i in range(5)], *[("", 700 + i) for i in range(5)]))
    assert len(df) == 40 and df["Load (N)"].max() == 704  # the extensometer is off, the force goes on


@pytest.mark.parametrize("cols, xy", [
    (["Time (s)", "Extension (mm)", "Stress (MPa)", "Strain (%)"], (3, 2)),
    (["Time (s)", "Extension (mm)", "Load (kN)", "Tensile strain (%)", "Tensile stress (MPa)"], (3, 4)),
    (["Load", "Plastic extension"], (1, 0)), (["Prüflast", "Verlängerung"], (1, 0)), (["GERİLME", "GERİNİM"], (1, 0)),
    (["Extension (mm)", "Load (kN)"], (0, 1))])
def test_the_columns_that_belong_together_are_offered(cols, xy):
    from materialfit.io import guess_columns
    assert guess_columns(cols) == xy


def test_the_machines_force_does_not_continue_an_elongation():
    from materialfit.io import guess_continuation
    assert guess_continuation(["Strain (%)", "Stress (MPa)", "Machine Load (kN)", "Crosshead (mm)"], (0, 1)) == 3


@pytest.mark.parametrize("rows, size", [
    ([["Cross-section (S0) [cm²]: 0.2"], ["Gauge length (L0) (in): 2"]], {"A0": 20.0, "L0": 50.8}),
    ([["Area (in^2)", "0.1"]], {"A0": 64.516}),
    ([["Width (mm)", "Thickness (mm)", "Gauge Length (mm)"], [12.5, 2.0, 50.0]], {"A0": 25.0, "L0": 50.0}),
    ([["Name", "Diameter", "Final Diameter", "Gauge Length"], ["A", 6, 4, 30]], {"A0": np.pi * 9, "L0": 30.0}),
    ([["Kesit daralması (%): 45"], ["Çapraz başlık hızı (mm/dk): 2"], ["Çap (mm): 10"], ["İlk boy (mm): 50"]], {"A0": np.pi * 25, "L0": 50.0}),
    ([[float("nan"), "Diameter", 6.0, "mm"], [float("nan"), "Gauge length: 30 mm"]], {"A0": np.pi * 9, "L0": 30.0}),
    ([["Diameter", "6 mm"], ["Querschnitt", "S0"]], {"A0": np.pi * 9}),
])
def test_sizes_above_the_data(rows, size):
    from materialfit.io import _num
    from materialfit.meta import specimen_sizes
    assert specimen_sizes(rows, 1, _num)[0] == pytest.approx(size)
