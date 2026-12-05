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
