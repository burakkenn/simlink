"""SimLink's settings file, including the one-time import from the old MaterialFit app."""
import json
import threading
import time

import pytest

from webapi import settings


@pytest.fixture
def local(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    return tmp_path


def fake_materialfit(local, data):
    f = local / "MaterialFit" / "settings.json"
    f.parent.mkdir(parents=True)
    f.write_text(json.dumps(data), encoding="utf-8")
    return f


def test_settings_imports_materialfit_once(local):
    old = fake_materialfit(local, {"theme": "dark", "lang": "en"})
    before = old.read_text(encoding="utf-8")
    path = settings.default_path()
    got = settings.load(path)
    assert (got["theme"], got["lang"], got["step"]) == ("dark", "en", "mat")
    settings.save(path, {**got, "lang": "tr"})
    assert settings.load(path)["lang"] == "tr"  # SimLink's own file wins from now on
    assert settings.load(path)["theme"] == "dark"
    assert old.read_text(encoding="utf-8") == before  # MaterialFit's folder is never written


def test_import_only_fills_keys_simlink_lacks(local):
    fake_materialfit(local, {"theme": "dark", "lang": "en"})
    path = settings.default_path()
    settings.save(path, {"theme": "light"})
    assert settings.load(path) == {"theme": "light", "lang": "en", "step": "mat", "bay": "ready", "ai": "on", "ai_who": "chatgpt"}


def test_defaults_without_any_file(local):
    assert settings.load(settings.default_path()) == {"theme": "light", "lang": "tr", "step": "mat", "bay": "ready", "ai": "on", "ai_who": "chatgpt"}


def test_odd_materialfit_values_are_ignored(local):
    fake_materialfit(local, {"theme": "blue", "lang": 3})
    assert settings.load(settings.default_path()) == settings.DEFAULT


def test_step_roundtrip_and_invalid_falls_back(local):
    path = settings.default_path()
    settings.save(path, {"theme": "dark", "lang": "tr", "step": "sim"})
    assert settings.load(path)["step"] == "sim"
    settings.save(path, {"theme": "dark", "lang": "tr", "step": "zzz"})
    assert settings.load(path)["step"] == "mat"


def test_two_settings_saved_at_the_same_moment_are_both_kept(local, monkeypatch):
    path, load = settings.default_path(), settings.load

    def slow(p):
        got = load(p)
        time.sleep(0.05)
        return got
    monkeypatch.setattr(settings, "load", slow)
    both = [threading.Thread(target=settings.change, args=(path, w)) for w in ({"step": "sim"}, {"bay": "own"})]
    [q.start() for q in both]
    [q.join() for q in both]
    assert (load(path)["step"], load(path)["bay"]) == ("sim", "own")
