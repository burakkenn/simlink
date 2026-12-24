import math
from pathlib import Path
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

from webapi.main import create_app


@pytest.fixture
def client(tmp_path):
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<html>simlink</html>", encoding="utf-8")
    app = create_app(dist_dir=dist, settings_path=tmp_path / "settings.json", out_root=tmp_path / "runs")
    return TestClient(app)


def test_health(client):
    assert client.get("/api/health").json() == {"ok": True}


def test_settings_roundtrip(client):
    ai = {"ai": "on", "ai_who": "chatgpt"}  # Yardımcı as it starts
    assert client.get("/api/settings").json() == {"theme": "light", "lang": "tr", "step": "mat", "bay": "ready", **ai}
    assert client.put("/api/settings", json={"theme": "dark"}).json() == {"theme": "dark", "lang": "tr", "step": "mat", "bay": "ready", **ai}
    assert client.put("/api/settings", json={"lang": "en"}).json() == {"theme": "dark", "lang": "en", "step": "mat", "bay": "ready", **ai}
    assert client.get("/api/settings").json() == {"theme": "dark", "lang": "en", "step": "mat", "bay": "ready", **ai}


def test_templates_lists_both(client):
    data = client.get("/api/templates").json()
    assert [t["key"] for t in data][:2] == ["plate", "tensile"]
    plate = data[0]
    d = next(p for p in plate["params"] if p["name"] == "d")
    assert d["default"] == 10 and d["unit"] == "mm"
    assert plate["explanation_md"] and plate["main_output"] == "kt_net"


def test_spa_fallback_serves_index(client):
    r = client.get("/some/page")
    assert r.status_code == 200 and "simlink" in r.text


SAMPLE_SPEC = {"shape": "round", "D": 10.0, "L0": 50.0}
MF_FILE = Path(__file__).resolve().parents[1] / "samples" / "ornek_celik.csv"


def _upload(c, path=MF_FILE):
    """The user's own file, through the same route the Dosya yükle button uses."""
    return c.post("/api/material/load", files={"file": (path.name, path.read_bytes(), "text/csv")}).json()


def _test_body(c, **spec):
    """What the Simülasyon side gets from the Malzeme step for a force–extension test with these sizes."""
    j = c.post("/api/mat/load", files={"file": (MF_FILE.name, MF_FILE.read_bytes(), "text/csv")}).json()
    xi, yi = j["guess"]
    s = {**SAMPLE_SPEC, **spec}
    a0 = math.pi * s["D"] ** 2 / 4 if s["shape"] == "round" else s["width"] * s["thickness"]
    single = {"file_id": j["file_id"], "mode": "force_extension", "x_col": j["columns"][xi],
              "y_col": j["columns"][yi], "A0": a0, "L0": s["L0"], "nu": 0.3}
    return {"single": single, "specimen": s}


def _material(c, **spec):
    body = _test_body(c, **spec)
    r = c.post("/api/material/fit", json=body)
    assert r.status_code == 200, r.text
    return body


def _table_material(c, name, data):
    """A Workbench table loaded in Malzeme and handed over."""
    up = c.post("/api/material/table", files={"file": (name, data, "text/csv")})
    assert up.status_code == 200, up.text
    r = c.post("/api/material/fit", json={"table": {"file_id": up.json()["file_id"], "E": 200000, "nu": 0.3}})
    assert r.status_code == 200, r.text
    return r.json()


def test_sample_route_gone(client):
    assert client.post("/api/material/sample").status_code in (404, 405)
    info = _upload(client)
    assert set(info) == {"file_id", "name", "columns", "guess"}


def test_upload_then_material_of_a_test(client):
    r = client.post("/api/material/fit", json=_test_body(client))
    assert r.status_code == 200, r.text
    m = r.json()
    assert 150000 < m["E"] < 250000 and m["yield_stress"] > 0 and len(m["test_curve"]) > 10


def test_table_missing_columns_422(client):
    r = client.post("/api/material/table", files={"file": ("tablo.csv", b"a,b\n1,2\n", "text/csv")})
    assert r.status_code == 422
    assert r.json()["error"]["field"] == "file" and "CSV başlıkları" in r.json()["error"]["message"]


def test_table_bad_file_id_422(client):
    for file_id in ("yok", "0123456789ab", "../.."):
        r = client.post("/api/material/fit", json={"table": {"file_id": file_id, "E": 200000, "nu": 0.3}})
        assert r.status_code == 422 and r.json()["error"]["field"] == "file", r.text


