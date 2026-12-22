"""Ters çözüm (boyun sonrası eğriyi testten bul) over the API, with the fake ANSYS."""
import time
from pathlib import Path

import pytest

from test_api import _ap50_material, _material, _test_body, fake_client, wait_done  # noqa: F401 — fixture


def _solved(c):
    body = _material(c)
    base = {p["name"]: p["default"] for p in c.get("/api/templates").json()[1]["params"]}
    c.post("/api/run", json={"template": "tensile", "base": base, "sweep": {}})
    assert wait_done(c)["state"] == "bitti"
    return body


def calib_done(c, timeout=20):
    end = time.time() + timeout
    while time.time() < end:
        s = c.get("/api/calibrate").json()
        if s["state"] in ("bitti", "durduruldu", "hata"):
            return s
        time.sleep(0.02)
    raise AssertionError("ters çözüm bitmedi")


def test_calibrate_fake_settles(fake_client):
    _solved(fake_client)
    r = fake_client.post("/api/calibrate")
    assert r.status_code == 200, r.text
    s = calib_done(fake_client)
    assert s["state"] == "bitti", s
    best = s["best"]
    assert best["settled"] and best["pct"] < 0.5 and not best["edge"] and not best["worse"]
    assert 1 <= len(s["trials"]) <= s["max"] == 40 and s["old_pct"] > best["pct"]
    for k in ("old_fd", "new_fd", "test_fd", "old_table", "new_table"):
        assert len(s[k]) > 3, k
    folder = Path(s["folder"])
    assert folder.name == "ters_cozum" and (folder / "denemeler.csv").exists() and (folder / "egri.csv").exists()
    csv = fake_client.get("/api/calibrate/csv")
    assert csv.status_code == 200 and csv.text.splitlines()[0].startswith("Plastic Strain")


def test_calibrate_needs_finished_tensile_run(fake_client):
    _material(fake_client)
    r = fake_client.post("/api/calibrate")
    assert r.status_code == 422 and "Çöz" in r.json()["error"]["message"]


def test_calibrate_rejects_without_test_curve(fake_client):
    _ap50_material(fake_client)  # a Workbench table: no test curve
    base = {p["name"]: p["default"] for p in fake_client.get("/api/templates").json()[1]["params"]}
    fake_client.post("/api/run", json={"template": "tensile", "base": base, "sweep": {}})
    wait_done(fake_client)
    r = fake_client.post("/api/calibrate")
    assert r.status_code == 422 and r.json()["error"]["message"] == "Önce test eğrili bir malzeme yükle."


def test_calibrate_and_run_exclusive(fake_client, monkeypatch):
    _solved(fake_client)
    monkeypatch.setenv("SIMLINK_FAKE_DELAY", "0.05")
    assert fake_client.post("/api/calibrate").status_code == 200
    base = {p["name"]: p["default"] for p in fake_client.get("/api/templates").json()[1]["params"]}
    r = fake_client.post("/api/run", json={"template": "tensile", "base": base, "sweep": {}})
    assert r.status_code == 409 and r.json()["error"]["message"] == "Zaten bir çözüm sürüyor."
    assert fake_client.post("/api/calibrate").status_code == 409
    fake_client.post("/api/calibrate/stop")
    calib_done(fake_client)


def test_calibrate_stop_keeps_best(fake_client, monkeypatch):
    _solved(fake_client)
    monkeypatch.setenv("SIMLINK_FAKE_DELAY", "0.05")
    fake_client.post("/api/calibrate")
    end = time.time() + 10
    while len(fake_client.get("/api/calibrate").json()["trials"]) < 2 and time.time() < end:
        time.sleep(0.02)
    fake_client.post("/api/calibrate/stop")
    s = calib_done(fake_client)
    assert s["state"] == "durduruldu" and s["best"] is not None and len(s["trials"]) < 10
    expect = 409 if s["best"]["worse"] else 200  # a stopped search's best is offered only if it beats the old tail
    assert fake_client.post("/api/calibrate/apply").status_code == expect


