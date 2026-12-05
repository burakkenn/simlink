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