def test_case_json_converts_tuples_and_nan():
    from simlink.runner import CaseResult
    from webapi.serialize import case_json
    r = CaseResult({"d": 10.0}, "tamam", outputs={"kt": float("nan"), "curve": [(0.0, 1.0), (1.0, 2.0)]},
                   flags=["ağ yetersiz"])
    j = case_json(r)
    assert j["outputs"] == {"kt": None, "curve": [[0.0, 1.0], [1.0, 2.0]]}
    assert j["status"] == "tamam" and j["flags"] == ["ağ yetersiz"] and j["reference"] is None


@pytest.fixture
def fake_client(tmp_path, monkeypatch):
    monkeypatch.setenv("SIMLINK_FAKE_MAPDL", "1")
    monkeypatch.setenv("SIMLINK_FAKE_DELAY", "0")
    app = create_app(dist_dir=tmp_path / "nodist", settings_path=tmp_path / "settings.json",
                     out_root=tmp_path / "runs")
    return TestClient(app)


def wait_done(c, timeout=10):
    import time
    end = time.time() + timeout
    while time.time() < end:
        s = c.get("/api/run").json()
        if s["state"] in ("bitti", "durduruldu", "hata"):
            return s
        time.sleep(0.02)
    raise AssertionError("iş bitmedi")


PLATE_BASE = {"W": 50, "L": 200, "t": 5, "d": 10, "F": 10000, "E": 210000, "nu": 0.3}


def test_cases_counts_invalid(fake_client):
    r = fake_client.post("/api/cases", json={"template": "plate", "base": PLATE_BASE,
                                             "sweep": {"d": [10, 60, 6]}}).json()
    assert r["n"] == 6 and r["n_invalid"] >= 1 and r["first_reason"]


def test_cases_bad_sweep_422(fake_client):
    r = fake_client.post("/api/cases", json={"template": "plate", "base": PLATE_BASE,
                                             "sweep": {"d": [1, 2, 3], "W": [1, 2, 3], "t": [1, 2, 3]}})
    assert r.status_code == 422 and r.json()["error"]["field"] == "sweep"


def test_run_plate_fake_to_bitti_and_csv(fake_client):
    assert fake_client.get("/api/run").json()["state"] == "boşta"
    r = fake_client.post("/api/run", json={"template": "plate", "base": PLATE_BASE, "sweep": {"d": [5, 25, 3]}})
    assert r.status_code == 200, r.text
    s = wait_done(fake_client)
    assert s["state"] == "bitti" and s["template"] == "plate"
    assert [row["status"] for row in s["rows"]] == ["tamam"] * 3
    kt = s["rows"][1]["outputs"]["kt_net"]
    assert kt == pytest.approx(2 + (1 - 15 / 50) ** 3, rel=0.01)
    csv = fake_client.get("/api/run/csv")
    assert csv.status_code == 200 and "kt_net" in csv.text


def test_run_tensile_without_material_422(fake_client):
    r = fake_client.post("/api/run", json={"template": "tensile", "base": {}, "sweep": {}})
    assert r.status_code == 422 and r.json()["error"]["field"] == "material"
    assert r.json()["error"]["message"] == "Önce malzemeyi yükle."


def test_run_tensile_fake_with_test_file(fake_client):
    _material(fake_client)
    base = {p["name"]: p["default"] for p in fake_client.get("/api/templates").json()[1]["params"]}
    assert fake_client.post("/api/run", json={"template": "tensile", "base": base, "sweep": {}}).status_code == 200
    s = wait_done(fake_client)
    assert s["state"] == "bitti", s
    out = s["rows"][0]["outputs"]
    assert out["max_diff_pct"] < 5 and len(out["eng_curve"]) > 10


def test_run_409_while_running(fake_client, monkeypatch):
    monkeypatch.setenv("SIMLINK_FAKE_DELAY", "0.2")
    body = {"template": "plate", "base": PLATE_BASE, "sweep": {"d": [5, 25, 3]}}
    assert fake_client.post("/api/run", json=body).status_code == 200
    r = fake_client.post("/api/run", json=body)
    assert r.status_code == 409 and r.json()["error"]["message"] == "Zaten bir çözüm sürüyor."
    fake_client.post("/api/run/stop")
    assert wait_done(fake_client)["state"] == "durduruldu"


def test_csv_and_report_only_of_the_run_the_page_shows(fake_client):
    fake_client.post("/api/run", json={"template": "plate", "base": PLATE_BASE, "sweep": {}})
    first = wait_done(fake_client)["folder"]
    assert fake_client.get("/api/run/csv", params={"run": first}).status_code == 200
    fake_client.post("/api/run", json={"template": "plate", "base": PLATE_BASE, "sweep": {}})
    second = wait_done(fake_client)["folder"]
    assert second != first
    for url in ("/api/run/csv", "/api/run/report?fmt=docx"):
        sep = "&" if "?" in url else "?"
        r = fake_client.get(f"{url}{sep}run={quote(first, safe='')}")
        assert r.status_code == 404 and "artık açık değil" in r.json()["error"]["message"], url
        assert fake_client.get(f"{url}{sep}run={quote(second, safe='')}").status_code == 200, url


