from fastapi.testclient import TestClient

from webapi.main import create_app


def make_client(tmp_path):
    (tmp_path / "index.html").write_text("<html>MF</html>", encoding="utf-8")
    return TestClient(create_app(dist_dir=tmp_path, settings_path=tmp_path / "s.json"))


AI = {"ai": "on", "ai_who": "chatgpt"}  # Yardımcı as it starts


def test_health(tmp_path):
    assert make_client(tmp_path).get("/api/health").json() == {"ok": True}


def test_settings_default_put_get(tmp_path):
    c = make_client(tmp_path)
    assert c.get("/api/settings").json() == {"theme": "light", "lang": "tr", "step": "mat", "bay": "ready", **AI}
    assert c.put("/api/settings", json={"theme": "dark"}).json() == {"theme": "dark", "lang": "tr", "step": "mat", "bay": "ready", **AI}
    assert c.get("/api/settings").json() == {"theme": "dark", "lang": "tr", "step": "mat", "bay": "ready", **AI}


def test_settings_invalid_theme(tmp_path):
    assert make_client(tmp_path).put("/api/settings", json={"theme": "blue"}).status_code == 422


def test_settings_corrupt_file(tmp_path):
    (tmp_path / "s.json").write_text("{not json", encoding="utf-8")
    assert make_client(tmp_path).get("/api/settings").json() == {"theme": "light", "lang": "tr", "step": "mat", "bay": "ready", **AI}


def test_language_and_theme_do_not_overwrite_each_other(tmp_path):
    c = make_client(tmp_path)
    c.put("/api/settings", json={"theme": "dark"})
    assert c.put("/api/settings", json={"lang": "en"}).json() == {"theme": "dark", "lang": "en", "step": "mat", "bay": "ready", **AI}
    c.put("/api/settings", json={"theme": "light"})
    assert make_client(tmp_path).get("/api/settings").json() == {"theme": "light", "lang": "en", "step": "mat", "bay": "ready", **AI}  # after a restart
    assert c.put("/api/settings", json={"lang": "de"}).status_code == 422


def test_settings_file_from_before_the_language_option(tmp_path):
    (tmp_path / "s.json").write_text('{"theme": "dark"}', encoding="utf-8")
    assert make_client(tmp_path).get("/api/settings").json() == {"theme": "dark", "lang": "tr", "step": "mat", "bay": "ready", **AI}


def test_sample(tmp_path):
    r = make_client(tmp_path).post("/api/mat/sample")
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
    r = make_client(tmp_path).post("/api/mat/load", files={"file": ("a.csv", data)})
    assert r.status_code == 200
    j = r.json()
    assert "Uzama (mm) (2)" in j["columns"]
    assert j["is_sample"] is False
    assert j["defaults"] == {"A0": None, "L0": None}


def test_upload_non_numeric(tmp_path):
    r = make_client(tmp_path).post("/api/mat/load", files={"file": ("a.txt", b"merhaba dunya\nbu bir yazi\n")})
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


def test_materialfit_validation_error_shape_is_unchanged(tmp_path):
    r = make_client(tmp_path).post("/api/mat/analyze", json={"file_id": "x"})
    assert r.status_code == 422
    assert r.json() == {"error": {"message": "Geçersiz istek.", "field": "mode"}}


def test_materialfit_unexpected_errors_keep_their_shape(tmp_path, monkeypatch):
    from webapi.material import main
    app = create_app(dist_dir=tmp_path, settings_path=tmp_path / "s.json")
    c = TestClient(app, raise_server_exceptions=False)
    for exc in (RuntimeError("boom"), ValueError("boom")):  # a ValueError must not take SimLink's 422 shape
        def crash(*_a, exc=exc, **_k):
            raise exc
        monkeypatch.setattr(main, "load_table", crash)
        r = c.post("/api/mat/sample")
        assert r.status_code == 500
        assert r.json() == {"error": {"message": "Beklenmeyen hata.", "field": "genel"}}


def test_materialfit_files_copied_once(tmp_path, monkeypatch):
    local = tmp_path / "local"
    old = local / "MaterialFit" / "files"
    old.mkdir(parents=True)
    (old / "a.pkl").write_bytes(b"old-a")
    (old / "b.pkl").write_bytes(b"old-b")
    monkeypatch.setenv("LOCALAPPDATA", str(local))
    new = local / "SimLink" / "files"
    new.mkdir(parents=True)
    (new / "b.pkl").write_bytes(b"already-here")
    make = lambda: create_app(dist_dir=tmp_path, settings_path=local / "SimLink" / "settings.json")  # noqa: E731
    make()
    assert (new / "a.pkl").read_bytes() == b"old-a"
    assert (new / "b.pkl").read_bytes() == b"already-here"  # never overwritten
    (new / "a.pkl").write_bytes(b"changed")
    make()
    assert (new / "a.pkl").read_bytes() == b"changed"  # copied once, not again
    assert sorted(p.name for p in old.iterdir()) == ["a.pkl", "b.pkl"]  # the old folder is untouched
    assert (old / "a.pkl").read_bytes() == b"old-a"


def test_failed_copy_of_one_old_file_does_not_stop_startup(tmp_path, monkeypatch):
    import shutil
    local = tmp_path / "local"
    old = local / "MaterialFit" / "files"
    old.mkdir(parents=True)
    for n in ("a.pkl", "b.pkl", "c.pkl"):
        (old / n).write_bytes(n.encode())
    monkeypatch.setenv("LOCALAPPDATA", str(local))
    real = shutil.copy2

    def flaky(src, dst, *a, **k):
        if "b.pkl" in str(src):
            raise PermissionError("locked")
        return real(src, dst, *a, **k)

    monkeypatch.setattr(shutil, "copy2", flaky)
    c = TestClient(create_app(dist_dir=tmp_path, settings_path=local / "SimLink" / "settings.json"))
    new = local / "SimLink" / "files"
    assert (new / "a.pkl").exists() and (new / "c.pkl").exists() and not (new / "b.pkl").exists()
    assert c.get("/api/health").json() == {"ok": True}


def test_an_interrupted_copy_is_never_taken_for_the_file(tmp_path, monkeypatch):
    """Half a copy under the real name would never be copied again, and that work could not be opened."""
    import shutil
    local = tmp_path / "local"
    old = local / "MaterialFit" / "files"
    old.mkdir(parents=True)
    (old / "a.pkl").write_bytes(b"whole file")
    monkeypatch.setenv("LOCALAPPDATA", str(local))
    new = local / "SimLink" / "files"
    make = lambda: create_app(dist_dir=tmp_path, settings_path=local / "SimLink" / "settings.json")  # noqa: E731
    with monkeypatch.context() as mp:
        def cut(src, dst, *a, **k):
            with open(dst, "wb") as f:
                f.write(b"whole")
            raise OSError("disk full")
        mp.setattr(shutil, "copy2", cut)
        make()
    assert not (new / "a.pkl").exists()
    make()
    assert (new / "a.pkl").read_bytes() == b"whole file"
    assert [p.name for p in new.glob("*.pkl")] == ["a.pkl"]
