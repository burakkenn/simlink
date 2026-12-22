"""Raporu kaydet: the report is built from a run folder alone (fake ANSYS makes real folders)."""
import io
import json
from pathlib import Path

import pandas as pd
import pytest

from simlink import report as rp
from test_api import PLATE_BASE, _flat_run, _notched_run, _tensile_run, fake_client, wait_done  # noqa: F401 — fixture
from test_calib_api import calib_done


def _headings(rep):
    return [b.text for b in rep.blocks if isinstance(b, rp.Heading)]


def _plate_run(c, sweep=None):
    c.post("/api/run", json={"template": "plate", "base": PLATE_BASE, "sweep": sweep or {"d": [5, 25, 3]}})
    return wait_done(c)


def test_report_plate_sections(fake_client):
    folder = Path(_plate_run(fake_client)["folder"])
    rep = rp.build(folder)
    assert rep.title == "SimLink raporu — Delikli plaka (çekme)"
    assert folder.name in rep.subtitle
    assert _headings(rep) == ["1. Numune ve girdiler", "2. Ağ yakınsaması", "3. Sonuçlar", "4. Görüntüler"]
    tables = [b for b in rep.blocks if isinstance(b, rp.Table)]
    results = next(t for t in tables if t.header[0] == "No")
    assert ["kt_net", "net kesite göre gerilme yığılma katsayısı", "-"] in tables[-1].rows
    assert len(results.rows) == 3 and "kt_net" in results.header
    girdiler = tables[0]
    assert ["Delik çapı d", "değişken: 5 … 25", "mm"] in girdiler.rows
    assert sum(isinstance(b, rp.Image) for b in rep.blocks) >= 2  # mesh chart + Kt chart
    assert all(b.png[:4] == b"\x89PNG" for b in rep.blocks if isinstance(b, rp.Image))


def test_report_tensile_with_test_and_inverse(fake_client):
    s = _tensile_run(fake_client)
    assert fake_client.post("/api/calibrate").status_code == 200
    calib_done(fake_client)
    rep = rp.build(Path(s["folder"]))
    h = _headings(rep)
    assert h[:5] == ["1. Numune ve girdiler", "2. Malzeme", "3. Ağ yakınsaması", "4. Sonuçlar", "5. Testle karşılaştırma"]
    assert h[-1].endswith("Ters çözüm")
    paras = [b.text for b in rep.blocks if isinstance(b, rp.Para)]
    assert any(t.startswith("Test eğrisinden en büyük fark (akma ile UTS arasında, iki eğrinin ortak bölümünde):") for t in paras)
    assert any(t.startswith("Not: Bu özellik henüz gerçek bir çekme testiyle doğrulanmadı.") for t in paras)
    mat = [b for b in rep.blocks if isinstance(b, rp.Table)][1]
    assert mat.rows[0][0] == "Kaynak" and "ornek_celik" in mat.rows[0][1]


def test_report_flat(fake_client):
    folder = Path(_flat_run(fake_client)["folder"])
    assert rp.file_stem(folder) == f"simlink_rapor_yassi_{folder.name[:-len('_flat')]}"
    rep = rp.build(folder)
    assert "Yassı çekme numunesi" in rep.title
    h = _headings(rep)
    assert "2. Malzeme" in h and "5. Testle karşılaştırma" in h
    rows = dict((r[0], r[1]) for r in [b for b in rep.blocks if isinstance(b, rp.Table)][0].rows)
    assert any(k.startswith("Ölçü bölgesi genişliği W") for k in rows)


def test_report_notched_two_tests_and_pictures(fake_client):
    rep = rp.build(Path(_notched_run(fake_client)["folder"]))
    h = _headings(rep)
    assert "5. Testle karşılaştırma" in h and "6. Görüntüler" in h
    caps = [b.caption for b in rep.blocks if isinstance(b, rp.Image)]
    assert "Durum 1 · von Mises gerilmesi" in caps
    assert any(b.text.startswith("ANSYS tepe kuvveti") for b in rep.blocks if isinstance(b, rp.Para))