def test_3d_and_pictures_of_another_mesh_are_refused(fake_client, monkeypatch):
    monkeypatch.setenv("CI", "true")
    _material(fake_client)
    base = {p["name"]: p["default"] for p in fake_client.get("/api/templates").json()[1]["params"]}
    fake_client.post("/api/run", json={"template": "tensile", "base": base, "sweep": {}})
    s = wait_done(fake_client)
    row, level = s["rows"][0], s["rows"][0]["mesh_level"]
    urls = [f"/api/run/scene/{row['scene']}", f"/api/run/picture/{row['pictures']['vonmises']}"]
    get = lambda url, v: fake_client.get(url, params={"run": s["folder"], "v": v}).status_code  # noqa: E731
    assert [get(u, level) for u in urls] == [200, 200]
    assert fake_client.post("/api/run/refine").status_code == 200
    assert wait_done(fake_client)["rows"][0]["mesh_level"] == level + 1
    assert [get(u, level) for u in urls] == [404, 404]  # a page that still shows the older mesh's numbers
    assert [get(u, level + 1) for u in urls] == [200, 200]
    # opened from the list: the same level is read back
    fake_client.post("/api/run", json={"template": "plate", "base": PLATE_BASE, "sweep": {}})
    wait_done(fake_client)
    assert fake_client.post("/api/runs/open", json={"folder": s["folder"]}).status_code == 200
    assert [get(u, level + 1) for u in urls] == [200, 200]


def test_csv_before_any_run_404(fake_client):
    r = fake_client.get("/api/run/csv")
    assert r.status_code == 404 and r.json()["error"]["field"] == "run"


def test_out_root_env(tmp_path, monkeypatch):
    monkeypatch.setenv("SIMLINK_FAKE_MAPDL", "1")
    monkeypatch.setenv("SIMLINK_FAKE_DELAY", "0")
    monkeypatch.setenv("SIMLINK_OUT_ROOT", str(tmp_path / "e2e-runs"))
    c = TestClient(create_app(dist_dir=tmp_path / "nodist", settings_path=tmp_path / "s.json"))
    c.post("/api/run", json={"template": "plate", "base": PLATE_BASE, "sweep": {}})
    s = wait_done(c)
    assert s["folder"].startswith(str(tmp_path / "e2e-runs"))


def test_sweep_step_cap_422(fake_client):
    r = fake_client.post("/api/cases", json={"template": "plate", "base": PLATE_BASE,
                                             "sweep": {"d": [5, 25, 5000], "W": [50, 60, 5000]}})
    assert r.status_code == 422 and r.json()["error"]["field"] == "sweep"
    assert "en fazla 20" in r.json()["error"]["message"]
    r = fake_client.post("/api/run", json={"template": "plate", "base": PLATE_BASE, "sweep": {"d": [5, 25, 21]}})
    assert r.status_code == 422 and fake_client.get("/api/run").json()["state"] == "boşta"


def test_job_keeps_test_curve_of_its_own_material(fake_client):
    body = _material(fake_client)
    base = {p["name"]: p["default"] for p in fake_client.get("/api/templates").json()[1]["params"]}
    fake_client.post("/api/run", json={"template": "tensile", "base": base, "sweep": {}})
    s = wait_done(fake_client)
    first = s["test_curve"]
    assert first and len(first) > 10
    changed = {**body, "single": {**body["single"], "A0": 50.0}}  # material changed after the run
    assert fake_client.post("/api/material/fit", json=changed).status_code == 200
    s = fake_client.get("/api/run").json()
    assert s["test_curve"] == first


def test_same_name_upload_keeps_the_earlier_file(client):
    from webapi import store
    a = client.post("/api/material/load", files={"file": ("tablo.csv", b"a,b\n1,2\n", "text/csv")}).json()
    b = client.post("/api/material/load", files={"file": ("tablo.csv", b"c,d\n3,4\n", "text/csv")}).json()
    assert a["columns"] == ["a", "b"] and b["columns"] == ["c", "d"] and b["name"] == "tablo.csv"
    assert store.get(a["file_id"]).read_bytes() == b"a,b\n1,2\n"


def test_fake_run_serves_pictures(fake_client):
    r = fake_client.post("/api/run", json={"template": "plate", "base": PLATE_BASE, "sweep": {"d": [5, 25, 2]}})
    assert r.status_code == 200
    s = wait_done(fake_client)
    assert [sorted(row["pictures"]) for row in s["rows"]] == [["deform", "vonmises"]] * 2
    name = s["rows"][1]["pictures"]["vonmises"]
    assert name == "case_002_vonmises.png"
    img = fake_client.get(f"/api/run/picture/{name}")
    assert img.status_code == 200 and img.headers["content-type"] == "image/png"
    assert img.content[:4] == b"\x89PNG"


