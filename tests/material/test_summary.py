"""Result summary workbook: same numbers as the screen, settings, E range, R², one row per specimen."""
import io
import math

import pytest
from openpyxl import load_workbook

from material.test_api_analyze import make_client, sample_req
from material.test_api_average import body


def sheet_rows(content: bytes, name: str) -> dict:
    ws = load_workbook(io.BytesIO(content))[name]
    return {r[0]: r[1:] for r in ws.iter_rows(values_only=True) if r[0] is not None}


def test_single_summary_matches_the_screen(tmp_path):
    c = make_client(tmp_path)
    req = sample_req(c)
    screen = c.post("/api/mat/analyze", json=req).json()
    r = c.post("/api/mat/export/summary", json={**req, "title": "Deneme çeliği"})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/vnd.openxmlformats")
    wb = load_workbook(io.BytesIO(r.content))
    assert wb.sheetnames == ["Özet"]  # one specimen: no specimen sheet
    rows = sheet_rows(r.content, "Özet")
    assert "Deneme çeliği — SimLink sonuç özeti" in rows
    assert r.headers["content-disposition"] == 'attachment; filename="simlink_ozet.xlsx"'
    res = screen["results"]
    assert rows["E"][0] == pytest.approx(res["E"] / 1000)
    assert rows["UTS"][0] == pytest.approx(res["uts"]) and rows["UTS"][2] == "MPa"
    assert rows["Kopma uzaması"][0] == pytest.approx(res["af"] * 100)
    assert rows["R² (E)"][0] == pytest.approx(res["r2"])
    lo, hi = screen["charts"]["elastic"]["range"]
    assert rows["E hesap aralığı"][0] == f"{lo:.0f} – {hi:.0f} MPa"
    assert rows["Veri türü"][0] == "Kuvvet–Uzama" and rows["A₀ (mm²)"][0] == 78.5
    assert rows["E hesap aralığı seçimi"][0] == "otomatik"


def test_manual_range_is_written(tmp_path):
    c = make_client(tmp_path)
    req = {**sample_req(c), "range": [40, 150]}
    rows = sheet_rows(c.post("/api/mat/export/summary", json=req).content, "Özet")
    assert rows["E hesap aralığı seçimi"][0] == "elle"
    assert rows["E hesap aralığı"][0].startswith("40 – 150")


def test_average_summary_has_every_specimen(tmp_path):
    c = make_client(tmp_path)
    b = body(c)
    b["specimens"][2]["included"] = False
    screen = c.post("/api/mat/average", json=b).json()
    r = c.post("/api/mat/average/summary", json={**b, "title": "B serisi"})
    assert r.status_code == 200
    assert load_workbook(io.BytesIO(r.content)).sheetnames == ["Özet", "Numuneler"]
    rows = sheet_rows(r.content, "Özet")
    assert rows["UTS"][0] == pytest.approx(screen["results"]["uts"])
    assert rows["UTS"][1] == pytest.approx(screen["stats"]["sd"]["uts"])
    assert "Numuneler" in rows["E hesap aralığı / R² (E)"][0]
    spec = load_workbook(io.BytesIO(r.content))["Numuneler"]
    lines = list(spec.iter_rows(values_only=True))
    assert lines[0][0] == "Numune" and "R² (E)" in lines[0] and "E hesap aralığı (MPa)" in lines[0]
    assert len(lines) == 4
    assert [ln[-1] for ln in lines[1:]] == ["evet", "evet", "hayır"]
    assert lines[1][1] == pytest.approx(screen["members"][0]["E"] / 1000)
    assert 0.99 < lines[1][2] <= 1


def test_specimen_that_failed_says_so(tmp_path):
    c = make_client(tmp_path)
    b = body(c)
    b["specimens"][1].update(mode="force_extension", A0=None, L0=50)
    r = c.post("/api/mat/average/summary", json=b)
    assert r.status_code == 200
    lines = list(load_workbook(io.BytesIO(r.content))["Numuneler"].iter_rows(values_only=True))
    assert lines[2][-1] == "hesaplanamadı"
    notes = sheet_rows(r.content, "Özet")
    assert any("hesaplanamadı" in str(k) for k in notes)


def test_missing_file_is_a_readable_error(tmp_path):
    c = make_client(tmp_path)
    req = {**sample_req(c), "file_id": "0" * 32}
    r = c.post("/api/mat/export/summary", json=req)
    assert r.status_code == 422 and r.json()["error"]["field"] == "file"


def test_tiny_negative_is_written_as_zero():
    from webapi.material.summary import _shown
    assert _shown(-0.0004, "0.0") == 0.0 and str(_shown(-0.0004, "0.0")) == "0.0"
    assert _shown(-0.4, "0.0") == -0.4
    assert _shown("x", "0.0") == "x"


def test_a_calculated_area_is_written_short_and_a_typed_one_as_typed():
    from webapi.material.main import _area
    assert _area(math.pi * 25) == 78.5398 and _area(19.695) == 19.695 and _area(None) == "—"