def test_report_invalid_row_keeps_status_and_message(fake_client):
    folder = Path(_plate_run(fake_client, {"d": [5, 60, 3]})["folder"])
    rep = rp.build(folder)
    rows = next(b for b in rep.blocks if isinstance(b, rp.Table) and b.header[0] == "No").rows
    assert rows[-1][1] == "geçersiz"
    assert any("Durum 3:" in b.text for b in rep.blocks if isinstance(b, rp.Para))


def test_report_old_folder_without_test_curve(fake_client):
    folder = Path(_tensile_run(fake_client)["folder"])
    inp = json.loads((folder / "inputs.json").read_text(encoding="utf-8"))
    del inp["test_curve"]
    (folder / "inputs.json").write_text(json.dumps(inp), encoding="utf-8")
    assert "4. Sonuçlar" in _headings(rp.build(folder))


def test_file_stem():
    assert rp.file_stem(Path("C:/x/20261207-230002_tensile")) == "simlink_rapor_cekme_20261207-230002"
    assert rp.file_stem(Path("C:/x/20261207-230002-2_notched")) == "simlink_rapor_centikli_20261207-230002-2"


def _sample_report():
    png = rp._chart([{"x": [0, 1], "y": [0, 1], "name": "a"}], "x", "y")
    return rp.Report("SimLink raporu — Deneme", "7 Aralık 2026 · klasör: x", [
        rp.Heading("1. Numune ve girdiler"), rp.Table(["Girdi", "Değer", "Birim"], [["Çap D", "10", "mm"]]),
        rp.Para("Açıklama"), rp.Heading("2. Sonuçlar"), rp.Image(png, "Grafik"), rp.Para("Not", muted=True),
        rp.Table(["a", "b"], [["1", "2"], ["3", "4"]]), rp.Image(png, "Resim", 7.5)])


def test_docx_has_headings_tables_images():
    import docx
    d = docx.Document(io.BytesIO(rp.to_docx(_sample_report())))
    text = [p.text for p in d.paragraphs]
    assert "SimLink raporu — Deneme" in text and "1. Numune ve girdiler" in text and "2. Sonuçlar" in text
    assert len(d.tables) == 2 and d.tables[0].cell(1, 0).text == "Çap D"
    assert len(d.inline_shapes) == 2


def test_html_embeds_images():
    h = rp.to_html(_sample_report())
    assert h.count('src="data:image/png;base64,') == 2 and "<h2>1. Numune ve girdiler</h2>" in h
    assert "<table" in h and "Çap D" in h


@pytest.mark.skipif(rp.find_edge() is None, reason="Edge yok")
def test_pdf_bytes():
    b = rp.to_pdf(_sample_report())
    assert b[:4] == b"%PDF" and len(b) > 20_000


def test_pdf_without_edge_raises(tmp_path):
    with pytest.raises(rp.EdgeMissing, match="PDF için Microsoft Edge bulunamadı; Word olarak kaydet."):
        rp.to_pdf(_sample_report(), edge=tmp_path / "yok.exe")


def test_report_endpoint_docx_and_pdf(fake_client):
    s = _plate_run(fake_client)
    r = fake_client.get("/api/run/report?fmt=docx")
    assert r.status_code == 200 and r.content[:2] == b"PK"
    stem = rp.file_stem(Path(s["folder"]))
    assert f'filename="{stem}.docx"' in r.headers["content-disposition"]
    if rp.find_edge() is not None:
        r = fake_client.get("/api/run/report?fmt=pdf")
        assert r.status_code == 200 and r.content[:4] == b"%PDF" and r.headers["content-type"] == "application/pdf"