def test_picture_endpoint_rejects_bad_names(fake_client):
    assert fake_client.get("/api/run/picture/case_001_vonmises.png").status_code == 404  # no run yet
    fake_client.post("/api/run", json={"template": "plate", "base": PLATE_BASE, "sweep": {}})
    wait_done(fake_client)
    for bad in ("results.csv", "..%2Fresults.csv", "inputs.json", "case_001_x.png", "case_1_vonmises.png"):
        r = fake_client.get(f"/api/run/picture/{bad}")
        assert r.status_code == 404, bad


def test_picture_of_an_older_run_is_404(fake_client):
    fake_client.post("/api/run", json={"template": "plate", "base": PLATE_BASE, "sweep": {}})
    s = wait_done(fake_client)
    name = s["rows"][0]["pictures"]["vonmises"]
    assert fake_client.get(f"/api/run/picture/{name}", params={"run": s["folder"]}).status_code == 200
    assert fake_client.get(f"/api/run/picture/{name}", params={"run": s["folder"] + "-eski"}).status_code == 404


def test_material_test_fills_tensile(client):
    m = client.post("/api/material/fit", json=_test_body(client)).json()
    assert m["fills"]["tensile"] == {"D": 10.0, "L0": 50.0}
    assert set(m["missing"]["tensile"]) == {"Lc", "R", "Dg"}
    assert m["fills"]["plate"] == {"E": m["E"], "nu": 0.3} and m["missing"]["plate"] == {}


def test_material_flat_specimen_fills(client):
    body = _test_body(client, shape="flat", D=None, width=10.0, thickness=7.85)
    r = client.post("/api/material/fit", json=body)
    assert r.status_code == 200, r.text
    m = r.json()
    assert m["missing"]["tensile"]["D"] == "varsayılan — test yassı" and m["fills"]["tensile"] == {"L0": 50.0}


def test_material_answer_has_flat(client):
    body = _test_body(client, shape="flat", D=None, width=12.7, thickness=3.175, L0=50.8)
    m = client.post("/api/material/fit", json=body).json()
    assert m["fills"]["flat"] == {"W": 12.7, "t": 3.175, "L0": 50.8}
    assert m["missing"]["tensile"]["D"] == "varsayılan — test yassı"


def test_material_bad_specimen_422(client):
    body = _test_body(client)
    body["specimen"]["D"] = -1.0
    r = client.post("/api/material/fit", json=body)
    assert r.status_code == 422 and r.json()["error"]["field"] == "material"
    assert "D" in r.json()["error"]["message"]


def test_table_material_without_sizes_fills_only_E_nu(client):
    m = _table_material(client, "t.csv", "Plastic Strain [-],Stress [MPa]\n0,300\n0.05,400\n0.1,450\n".encode())
    assert m["fills"] == {"plate": {"E": 200000.0, "nu": 0.3}, "tensile": {}, "flat": {}}
    assert m["missing"] == {"plate": {}, "tensile": {}, "flat": {}}


def test_run_writes_param_sources(fake_client):
    import json
    from pathlib import Path
    src = {"E": "testten", "d": "elle"}
    fake_client.post("/api/run", json={"template": "plate", "base": PLATE_BASE, "sweep": {}, "sources": src})
    s = wait_done(fake_client)
    inputs = json.loads((Path(s["folder"]) / "inputs.json").read_text(encoding="utf-8"))
    assert inputs["param_sources"] == src


AP50 = Path(__file__).resolve().parents[1] / "docs" / "veri" / "AP50"
NOTCH = {"D": 12.7, "d": 6.35, "r": 3.18, "Le": 25.4}


def _compare(c, names=("AP50_r3.18_test1.csv", "AP50_r3.18_test2.csv"), notch=NOTCH):
    ids = [_upload(c, AP50 / n)["file_id"] for n in names]
    return c.post("/api/compare", json={"files": ids, "x_col": "uzama_mm", "y_col": "kuvvet_N", "notch": notch})


def _ap50_material(c):
    return _table_material(c, "AP50_malzeme.csv", (AP50 / "AP50_malzeme.csv").read_bytes())


def test_templates_lists_three(client):
    data = client.get("/api/templates").json()
    assert [t["key"] for t in data][:3] == ["plate", "tensile", "notched"]
    assert data[2]["title"] == "Çentikli çekme" and [p["name"] for p in data[2]["params"]][:4] == ["D", "d", "r", "Le"]


