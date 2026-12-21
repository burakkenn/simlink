from fastapi.testclient import TestClient

from webapi.material.main import create_app


def make_client(tmp_path):
    (tmp_path / "index.html").write_text("<html>MF</html>", encoding="utf-8")
    return TestClient(create_app(dist_dir=tmp_path, settings_path=tmp_path / "s.json"))


def test_health(tmp_path):
    assert make_client(tmp_path).get("/api/health").json() == {"ok": True}


def test_settings_default_put_get(tmp_path):
    c = make_client(tmp_path)
    assert c.get("/api/settings").json() == {"theme": "light", "lang": "tr"}
    assert c.put("/api/settings", json={"theme": "dark"}).json() == {"theme": "dark", "lang": "tr"}
    assert c.get("/api/settings").json() == {"theme": "dark", "lang": "tr"}


def test_settings_invalid_theme(tmp_path):
    assert make_client(tmp_path).put("/api/settings", json={"theme": "blue"}).status_code == 422


def test_settings_corrupt_file(tmp_path):
    (tmp_path / "s.json").write_text("{not json", encoding="utf-8")
    assert make_client(tmp_path).get("/api/settings").json() == {"theme": "light", "lang": "tr"}


def test_language_and_theme_do_not_overwrite_each_other(tmp_path):
    c = make_client(tmp_path)
    c.put("/api/settings", json={"theme": "dark"})
    assert c.put("/api/settings", json={"lang": "en"}).json() == {"theme": "dark", "lang": "en"}
    c.put("/api/settings", json={"theme": "light"})
    assert make_client(tmp_path).get("/api/settings").json() == {"theme": "light", "lang": "en"}  # after a restart
    assert c.put("/api/settings", json={"lang": "de"}).status_code == 422


def test_settings_file_from_before_the_language_option(tmp_path):
    (tmp_path / "s.json").write_text('{"theme": "dark"}', encoding="utf-8")
    assert make_client(tmp_path).get("/api/settings").json() == {"theme": "dark", "lang": "tr"}


def test_sample(tmp_path):
    r = make_client(tmp_path).post("/api/sample")
    assert r.status_code == 200
    j = r.json()
    assert j["columns"] == ["Kuvvet (N)", "Uzama (mm)"]
    assert j["rows"] > 100
    assert j["defaults"] == {"A0": 78.5, "L0": 50}
    assert j["mode_guess"] == "force_extension"
    assert j["is_sample"] is True
    assert j["file_id"] and len(j["guess"]) == 2


def test_upload_duplicate_headers(tmp_path):
    data = "Kuvvet (N);Uzama (mm);Uzama (mm)\n1,0;0,1;0,2\n2,0;0,2;0,4\n3,0;0,3;0,6\n".encode("utf-8")
    r = make_client(tmp_path).post("/api/load", files={"file": ("a.csv", data)})
    assert r.status_code == 200
    j = r.json()
    assert "Uzama (mm) (2)" in j["columns"]
    assert j["is_sample"] is False
    assert j["defaults"] == {"A0": None, "L0": None}


def test_upload_non_numeric(tmp_path):
    r = make_client(tmp_path).post("/api/load", files={"file": ("a.txt", b"merhaba dunya\nbu bir yazi\n")})
    assert r.status_code == 422
    assert r.json()["error"]["field"] == "file"


def test_static_index(tmp_path):
    r = make_client(tmp_path).get("/")
    assert r.status_code == 200 and "MF" in r.text


def test_page_is_never_served_stale(tmp_path):
    """After an update the browser must fetch the new page instead of showing the old one."""
    from material.test_api_analyze import make_client
    c = make_client(tmp_path)
    for path in ("/", "/index.html", "/bir/yol"):
        assert c.get(path).headers.get("cache-control") == "no-cache"