def test_report_before_run_404(fake_client):
    r = fake_client.get("/api/run/report?fmt=pdf")
    assert r.status_code == 404 and r.json()["error"] == {"message": "Henüz bir çalışma yok.", "field": "report"}


def test_report_bad_fmt_422(fake_client):
    _plate_run(fake_client)
    assert fake_client.get("/api/run/report?fmt=xls").status_code == 422


def test_report_pdf_without_edge_503(fake_client, monkeypatch):
    _plate_run(fake_client)
    monkeypatch.setattr(rp, "find_edge", lambda: None)
    r = fake_client.get("/api/run/report?fmt=pdf")
    assert r.status_code == 503 and r.json()["error"]["message"] == rp.EDGE_MISSING
    assert fake_client.get("/api/run/report?fmt=docx").status_code == 200


def test_report_blocked_while_calibrating(fake_client):
    from webapi import jobs
    _plate_run(fake_client)
    fake_client.app.state.calib.state = jobs.SOLVING
    r = fake_client.get("/api/run/report?fmt=docx")
    assert r.status_code == 409 and r.json()["error"]["message"] == "Ters çözüm sürüyor; bitince raporu kaydet."


def test_report_ready_says_if_pdf_is_possible(fake_client, monkeypatch):
    _plate_run(fake_client)
    monkeypatch.setattr(rp, "find_edge", lambda: None)
    assert fake_client.get("/api/run/report/ready").json() == {"pdf": False}
    monkeypatch.setattr(rp, "find_edge", lambda: Path(__file__))
    assert fake_client.get("/api/run/report/ready").json() == {"pdf": True}


def test_pdf_timeout_is_a_turkish_message(monkeypatch, tmp_path):
    import subprocess

    def slow(*a, **k):
        raise subprocess.TimeoutExpired(a[0], 90)
    monkeypatch.setattr(subprocess, "run", slow)
    with pytest.raises(RuntimeError, match="^PDF 90 saniyede oluşturulamadı; Word olarak kaydetmeyi dene.$"):
        rp.to_pdf(_sample_report(), edge=Path(__file__))


def test_results_table_number_column_is_no(fake_client):
    rep = rp.build(Path(_plate_run(fake_client)["folder"]))
    assert any(b.header[:2] == ["No", "durum"] for b in rep.blocks if isinstance(b, rp.Table))


def test_report_pdf_failure_message_reaches_user(fake_client, monkeypatch):
    _plate_run(fake_client)

    def fails(rep, edge=None):
        raise RuntimeError("PDF 90 saniyede oluşturulamadı; Word olarak kaydetmeyi dene.")
    monkeypatch.setattr(rp, "to_pdf", fails)
    r = fake_client.get("/api/run/report?fmt=pdf")
    assert r.status_code == 500 and r.json()["error"]["message"] == "PDF 90 saniyede oluşturulamadı; Word olarak kaydetmeyi dene."


def test_pdf_waits_for_the_end_of_file(monkeypatch, tmp_path):
    """A PDF whose size stopped changing but has no %%EOF yet is not handed out."""
    import subprocess

    def partial(args, **k):
        Path(next(a for a in args if a.startswith("--print-to-pdf=")).split("=", 1)[1]).write_bytes(b"%PDF-1.7 half")
    monkeypatch.setattr(subprocess, "run", partial)
    monkeypatch.setattr(rp, "PDF_TIMEOUT", 2)
    with pytest.raises(RuntimeError, match="^PDF 90 saniyede"):
        rp.to_pdf(_sample_report(), edge=Path(__file__))


def test_area_lives_in_the_templates():
    from simlink.templates.flat import FlatTensileTemplate
    from simlink.templates.tensile import TensileTemplate
    assert FlatTensileTemplate.area({"W": 12.5, "t": 3}) == 37.5
    assert TensileTemplate.area({"D": 10}) == pytest.approx(78.5398, rel=1e-5)