def test_templates_lists_flat_last(client):
    data = client.get("/api/templates").json()
    assert [t["key"] for t in data] == ["plate", "tensile", "notched", "flat"]
    assert data[3]["title"] == "Yassı çekme numunesi" and data[3]["params"][0]["name"] == "W"


def test_compare_reads_ap50(client):
    r = _compare(client)
    assert r.status_code == 200, r.text
    out = r.json()
    assert [c["name"] for c in out["curves"]] == ["AP50_r3.18_test1.csv", "AP50_r3.18_test2.csv"]
    assert out["curves"][0]["points"][0] == [0.0, 0.0]
    assert out["pull"] == pytest.approx(0.042 * 25.4, abs=0.001)  # test2 still at ≥ 90 % of its peak at 0.042"
    assert out["fills"]["notched"] == {**NOTCH, "pull": out["pull"]}
    assert set(out["missing"]["notched"]) == {"Lc", "R", "Dg"}


def test_compare_empty_card_fills_nothing(client):
    out = client.post("/api/compare", json={"files": [], "x_col": "", "y_col": "", "notch": None}).json()
    assert out == {"curves": [], "pull": None, "fills": {"notched": {}}, "missing": {"notched": {}}}


def test_compare_bad_file_422(client):
    up = _upload(client, AP50 / "AP50_malzeme.csv")  # a material table is not a force–elongation file
    r = client.post("/api/compare", json={"files": [up["file_id"]], "x_col": "uzama_mm", "y_col": "kuvvet_N", "notch": NOTCH})
    assert r.status_code == 422 and r.json()["error"]["field"] == "compare"
    assert "AP50_malzeme.csv" in r.json()["error"]["message"]
    back = client.post("/api/material/load", files={"file": ("b.csv", b"uzama_mm,kuvvet_N\n0,0\n2,5\n1,6\n", "text/csv")}).json()
    r = client.post("/api/compare", json={"files": [back["file_id"]], "x_col": "uzama_mm", "y_col": "kuvvet_N", "notch": NOTCH})
    assert r.status_code == 422 and "azal" in r.json()["error"]["message"]


def test_run_notched_fake(fake_client):
    _ap50_material(fake_client)
    _compare(fake_client)
    base = {p["name"]: p["default"] for p in fake_client.get("/api/templates").json()[2]["params"]}
    r = fake_client.post("/api/run", json={"template": "notched", "base": base, "sweep": {}})
    assert r.status_code == 200, r.text
    s = wait_done(fake_client)
    assert s["state"] == "bitti", s
    assert len(s["rows"]) == 1
    out = s["rows"][0]["outputs"]
    assert "peak_diff_pct" in out and out["curve"][-1][0] == pytest.approx(base["pull"])
    assert [t["name"] for t in s["test_curves"]] == ["AP50_r3.18_test1.csv", "AP50_r3.18_test2.csv"]
    assert sorted(s["rows"][0]["pictures"]) == ["deform", "plastic", "vonmises"]


def test_run_notched_without_material_422(fake_client):
    r = fake_client.post("/api/run", json={"template": "notched", "base": {}, "sweep": {}})
    assert r.status_code == 422 and r.json()["error"]["field"] == "material"


def test_compare_error_forgets_old_curves(fake_client):
    _ap50_material(fake_client)
    assert _compare(fake_client).status_code == 200
    bad = _upload(fake_client, AP50 / "AP50_malzeme.csv")
    r = fake_client.post("/api/compare", json={"files": [bad["file_id"]], "x_col": "uzama_mm", "y_col": "kuvvet_N", "notch": NOTCH})
    assert r.status_code == 422
    base = {p["name"]: p["default"] for p in fake_client.get("/api/templates").json()[2]["params"]}
    fake_client.post("/api/run", json={"template": "notched", "base": base, "sweep": {}})
    s = wait_done(fake_client)
    assert s["test_curves"] == [] and "peak_diff_pct" not in s["rows"][0]["outputs"]


def test_fake_run_has_mesh_history(fake_client):
    _ap50_material(fake_client)
    _compare(fake_client)
    base = {p["name"]: p["default"] for p in fake_client.get("/api/templates").json()[2]["params"]}
    fake_client.post("/api/run", json={"template": "notched", "base": base, "sweep": {}})
    row = wait_done(fake_client)["rows"][0]
    assert row["mesh_level"] == 2 and [m["level"] for m in row["mesh"]] == [0, 1, 2]
    counts = [m["n_elem"] for m in row["mesh"]]
    assert counts == sorted(counts) and counts[0] > 0
    assert row["mesh"][-1]["value"] == row["outputs"]["F_max"] and "n_elem" not in row["outputs"]