def test_apply_changes_material_and_notched_uses_it(fake_client):
    _solved(fake_client)
    fake_client.post("/api/calibrate")
    s = calib_done(fake_client)
    r = fake_client.post("/api/calibrate/apply")
    assert r.status_code == 200 and "ters çözüm (w=" in r.json()["source"]
    assert fake_client.post("/api/calibrate/apply").status_code == 200  # applying twice is harmless
    from webapi import main
    assert fake_client.app.state.material.table[main.COLS[1]].iloc[-1] == pytest.approx(s["new_table"][-1][1])


def test_apply_stale_409(fake_client):
    body = _solved(fake_client)
    fake_client.post("/api/calibrate")
    calib_done(fake_client)
    body["single"]["nu"] = 0.31
    fake_client.post("/api/material/fit", json=body)  # a really different material after the search
    assert fake_client.get("/api/calibrate").json()["stale"]
    r = fake_client.post("/api/calibrate/apply")
    assert r.status_code == 409 and r.json()["error"]["message"] == "Malzeme değişti; ters çözümü yeniden çalıştır."


def test_worse_than_old_is_not_offered(fake_client, monkeypatch):
    """A found tail that misses the test more than MaterialFit's own guess must never replace it."""
    from simlink import calibrate as cal
    from webapi import calib
    real = cal.mismatch_pct
    calls = []

    def old_is_perfect(curve, target):
        calls.append(1)
        return 0.001 if len(calls) == 1 else real(curve, target)  # the first score is the old tail's
    monkeypatch.setattr(calib.cal, "mismatch_pct", old_is_perfect)
    _solved(fake_client)
    fake_client.post("/api/calibrate")
    s = calib_done(fake_client)
    assert s["best"]["worse"] and s["old_pct"] == 0.001
    r = fake_client.post("/api/calibrate/apply")
    assert r.status_code == 409 and r.json()["error"]["message"] == "Bulunan eğri eski tahminden iyi değil; eski tahmin kalıyor."


def test_old_tail_short_of_range_shows_no_percent(fake_client, monkeypatch):
    """The old tail solved but stopped short of the test: no '%1000000000' in the summary, apply still allowed."""
    from simlink import calibrate as cal
    from webapi import calib
    real = cal.mismatch_pct
    calls = []

    def old_fails(curve, target):
        calls.append(1)
        return cal.FAIL if len(calls) == 1 else real(curve, target)
    monkeypatch.setattr(calib.cal, "mismatch_pct", old_fails)
    _solved(fake_client)
    fake_client.post("/api/calibrate")
    s = calib_done(fake_client)
    assert s["state"] == "bitti" and s["old_pct"] is None and not s["best"]["worse"]
    assert fake_client.post("/api/calibrate/apply").status_code == 200


def test_locked_csv_does_not_end_the_search(fake_client, monkeypatch):
    """A results CSV held open in Excel (PermissionError on write) must not throw away the ANSYS work."""
    import pandas as pd

    def locked(*a, **k):
        raise PermissionError("dosya başka bir programda açık")
    _solved(fake_client)
    monkeypatch.setattr(pd.DataFrame, "to_csv", locked)
    fake_client.post("/api/calibrate")
    s = calib_done(fake_client)
    assert s["state"] == "bitti", s
    assert s["best"]["settled"]


def test_calibrate_after_flat_run_uses_flat_area(fake_client):
    from test_api import _flat_run
    s = _flat_run(fake_client)
    p = s["rows"][0]["params"]
    uts = max(stress for _, stress in s["test_curve"])
    assert fake_client.post("/api/calibrate").status_code == 200
    c = calib_done(fake_client)
    assert c["state"] == "bitti", c
    f_max = max(f for _, f in c["test_fd"])  # kN
    assert f_max == pytest.approx(uts * p["W"] * p["t"] / 1000, rel=1e-6)  # W·t, not πD²/4
    assert c["template"] == "flat"  # the card picks its note from the solve's own shape


def test_calibrate_after_a_stopped_refine(fake_client, monkeypatch):
    _solved(fake_client)
    monkeypatch.setenv("SIMLINK_FAKE_DELAY", "0.2")
    assert fake_client.post("/api/run/refine").status_code == 200
    fake_client.post("/api/run/stop")
    assert wait_done(fake_client)["state"] == "durduruldu"
    monkeypatch.setenv("SIMLINK_FAKE_DELAY", "0")
    assert fake_client.post("/api/calibrate").status_code == 200  # the run's results are still good
    calib_done(fake_client)


