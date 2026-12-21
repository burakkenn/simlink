"""Cases from the second audit (2026-12-14): wrong inputs, cut records and what the screen claims about them."""
import io

import numpy as np
import pandas as pd
import pytest
from openpyxl import load_workbook

from materialfit.ansys_export import apdl_snippet
from materialfit.average import average
from materialfit.io import CurveData, InputError, load_table, to_engineering
from materialfit.pipeline import analyze
from material.synthetic import make_curve
from material.test_api_analyze import make_client, sample_req
from material.test_api_average import body
from material.test_summary import sheet_rows


def frame(x, y):
    strain, stress = make_curve()
    return pd.DataFrame({x: strain, y: stress})


@pytest.mark.parametrize("mode, x, y, match", [
    ("force_extension", "F (N)", "dL (mm)", "ters"),
    ("stress_strain", "S (MPa)", "e (%)", "ters"),
    ("stress_strain", "dL (mm)", "S (MPa)", "X uzama, Y gerilme"),
    ("force_extension", "dL (mm)", "S (MPa)", "X uzama, Y gerilme"),
])
def test_swapped_or_impossible_columns_stop(mode, x, y, match):
    with pytest.raises(InputError, match=match):
        to_engineering(frame(x, y), mode, x, y, A0=78.5, L0=50)


def test_same_column_twice_stops():
    with pytest.raises(InputError, match="farklı"):
        to_engineering(frame("e", "s"), "stress_strain", "s", "s")


def test_true_columns_are_warned_about():
    warned = lambda x, y: any("mühendislik" in w for w in to_engineering(frame(x, y), "stress_strain", x, y).warnings)  # noqa: E731
    assert warned("True strain (-)", "True stress (MPa)") and warned("Gerçek gerinim", "Gerilme")
    assert not warned("Strain (-)", "Stress (MPa)")


def test_broken_workbook_is_a_plain_error():
    with pytest.raises(InputError, match="Excel dosyası okunamadı"):
        load_table(b"not a workbook", "a.xlsx")


def cut(at):
    strain, stress = make_curve()
    k = int(np.argmax(strain > at))
    return CurveData(strain=strain[:k], stress=stress[:k])


def test_record_that_ends_while_rising_is_unconfirmed():
    assert analyze(cut(0.05)).open_end
    assert any("doğrulanamadı" in w for w in analyze(cut(0.05)).warnings)
    strain, stress = make_curve()
    assert not analyze(CurveData(strain=strain, stress=stress)).open_end


def test_no_offset_crossing_is_not_called_brittle():
    a = analyze(cut(0.0012))
    assert a.yld is None and any("erken biten" in w for w in a.warnings)
    r = average([a, a], ["a", "b"])
    assert any("yük düşmeden" in w for w in r.analysis.warnings)


@pytest.mark.parametrize("nu", [0.499, 0.4999999])
def test_poisson_keeps_its_digits(nu):
    assert f"{nu}" in apdl_snippet(200000.0, nu, pd.DataFrame(columns=["Plastic Strain [-]", "Stress [MPa]", "Kaynak"]))


@pytest.mark.parametrize("z", [-5, 0, 100])
def test_impossible_Z_is_an_error(tmp_path, z):
    c = make_client(tmp_path)
    r = c.post("/api/mat/analyze", json={**sample_req(c), "z_pct": z})
    assert r.status_code == 422 and r.json()["error"]["field"] == "Z"


def test_summary_writes_the_alpha_that_was_used(tmp_path):
    c = make_client(tmp_path)
    req = {**sample_req(c), "alpha": 0.2, "z_pct": 40}
    used = c.post("/api/mat/analyze", json=req).json()["charts"]["ext"]
    rows = sheet_rows(c.post("/api/mat/export/summary", json=req).content, "Özet")
    assert used["alpha_source"] == "Z" and rows["α (Swift payı)"][0] == pytest.approx(used["alpha"])
    assert rows["α kaynağı"][0] == "Z'ye göre sınırlandı"


def test_summary_counts_only_specimens_in_the_mean(tmp_path):
    c = make_client(tmp_path)
    b = body(c)
    b["specimens"][1].update(mode="force_extension", A0=None, L0=50)
    text = str(list(load_workbook(io.BytesIO(c.post("/api/mat/average/summary", json=b).content))["Özet"].values))
    assert "3 numune seçildi, 2 numune ortalamada" in text and "MaterialFit — MaterialFit" not in text


def test_transition_mark_moves_with_the_compliance_correction():
    strain, stress = make_curve()
    c = CurveData(strain=strain + stress / 10_000, stress=stress, stitch_strain=float(strain[900] + stress[900] / 10_000))
    a = analyze(c, E_fixed=200_000.0)
    assert a.compliance and c.stitch_strain > a.curve.stitch_strain
    assert a.curve.stitch_strain == pytest.approx(float(a.curve.strain[900]), abs=1e-3)