def test_fake_plain_tensile_has_mesh_history(fake_client):
    _ap50_material(fake_client)
    base = {p["name"]: p["default"] for p in fake_client.get("/api/templates").json()[1]["params"]}
    fake_client.post("/api/run", json={"template": "tensile", "base": base, "sweep": {}})
    row = wait_done(fake_client)["rows"][0]
    assert row["status"] == "tamam" and row["mesh_level"] >= 1 and len(row["mesh"]) == row["mesh_level"] + 1
    counts = [m["n_elem"] for m in row["mesh"]]
    assert counts == sorted(counts) and row["mesh"][-1]["value"] == row["outputs"]["F_max"]


def _tensile_run(c):
    _material(c)
    base = {p["name"]: p["default"] for p in c.get("/api/templates").json()[1]["params"]}
    c.post("/api/run", json={"template": "tensile", "base": base, "sweep": {}})
    return wait_done(c)


FLAT_SPEC = {**SAMPLE_SPEC, "shape": "flat", "D": None, "width": 12.5, "thickness": 6.28}  # A0 ≈ 78.5 like D 10


def _flat_run(c):
    _material(c, **FLAT_SPEC)
    base = {p["name"]: p["default"] for p in c.get("/api/templates").json()[3]["params"]}
    base.update({"W": 12.5, "t": 6.28})
    c.post("/api/run", json={"template": "flat", "base": base, "sweep": {}})
    return wait_done(c)


def test_flat_run_keeps_test_curve(fake_client):
    import json
    s = _flat_run(fake_client)
    assert s["state"] == "bitti" and s["folder"].endswith("_flat"), s
    inp = json.loads((Path(s["folder"]) / "inputs.json").read_text(encoding="utf-8"))
    assert len(inp["test_curve"]) > 10
    assert s["rows"][0]["outputs"]["max_diff_pct"] is not None


def _notched_run(c):
    _ap50_material(c)
    _compare(c)
    base = {p["name"]: p["default"] for p in c.get("/api/templates").json()[2]["params"]}
    c.post("/api/run", json={"template": "notched", "base": base, "sweep": {}})
    return wait_done(c)


def test_run_folder_keeps_test_curve(fake_client):
    import json
    s = _tensile_run(fake_client)
    inp = json.loads((Path(s["folder"]) / "inputs.json").read_text(encoding="utf-8"))
    assert len(inp["test_curve"]) > 10 and len(inp["test_curve"][0]) == 2
    s = _notched_run(fake_client)
    inp = json.loads((Path(s["folder"]) / "inputs.json").read_text(encoding="utf-8"))
    assert [t["name"] for t in inp["test_curves"]] == ["AP50_r3.18_test1.csv", "AP50_r3.18_test2.csv"]
    assert len(inp["test_curves"][0]["points"]) > 10


def test_status_says_what_the_run_was_asked_for(fake_client):
    import json
    s = _tensile_run(fake_client)
    asked = s["inputs"]
    assert asked["base"] == s["rows"][0]["params"] and asked["sweep"] == {} and asked["fracture"] is None
    body = _test_body(fake_client)
    fit = lambda b: fake_client.post("/api/material/fit", json=b).json()  # noqa: E731
    a, other, again = fit(body), fit({**body, "single": {**body["single"], "nu": 0.27}}), fit(body)  # built again after another one: a new id, the same material
    assert other["digest"] != a["digest"]
    assert a["id"] != again["id"] and a["digest"] == again["digest"]
    assert asked["material"] == again["digest"]
    kept = json.loads((Path(s["folder"]) / "inputs.json").read_text(encoding="utf-8"))
    assert kept["asked"] == asked and "inputs" not in kept
    fake_client.post("/api/run", json={"template": "plate", "base": PLATE_BASE, "sweep": {"d": [5, 15, 2]}})
    asked = wait_done(fake_client)["inputs"]
    assert asked["sweep"] == {"d": [5, 15, 2]} and asked["material"] is None
    old = fake_client.post("/api/runs/open", json={"folder": s["folder"]}).json()
    assert old["inputs"] == s["inputs"]
    del kept["asked"]  # a run from before this was kept
    (Path(s["folder"]) / "inputs.json").write_text(json.dumps(kept), encoding="utf-8")
    assert "inputs" not in fake_client.post("/api/runs/open", json={"folder": s["folder"]}).json()


