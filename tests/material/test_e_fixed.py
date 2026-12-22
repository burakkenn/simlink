"""E typed in by the user replaces the measured slope; the measured one stays for comparison."""
import pytest

from materialfit.notes import InputError
from materialfit.pipeline import analyze
from material.synthetic import make_curve
from material.test_api_analyze import make_client, sample_req
from material.test_api_average import body
from materialfit.io import CurveData


def curve(E=200_000.0):
    s, t = make_curve(E=E)
    return CurveData(strain=s, stress=t)


def test_fixed_E_is_used_and_measured_kept():
    free = analyze(curve())
    fixed = analyze(curve(), E_fixed=150_000.0)
    assert fixed.elastic.E == 150_000.0
    assert fixed.E_measured == pytest.approx(free.elastic.E)
    assert free.E_measured is None
    # a flatter line crosses the curve elsewhere, so Rp0.2 moves; the table follows the new E
    assert fixed.yld.rp02 != pytest.approx(free.yld.rp02, rel=1e-6)
    assert any("elle girildi" in str(w) for w in fixed.warnings)


def test_fixed_equal_to_true_E_gives_the_same_yield():
    free = analyze(curve())
    fixed = analyze(curve(), E_fixed=free.elastic.E)
    assert fixed.yld.rp02 == pytest.approx(free.yld.rp02, rel=0.01)


@pytest.mark.parametrize("bad", [0.0, -5.0, 500.0, 2e6])
def test_out_of_range_is_an_input_error(bad):
    with pytest.raises(InputError) as e:
        analyze(curve(), E_fixed=bad)
    assert e.value.field == "E_fixed"


def test_api_single_and_average(tmp_path):
    c = make_client(tmp_path)
    req = sample_req(c)
    j = c.post("/api/mat/analyze", json={**req, "E_fixed": 190_000}).json()
    assert j["results"]["E"] == 190_000 and j["results"]["E_fixed"] is True
    assert j["results"]["E_measured"] and j["results"]["E_measured"] != 190_000
    assert c.post("/api/mat/analyze", json=req).json()["results"]["E_fixed"] is False

    b = body(c)
    avg = c.post("/api/mat/average", json={**b, "E_fixed": 180_000}).json()
    assert avg["results"]["E"] == pytest.approx(180_000) and avg["results"]["E_fixed"] is True
    assert all(m["E"] == pytest.approx(180_000) for m in avg["members"])
    bad = c.post("/api/mat/average", json={**b, "E_fixed": 1})
    assert bad.status_code == 422 and bad.json()["error"]["field"] == "E_fixed"


def test_summary_says_E_was_fixed(tmp_path):
    from material.test_summary import sheet_rows
    c = make_client(tmp_path)
    r = c.post("/api/mat/export/summary", json={**sample_req(c), "E_fixed": 190_000})
    rows = sheet_rows(r.content, "Özet")
    assert rows["E sabit (GPa, elle girildi)"][0] == 190
    assert rows["E hesap aralığı seçimi"][0] == "kullanılmadı (E sabit)"
    assert isinstance(rows["Veriden ölçülen E (GPa)"][0], float)


def test_low_E_suggests_fixing_it():
    """Crosshead-only data: the note points to the 'E sabit' box; fixing E removes the note."""
    low = analyze(curve(E=8_000.0))
    assert any("'E hesap aralığı' satırındaki 'E sabit' kutusuna" in str(w) for w in low.warnings)
    fixed = analyze(curve(E=8_000.0), E_fixed=200_000.0)
    assert not any("E çok düşük" in str(w) for w in fixed.warnings)
    assert not any("E sabit" in str(w) for w in analyze(curve()).warnings)


def test_machine_stretch_is_taken_out_when_E_is_far_too_low():
    """Crosshead data: the machine stretches with the load. Fixing E alone would wreck Rp0.2."""
    s, t = make_curve(E=200_000.0)
    true = analyze(CurveData(strain=s, stress=t))
    k = 1 / 10_000.0 - 1 / 200_000.0          # machine compliance: apparent E ≈ 10 GPa
    soft = CurveData(strain=s + t * k, stress=t)
    fixed = analyze(soft, E_fixed=200_000.0)
    assert fixed.yld.rp02 == pytest.approx(true.yld.rp02, rel=0.02)
    assert fixed.table.iloc[5, 0] == pytest.approx(true.table.iloc[5, 0], rel=0.05)
    assert any("makine esnekliği düzeltmesi" in str(w) for w in fixed.warnings)


def test_curve_only_a_bit_soft_is_not_corrected():
    s, t = make_curve(E=150_000.0)
    fixed = analyze(CurveData(strain=s, stress=t), E_fixed=200_000.0)
    assert not any("makine esnekliği düzeltmesi" in str(w) for w in fixed.warnings)
    assert list(fixed.curve.strain) == list(s)


RAW = __import__("pathlib").Path(__file__).resolve().parents[2] / "validation" / "material" / "raw" / "robust"


@pytest.mark.skipif(not RAW.exists(), reason="real test files are kept out of the repository")
def test_real_files_both_cases():
    from materialfit.io import guess_columns, load_table, to_engineering
    # S355 crosshead only, E from the test protocol: Rp0.2 near the extensometer result (374)
    f = RAW / "s355" / "01_primary_data" / "Zx2.csv"
    df = load_table(str(f), f.name)
    cols = list(df.columns)
    c = to_engineering(df, "force_extension", cols[1], cols[2], A0=120.443771, L0=50)
    assert analyze(c, E_fixed=199_000).yld.rp02 == pytest.approx(374, rel=0.03)
    # copper, extensometer but bent from the start, E from the lab: Rp0.2 as the lab report (334)
    f = RAW / "kupfer" / "Tensile test" / "Primary data" / "Tensile_B_01.lis"
    df = load_table(str(f), f.name)
    xi, yi = guess_columns(df)[:2]
    c = to_engineering(df, "stress_strain", df.columns[xi], df.columns[yi])
    assert analyze(c, E_fixed=104_000).yld.rp02 == pytest.approx(334, rel=0.01)


def test_Z_says_bridgman_is_for_round_bars():
    a = analyze(curve(), reduction_area=0.6)
    assert a.extrap is not None and a.extrap.alpha_source == "Z"
    assert any("Bridgman" in str(w) and "yassı" in str(w) for w in a.warnings)
    assert not any("Bridgman" in str(w) for w in analyze(curve()).warnings)
