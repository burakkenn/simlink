"""± E and ± Rp0.2 for one specimen: how much the results move when the E window shifts a little."""
import pytest

from materialfit.io import CurveData
from materialfit.pipeline import analyze
from material.synthetic import make_curve
from material.test_api_analyze import make_client, sample_req
from material.test_api_average import body


def run(**kw):
    s, t = make_curve(**kw)
    return analyze(CurveData(strain=s, stress=t))


def test_clean_curve_has_a_small_band():
    a = run()
    dE, dRp = a.unc
    assert 0.01 * a.elastic.E <= dE < 0.02 * a.elastic.E  # never below what an extensometer of class 1 may be off by itself
    assert dRp is not None and dRp < 0.01 * a.yld.rp02


def test_toe_makes_the_band_wider():
    clean, toe = run(), run(toe=True, noise=2.0)
    assert toe.unc[0] / toe.elastic.E > clean.unc[0] / clean.elastic.E


def test_fixed_E_has_no_band():
    s, t = make_curve()
    assert analyze(CurveData(strain=s, stress=t), E_fixed=200_000.0).unc is None


def test_api_single_average_and_summary(tmp_path):
    c = make_client(tmp_path)
    r = c.post("/api/mat/analyze", json=sample_req(c)).json()["results"]
    assert r["E_unc"] is not None and r["E_unc"] >= 0
    assert "rp02_unc" in r
    avg = c.post("/api/mat/average", json=body(c)).json()["results"]
    assert avg["E_unc"] is None and avg["rp02_unc"] is None
    from material.test_summary import sheet_rows
    rows = sheet_rows(c.post("/api/mat/export/summary", json=sample_req(c)).content, "Özet")
    assert rows["Sonuç"][1] == "± duyarlılık"
    assert rows["E"][1] == pytest.approx(r["E_unc"] / 1000)