def test_fake_scene_belongs_to_the_fake_curve(fake_client):
    """The scrubber drives the 3D by the curve's index, so a fake run has to behave like a real one there."""
    import base64
    import json
    import numpy as np
    s = _tensile_run(fake_client)
    row = s["rows"][0]
    curve = row["outputs"]["curve"]
    frames = json.loads((Path(s["folder"]) / row["scene"]).read_text(encoding="utf-8"))["frames"]
    assert frames[-1]["i"] == len(curve) - 1

    def top(f, key):
        return float(np.abs(np.frombuffer(base64.b64decode(f[key]), "<f4")).max())
    for f in frames:  # as long as the curve says at that point
        assert top(f, "deform") / top(frames[-1], "deform") == pytest.approx(curve[f["i"]][0] / curve[-1][0], abs=1e-3)
    middle = frames[len(frames) // 2 - 1]
    assert top(middle, "plastic") < 0.7 * top(frames[-1], "plastic")


def test_fake_tensile_gives_local_outputs(fake_client):
    s = _tensile_run(fake_client)
    out = s["rows"][0]["outputs"]
    assert out["seqv_max"] > out["uts_sim"] and 0 < out["epeq_max"] < 1


# ---------------------------------------------------------------- refine (Ağı bir adım daha sıklaştır)

def test_templates_list_local_outputs(fake_client):
    t = {x["key"]: x for x in fake_client.get("/api/templates").json()}
    assert t["plate"]["local_outputs"] == [] and t["plate"]["mesh_dim"] == 2
    assert [k for k, _, _ in t["tensile"]["local_outputs"]] == ["seqv_max", "epeq_max"]
    assert t["flat"]["mesh_dim"] == 3


def test_refine_via_api_adds_a_mesh(fake_client):
    s = _tensile_run(fake_client)
    row = s["rows"][0]
    assert "yerel değer oturmadı" in row["flags"] and row["can_refine"] and row["next_seconds"] is not None
    assert row["unsettled"] == ["epeq_max"] and row["mesh"][-1]["local"]["epeq_max"] > 0
    r = fake_client.post("/api/run/refine")
    assert r.status_code == 200 and r.json()["mode"] == "refine" and r.json()["n"] == 1
    s2 = wait_done(fake_client)
    assert s2["state"] == "bitti" and s2["mode"] == "refine" and s2["error"] is None
    assert s2["rows"][0]["mesh_level"] == row["mesh_level"] + 1 and len(s2["rows"][0]["mesh"]) == len(row["mesh"]) + 1
    assert s2["test_curve"] == s["test_curve"]  # the run's extras stay


def test_refine_nothing_to_do_is_400(fake_client):
    fake_client.post("/api/run", json={"template": "plate", "base": PLATE_BASE, "sweep": {}})
    wait_done(fake_client)
    r = fake_client.post("/api/run/refine")
    assert r.status_code == 400 and r.json()["error"]["message"] == "Sıklaştırılacak bir durum yok."


def test_refine_before_any_run_is_400(fake_client):
    assert fake_client.post("/api/run/refine").status_code == 400


def test_refine_while_calibrating_is_409(fake_client, monkeypatch):
    _tensile_run(fake_client)
    monkeypatch.setenv("SIMLINK_FAKE_DELAY", "0.05")
    assert fake_client.post("/api/calibrate").status_code == 200
    r = fake_client.post("/api/run/refine")
    assert r.status_code == 409 and r.json()["error"]["message"] == "Zaten bir çözüm sürüyor."
    fake_client.post("/api/calibrate/stop")
    from test_calib_api import calib_done
    calib_done(fake_client)


def test_refine_stop_via_api(fake_client, monkeypatch):
    row = _tensile_run(fake_client)["rows"][0]
    monkeypatch.setenv("SIMLINK_FAKE_DELAY", "0.2")
    assert fake_client.post("/api/run/refine").status_code == 200
    fake_client.post("/api/run/stop")
    s = wait_done(fake_client)
    assert s["state"] == "durduruldu" and s["rows"][0]["status"] == "tamam"
    assert s["rows"][0]["mesh_level"] == row["mesh_level"] and s["rows"][0]["outputs"]["F_max"] == row["outputs"]["F_max"]


def test_pictures_are_not_cached(fake_client):
    s = _tensile_run(fake_client)
    name = s["rows"][0]["pictures"]["vonmises"]
    assert fake_client.get(f"/api/run/picture/{name}").headers.get("cache-control") == "no-store"


def test_case_json_cleans_nan_inside_mesh_rows():
    import json
    from simlink.runner import CaseResult
    from webapi.serialize import case_json
    r = CaseResult({}, "tamam", mesh=[{"level": 0, "n_elem": 10, "value": float("nan"),
                                       "local": {"epeq_max": float("nan")}, "seconds": 1.0}])
    j = case_json(r)
    json.dumps(j, allow_nan=False)
    assert j["mesh"][0]["local"]["epeq_max"] is None and j["mesh"][0]["value"] is None


def test_case_json_says_when_the_finest_mesh_is_reached():
    from simlink.runner import MAX_REFINE_LEVEL, CaseResult
    from webapi.serialize import case_json
    assert case_json(CaseResult({}, "tamam", mesh_level=MAX_REFINE_LEVEL))["at_limit"] is True
    assert case_json(CaseResult({}, "tamam", mesh_level=2))["at_limit"] is False


def _refine_job(monkeypatch, refine):
    from simlink.runner import CaseResult
    from webapi import jobs
    job = jobs.Job()
    r = CaseResult({}, "tamam", mesh_level=1)
    r.can_refine = True
    job._last = {"template": None, "cases": [{}], "results": [r], "folder": "x", "meta": None}
    job.state, job.mode, job.rows, job.folder, job.template = jobs.DONE, "solve", [], "x", "tensile"
    monkeypatch.setattr(jobs.runner, "refine_study", refine)
    return job, r


def test_refine_job_reports_ansys_death(monkeypatch):
    from simlink.runner import REFINE_DIED_MSG

    def died(template, cases, results, folder, mapdl_factory, meta, on_update):
        results[0].message = REFINE_DIED_MSG
        return results
    job, _ = _refine_job(monkeypatch, died)
    job.refine(lambda: None)
    job._thread.join(5)
    s = job.status()
    assert s["state"] == "hata" and "ANSYS kapandı" in s["error"] and s["rows"][0]["status"] == "tamam"


def test_refine_stop_while_opening_closes_ansys_cleanly(monkeypatch):
    from webapi import jobs
    closed = []
    monkeypatch.setattr(jobs.runner, "_close", lambda m: closed.append(m))

    def refine(template, cases, results, folder, mapdl_factory, meta, on_update):
        mapdl_factory()
    job, _ = _refine_job(monkeypatch, refine)
    m = object()

    def factory():
        job._stop.set()
        return m
    job.refine(factory)
    job._thread.join(5)
    assert closed == [m] and job.status()["state"] == "durduruldu"


# ---------------------------------------------------------------- sweep in the tensile templates

def test_notched_sweep_compares_only_the_test_size(fake_client):
    _ap50_material(fake_client)
    _compare(fake_client)
    base = {p["name"]: p["default"] for p in fake_client.get("/api/templates").json()[2]["params"]}
    base["d"] = 6.35
    body = {"template": "notched", "base": base, "sweep": {"d": [5.35, 7.35, 3]}}
    assert fake_client.post("/api/cases", json=body).json()["n"] == 3
    fake_client.post("/api/run", json=body)
    s = wait_done(fake_client)
    rows = s["rows"]
    assert [r["params"]["d"] for r in rows] == [5.35, 6.35, 7.35]
    assert ["peak_diff_pct" in r["outputs"] for r in rows] == [False, True, False]
    assert [r["reference"] is not None for r in rows] == [False, True, False]


def test_tensile_sweep_runs_every_case(fake_client):
    s = _tensile_run(fake_client)
    base = {k: v for k, v in s["rows"][0]["params"].items()}
    fake_client.post("/api/run", json={"template": "tensile", "base": base, "sweep": {"R": [5, 15, 3]}})
    rows = wait_done(fake_client)["rows"]
    assert len(rows) == 3 and all(r["status"] == "tamam" for r in rows)
    assert ["max_diff_pct" in r["outputs"] for r in rows] == [False, True, False]
    assert all(r["reference"] is not None for r in rows)  # the elastic hand formula fits every size


def test_calibrate_refuses_a_sweep(fake_client):
    from test_calib_api import _material
    _material(fake_client)
    base = {p["name"]: p["default"] for p in fake_client.get("/api/templates").json()[1]["params"]}
    fake_client.post("/api/run", json={"template": "tensile", "base": base, "sweep": {"R": [5, 15, 2]}})
    wait_done(fake_client)
    r = fake_client.post("/api/calibrate")
    assert r.status_code == 422 and r.json()["error"]["message"] == "Ters çözüm için tarama olmadan tek durum çöz."


def test_settings_accepts_step(client):
    assert client.put("/api/settings", json={"step": "sim"}).json()["step"] == "sim"
    assert client.get("/api/settings").json()["step"] == "sim"
    assert client.put("/api/settings", json={"step": "x"}).status_code == 422


def test_simlink_validation_error_shape_is_unchanged(client):
    r = client.put("/api/settings", json={"theme": "blue"})
    assert r.status_code == 422
    assert r.json() == {"error": {"message": "Geçersiz istek.", "field": "theme"}}


def test_simlink_unexpected_error_keeps_its_text(tmp_path, monkeypatch):
    from webapi import settings
    app = create_app(dist_dir=tmp_path / "nodist", settings_path=tmp_path / "s.json")
    monkeypatch.setattr(settings, "load", lambda p: (_ for _ in ()).throw(RuntimeError("boom")))
    r = TestClient(app, raise_server_exceptions=False).get("/api/settings")
    assert r.status_code == 500
    assert r.json() == {"error": {"message": "Beklenmeyen hata: boom", "field": "genel"}}
