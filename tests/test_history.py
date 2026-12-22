from pathlib import Path

import pytest

from simlink import history
from test_api import (PLATE_BASE, _ap50_material, _compare, _tensile_run, fake_client,  # noqa: F401 — fixture
                      wait_done)


def _plate_sweep(c):
    c.post("/api/run", json={"template": "plate", "base": PLATE_BASE, "sweep": {"d": [5, 25, 3]}})
    return wait_done(c)


def _notched_sweep(c):
    _ap50_material(c)
    _compare(c)
    base = {p["name"]: p["default"] for p in c.get("/api/templates").json()[2]["params"]}
    base["d"] = 6.35
    c.post("/api/run", json={"template": "notched", "base": base, "sweep": {"d": [5.35, 7.35, 3]}})
    return wait_done(c)


def test_run_label():
    assert history.run_label("20261210-150646_notched") == "10 Ara 15:06"
    assert history.run_label("20260105-090102-2_plate") == "5 Oca 09:01"


def test_list_runs_newest_first_with_summary(fake_client, tmp_path):
    _plate_sweep(fake_client)
    _notched_sweep(fake_client)
    runs = history.list_runs(tmp_path / "runs")
    assert [r["template"] for r in runs] == ["notched", "plate"]
    n, p = runs
    assert n["n"] == 3 and n["n_ok"] == 3 and n["summary"].startswith("F_max ") and n["summary"].endswith(" kN")
    assert n["note"] == "d taraması" and n["label"] and Path(n["folder"]).is_dir()
    assert p["summary"].startswith("Kt ") and p["note"] == "d taraması"


def test_list_runs_skips_broken_folders(tmp_path):
    root = tmp_path / "runs"
    (root / "20261210-150646_notched").mkdir(parents=True)  # no results.csv: an interrupted start
    (root / "not_a_run").mkdir()
    assert history.list_runs(root) == [] and history.list_runs(tmp_path / "missing") == []


def test_load_run_rebuilds_what_the_live_run_showed(fake_client):
    live = _notched_sweep(fake_client)
    old = history.load_run(Path(live["folder"]))
    assert old["template"] == "notched" and old["folder"] == live["folder"]
    assert old["test_curves"] == live["test_curves"]
    for a, b in zip(old["rows"], live["rows"]):
        assert a["params"] == b["params"] and a["status"] == b["status"] and a["flags"] == b["flags"]
        assert a["outputs"]["F_max"] == pytest.approx(b["outputs"]["F_max"])
        assert ("peak_diff_pct" in a["outputs"]) == ("peak_diff_pct" in b["outputs"])
        assert len(a["outputs"]["curve"]) == len(b["outputs"]["curve"]) and a["pictures"] == b["pictures"]
        assert [m["n_elem"] for m in a["mesh"]] == [m["n_elem"] for m in b["mesh"]]
        assert a["mesh"][-1]["local"] == pytest.approx(b["mesh"][-1]["local"])
        assert a["mesh_level"] == b["mesh_level"] and a["unsettled"] == b["unsettled"]
        assert a["can_refine"] is False  # the ANSYS model is gone: solve again to refine


def test_load_tensile_run_has_engineering_curve(fake_client):
    live = _tensile_run(fake_client)
    old = history.load_run(Path(live["folder"]))
    a, b = old["rows"][0]["outputs"], live["rows"][0]["outputs"]
    assert a["eng_curve"][-1] == pytest.approx(b["eng_curve"][-1]) and old["test_curve"] == live["test_curve"]


# ---------------------------------------------------------------- API

def test_api_open_an_old_run_and_go_back(fake_client):
    first = _tensile_run(fake_client)
    latest = _tensile_run(fake_client)
    runs = fake_client.get("/api/runs").json()
    assert [r["folder"] for r in runs][:2] == [latest["folder"], first["folder"]]
    s = fake_client.post("/api/runs/open", json={"folder": first["folder"]}).json()
    assert s["folder"] == first["folder"] and s["state"] == "bitti" and s["old"] == runs[1]["label"]
    assert s["rows"][0]["can_refine"] is False
    name = s["rows"][0]["pictures"]["vonmises"]
    assert fake_client.get(f"/api/run/picture/{name}", params={"run": first["folder"]}).status_code == 200
    assert fake_client.get("/api/run/report", params={"fmt": "docx"}).status_code == 200
    r = fake_client.post("/api/run/refine")
    assert r.status_code == 400
    r = fake_client.post("/api/calibrate")
    assert r.status_code == 422 and r.json()["error"]["message"] == "Ters çözüm için önce bu çalışmayı yeniden Çöz."
    back = fake_client.post("/api/runs/back").json()
    assert back["folder"] == latest["folder"] and back["old"] is None
    assert back["rows"][0]["can_refine"] == latest["rows"][0]["can_refine"]
    assert fake_client.post("/api/run/refine").status_code == 200  # the latest run can refine again
    wait_done(fake_client)


def test_an_opened_run_has_the_path_of_the_list(fake_client, tmp_path):
    """The output folder may be reached by an alias (a link, a short 8.3 name): the page compares the two paths."""
    (tmp_path / "x").mkdir()
    fake_client.app.state.out_root = tmp_path / "x" / ".." / "runs"
    _plate_sweep(fake_client)
    listed = fake_client.get("/api/runs").json()[0]["folder"]
    assert ".." in listed
    assert fake_client.post("/api/runs/open", json={"folder": listed}).json()["folder"] == listed


def test_api_new_solve_closes_the_old_view(fake_client):
    first = _tensile_run(fake_client)
    _tensile_run(fake_client)
    fake_client.post("/api/runs/open", json={"folder": first["folder"]})
    s = _tensile_run(fake_client)
    assert s["old"] is None and fake_client.post("/api/runs/back").status_code == 400


def test_api_open_refuses_folders_outside_runs(fake_client, tmp_path):
    _tensile_run(fake_client)
    r = fake_client.post("/api/runs/open", json={"folder": str(tmp_path)})
    assert r.status_code == 404
    r = fake_client.post("/api/runs/open", json={"folder": str(tmp_path / "runs" / ".." / "settings.json")})
    assert r.status_code == 404


def test_api_reveal_opens_only_run_folders(fake_client, tmp_path):
    run = _tensile_run(fake_client)
    shown = []
    fake_client.app.state.reveal = shown.append
    assert fake_client.post("/api/runs/reveal", json={"folder": run["folder"]}).json() == {"ok": True}
    assert shown == [Path(run["folder"]).resolve()]
    assert fake_client.post("/api/runs/reveal", json={"folder": str(tmp_path)}).status_code == 404
    assert len(shown) == 1


def test_plate_run_curve_is_kt_against_dw(fake_client):
    live = _plate_sweep(fake_client)
    r = history.run_curves(Path(live["folder"]))
    assert [c["name"] for c in r["curves"]] == ["Kt_net"]
    pts = r["curves"][0]["points"]
    assert len(pts) == 3 and pts == sorted(pts)
    row = live["rows"][0]
    assert pts[0] == pytest.approx([row["params"]["d"] / row["params"]["W"], row["outputs"]["kt_net"]])


def test_api_curves_of_a_run_for_comparing(fake_client):
    live = _notched_sweep(fake_client)
    r = fake_client.get("/api/runs/curves", params={"folder": live["folder"]}).json()
    assert r["template"] == "notched" and r["label"]
    assert [c["name"] for c in r["curves"]] == ["d=5.35", "d=6.35", "d=7.35"]
    assert r["curves"][0]["points"][-1] == pytest.approx(list(live["rows"][0]["outputs"]["curve"][-1]))