def test_report_flat_inverse_says_it_was_tried_on_a_real_test(fake_client):
    folder = Path(_flat_run(fake_client)["folder"])
    assert fake_client.post("/api/calibrate").status_code == 200
    calib_done(fake_client)
    paras = [b.text for b in rp.build(folder).blocks if isinstance(b, rp.Para)]
    assert rp.FLAT_TRIED_NOTE in paras
    assert not any(t.startswith("Not: Bu özellik henüz") for t in paras)
    assert rp.FLAT_TRIED_NOTE.startswith("Not: Yassı numunede gerçek bir Al6061 testiyle denendi")


def test_report_mesh_table_has_local_columns(fake_client):
    folder = Path(_tensile_run(fake_client)["folder"])
    for _ in range(2):  # fake numbers: the plastic strain settles on the fifth mesh
        assert fake_client.post("/api/run/refine").status_code == 200
        wait_done(fake_client)
    rep = rp.build(folder)
    tables = [b for b in rep.blocks if isinstance(b, rp.Table)]
    steps = next(t for t in tables if "en büyük eşdeğer plastik gerinim" in t.header)
    assert steps.header[:4] == ["Ağ", "Eleman", "F_max [N]", "Değişim %"] and len(steps.rows) == 5
    paras = [b.text for b in rep.blocks if isinstance(b, rp.Para)]
    assert any(t.startswith("Sonsuz ince ağda tahmini değer (Richardson):") for t in paras)


def test_report_old_folder_without_locals(fake_client):
    folder = Path(_tensile_run(fake_client)["folder"])
    mh = pd.read_csv(folder / "ag_gecmisi.csv", encoding="utf-8-sig")
    mh[["durum", "ag", "eleman_sayisi", "deger"]].to_csv(folder / "ag_gecmisi.csv", index=False, encoding="utf-8-sig")
    rep = rp.build(folder)
    assert not any("en büyük eşdeğer plastik gerinim" in t.header for t in rep.blocks if isinstance(t, rp.Table))


def test_report_marks_a_failed_mesh(fake_client):
    folder = Path(_tensile_run(fake_client)["folder"])
    mh = pd.read_csv(folder / "ag_gecmisi.csv", encoding="utf-8-sig")
    extra = {c: None for c in mh.columns} | {"durum": 1, "ag": int(mh["ag"].max()) + 1}
    pd.concat([mh, pd.DataFrame([extra])]).to_csv(folder / "ag_gecmisi.csv", index=False, encoding="utf-8-sig")
    steps = next(t for t in rp.build(folder).blocks if isinstance(t, rp.Table) and "en büyük eşdeğer plastik gerinim" in t.header)
    assert steps.rows[-1][0].endswith("çözülemedi")


def test_report_after_a_refine_that_lost_ansys(fake_client, monkeypatch):
    from simlink.runner import REFINE_DIED_MSG
    from webapi import jobs
    _tensile_run(fake_client)

    def died(template, cases, results, folder, mapdl_factory, meta, on_update):
        for r in results:
            r.message = REFINE_DIED_MSG
        return results
    monkeypatch.setattr(jobs.runner, "refine_study", died)
    assert fake_client.post("/api/run/refine").status_code == 200
    s = wait_done(fake_client)
    assert s["state"] == "hata" and s["rows"] and s["folder"]
    r = fake_client.get("/api/run/report", params={"fmt": "docx"})
    assert r.status_code == 200 and r.content[:2] == b"PK"


