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
    assert client.get("/api/settings").json() == {"theme": "light"}
    assert client.put("/api/settings", json={"theme": "dark"}).json() == {"theme": "dark"}
    assert client.get("/api/settings").json() == {"theme": "dark"}


def test_templates_lists_both(client):
    data = client.get("/api/templates").json()
    assert [t["key"] for t in data] == ["plate", "tensile"]
    plate = data[0]
    d = next(p for p in plate["params"] if p["name"] == "d")
    assert d["default"] == 10 and d["unit"] == "mm"
    assert plate["explanation_md"] and plate["main_output"] == "kt_net"


def test_spa_fallback_serves_index(client):
    r = client.get("/some/page")
    assert r.status_code == 200 and "simlink" in r.text


def test_sample_then_material_test_source(client):
    info = client.post("/api/material/sample").json()
    assert info["is_sample"] and info["defaults"] == {"A0": 78.5, "L0": 50}
    xi, yi = info["guess"]
    body = {"source": "test", "file_id": info["file_id"], "mode": "force_extension",
            "x_col": info["columns"][xi], "y_col": info["columns"][yi], "A0": 78.5, "L0": 50, "nu": 0.3}
    r = client.post("/api/material", json=body)
    assert r.status_code == 200, r.text
    m = r.json()
    assert 150000 < m["E"] < 250000 and m["yield_stress"] > 0 and len(m["test_curve"]) > 10


def test_material_csv_missing_columns_422(client):
    up = client.post("/api/material/load", files={"file": ("tablo.csv", b"a,b\n1,2\n", "text/csv")}).json()
    r = client.post("/api/material", json={"source": "csv", "file_id": up["file_id"], "E": 200000, "nu": 0.3})
    assert r.status_code == 422
    assert r.json()["error"]["field"] == "material" and "CSV başlıkları" in r.json()["error"]["message"]


def test_material_bad_file_id_422(client):
    r = client.post("/api/material", json={"source": "csv", "file_id": "yok", "E": 200000, "nu": 0.3})
    assert r.status_code == 422 and r.json()["error"]["field"] == "material"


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


def test_run_tensile_fake_with_sample(fake_client):
    info = fake_client.post("/api/material/sample").json()
    xi, yi = info["guess"]
    fake_client.post("/api/material", json={"source": "test", "file_id": info["file_id"], "mode": "force_extension",
                                            "x_col": info["columns"][xi], "y_col": info["columns"][yi],
                                            "A0": 78.5, "L0": 50, "nu": 0.3})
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
    info = fake_client.post("/api/material/sample").json()
    xi, yi = info["guess"]
    body = {"source": "test", "file_id": info["file_id"], "mode": "force_extension",
            "x_col": info["columns"][xi], "y_col": info["columns"][yi], "A0": 78.5, "L0": 50, "nu": 0.3}
    fake_client.post("/api/material", json=body)
    base = {p["name"]: p["default"] for p in fake_client.get("/api/templates").json()[1]["params"]}
    fake_client.post("/api/run", json={"template": "tensile", "base": base, "sweep": {}})
    s = wait_done(fake_client)
    first = s["test_curve"]
    assert first and len(first) > 10
    fake_client.post("/api/material", json={**body, "A0": 50.0})  # material changed after the run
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