# ---- the search and the Malzeme step: the same material again, another one, another tab ------------------------
def _other(c):
    """Another tab's material: the same test cut by a different area."""
    body = _test_body(c)
    body["single"]["A0"] = 50.0
    return body


def test_the_same_material_again_keeps_a_finished_search(fake_client):
    body = _solved(fake_client)
    fake_client.post("/api/calibrate")
    s = calib_done(fake_client)
    r = fake_client.post("/api/material/fit", json=body)  # "Simülasyona geç →" once more, or a page reload
    assert r.status_code == 200 and not fake_client.get("/api/calibrate").json()["stale"]
    a = fake_client.post("/api/calibrate/apply", json={"material_id": r.json()["id"]})
    assert a.status_code == 200, a.text
    from webapi import main
    assert fake_client.app.state.material.table[main.COLS[1]].iloc[-1] == pytest.approx(s["new_table"][-1][1])
    assert a.json()["id"] == fake_client.app.state.material.id != r.json()["id"]


def test_the_same_material_again_while_the_search_runs(fake_client, monkeypatch):
    body = _solved(fake_client)
    monkeypatch.setenv("SIMLINK_FAKE_DELAY", "0.02")
    assert fake_client.post("/api/calibrate").status_code == 200
    assert fake_client.post("/api/material/fit", json=body).status_code == 200
    assert fake_client.get("/api/calibrate").json()["state"] in ("ANSYS açılıyor", "çözülüyor")
    s = calib_done(fake_client)
    assert s["state"] == "bitti" and not s["stale"]
    assert fake_client.post("/api/calibrate/apply").status_code == 200


def test_the_plain_material_after_an_applied_curve_is_the_searched_one(fake_client):
    """A reload hands the plain material over again: the found curve is offered again, not lost and not kept in secret."""
    body = _solved(fake_client)
    plain = fake_client.app.state.material
    fake_client.post("/api/calibrate")
    calib_done(fake_client)
    found = fake_client.post("/api/calibrate/apply").json()
    r = fake_client.post("/api/material/fit", json=body).json()
    assert fake_client.app.state.material is plain and r["id"] == plain.id != found["id"]
    assert not fake_client.get("/api/calibrate").json()["stale"]
    assert fake_client.post("/api/calibrate/apply").status_code == 200


def test_a_found_curve_never_replaces_another_tabs_material(fake_client):
    body = _solved(fake_client)
    fake_client.post("/api/calibrate")
    calib_done(fake_client)
    other = fake_client.post("/api/material/fit", json=_other(fake_client)).json()
    theirs = fake_client.app.state.material
    r = fake_client.post("/api/calibrate/apply")
    assert r.status_code == 409 and fake_client.app.state.material is theirs
    # the searched material is current again, but the page that asks still shows the other one
    fake_client.post("/api/material/fit", json=body)
    r = fake_client.post("/api/calibrate/apply", json={"material_id": other["id"]})
    assert r.status_code == 409 and r.json()["error"]["message"] == "Malzeme değişti; ters çözümü yeniden çalıştır."


def test_apply_twice_from_one_page_is_harmless(fake_client):
    _solved(fake_client)
    fake_client.post("/api/calibrate")
    calib_done(fake_client)
    mine = {"material_id": fake_client.app.state.material.id}
    a, b = (fake_client.post("/api/calibrate/apply", json=mine) for _ in range(2))  # a double click
    assert a.status_code == b.status_code == 200 and a.json()["id"] == b.json()["id"]


def test_a_search_never_starts_on_another_pages_material(fake_client):
    _solved(fake_client)
    mine = fake_client.app.state.material.id
    fake_client.post("/api/material/fit", json=_other(fake_client))
    r = fake_client.post("/api/calibrate", json={"material_id": mine})
    assert r.status_code == 409 and r.json()["error"]["field"] == "material_id"
    assert fake_client.get("/api/calibrate").json()["state"] == "boşta"