def test_report_for_a_notched_sweep(fake_client):
    from test_api import _ap50_material, _compare
    _ap50_material(fake_client)
    _compare(fake_client)
    base = {p["name"]: p["default"] for p in fake_client.get("/api/templates").json()[2]["params"]}
    base["d"] = 6.35
    fake_client.post("/api/run", json={"template": "notched", "base": base, "sweep": {"d": [5.35, 7.35, 3]}})
    folder = Path(wait_done(fake_client)["folder"])
    rep = rp.build(folder)
    r = fake_client.get("/api/run/report", params={"fmt": "docx"})
    assert r.status_code == 200 and len([b for b in rep.blocks if isinstance(b, rp.Table)]) >= 2
    import json
    inp = json.loads((folder / "inputs.json").read_text(encoding="utf-8"))
    res = pd.read_csv(folder / "results.csv")
    cases = [{k: row[k] for k in base} for _, row in res.iterrows()]
    series, *_ = rp._main_series("notched", folder, inp, res, cases)
    assert [s["name"] for s in series][-3:] == ["ANSYS d=5.35", "ANSYS d=6.35", "ANSYS d=7.35"]
    paras = [b.text for b in rep.blocks if isinstance(b, rp.Para)]
    assert any(t.startswith("Durum 2 (tarama öncesi ölçüler): ANSYS tepe kuvveti") for t in paras)


def test_report_does_not_call_an_unmeasured_local_value_converged(fake_client):
    folder = Path(_tensile_run(fake_client)["folder"])
    mh = pd.read_csv(folder / "ag_gecmisi.csv", encoding="utf-8-sig")
    mh["epeq_max"] = None
    mh.to_csv(folder / "ag_gecmisi.csv", index=False, encoding="utf-8-sig")
    table = next(b for b in rp.build(folder).blocks if isinstance(b, rp.Table) and b.header[-1] == "Sonuç")
    assert table.rows[0][-1].endswith("yerel değerlerin değişimi ölçülemedi")


def test_report_counts_only_solved_cases_and_labels_partial_curves(fake_client):
    folder = Path(_plate_run(fake_client, {"d": [10, 60, 3]})["folder"])
    paras = [b.text for b in rp.build(folder).blocks if isinstance(b, rp.Para)]
    assert any(t.startswith("3 durumun 2 tanesi tam çözüldü;") for t in paras)
    import json
    folder = Path(_tensile_run(fake_client)["folder"])
    res = pd.read_csv(folder / "results.csv", encoding="utf-8-sig")
    res["durum"], res["uts_diff_pct"] = "hedefe ulaşılamadı", None
    inp = json.loads((folder / "inputs.json").read_text(encoding="utf-8"))
    series, *_ = rp._main_series("tensile", folder, inp, res, inp["cases"])
    assert series[-1]["name"] == "ANSYS (SimLink) — yarım eğri"
    lines = rp._comparison("tensile", res)
    assert lines[0].endswith("çözüm tepe kuvvetine ulaşmadı") and lines[1].startswith("Bu eğri yarım kaldı")


def test_inverse_verdict_says_if_the_limit_was_met(tmp_path):
    assert rp._verdict(tmp_path, 1.9, "tr") == "Bu fark %2 kabul sınırının içinde."  # an older run: no summary file
    (tmp_path / "ozet.json").write_text('{"eski_fark_yuzde": 6.16}', encoding="utf-8")
    assert rp._verdict(tmp_path, 3.92, "tr").endswith("yeterli uyum sağlanamadı. Eski tahminle fark %6.16.")
    assert rp._verdict(tmp_path, 7.0, "tr").endswith("eski tahmin kalıyor.")


def test_a_run_saved_before_the_merge_opens_without_the_old_app_name(fake_client):
    """Older runs stored their source as "MaterialFit: <file>"; the report names just the file, as for new runs."""
    folder = Path(_tensile_run(fake_client)["folder"])
    f = folder / "inputs.json"
    inp = json.loads(f.read_text(encoding="utf-8"))
    inp["material"]["source"] = "MaterialFit: çelik.csv"
    f.write_text(json.dumps(inp, ensure_ascii=False), encoding="utf-8")
    rows = [r for b in rp.build(folder).blocks if isinstance(b, rp.Table) for r in b.rows]
    assert ["Kaynak", "çelik.csv"] in rows
