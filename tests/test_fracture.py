import json
from pathlib import Path

import numpy as np
import pytest

from simlink import fracture, history, report
from simlink.templates.notched import KEEP
from test_api import (PLATE_BASE, _ap50_material, _compare, _tensile_run, fake_client,  # noqa: F401 — fixture
                      wait_done)

CURVE = [(0.0, 0.0), (1.0, 100.0), (2.0, 120.0), (3.0, 110.0)]
STRAINS = [0.0, 0.1, 0.3, 0.7]


def test_first_reach_interpolates():
    i, (dl, f) = fracture.first_reach(CURVE, STRAINS, 0.5)
    assert i == 3 and dl == pytest.approx(2.5) and f == pytest.approx(115)
    assert fracture.first_reach(CURVE, STRAINS, 0.8) is None


def test_strain_at():
    assert fracture.strain_at(CURVE, STRAINS, 1.5) == pytest.approx(0.2)
    assert fracture.strain_at(CURVE, STRAINS, 3.5) is None


def test_notched_test_points_ignore_the_broken_part():
    t = [{"points": [[0, 0], [1, 100], [2, 95], [3, 50], [4, 5]]}]
    assert fracture.notched_test_points(t, KEEP) == [(2.0, 95.0)]


def _run(c, template, frac, sweep=None, **changes):
    k = {"tensile": 1, "notched": 2}[template]
    base = {p["name"]: p["default"] for p in c.get("/api/templates").json()[k]["params"]}
    base.update(changes)
    return c.post("/api/run", json={"template": template, "base": base, "sweep": sweep or {}, "fracture": frac})


def _notched(c, frac, **kw):
    _ap50_material(c)
    pull = _compare(c).json()["pull"]
    r = _run(c, "notched", frac, **{"d": 6.35, "pull": pull, **kw})
    assert r.status_code == 200, r.text
    return wait_done(c)


def test_notched_find_then_use_gives_the_same_elongation_back(fake_client):
    s = _notched(fake_client, {"mode": "test"})
    out = s["rows"][0]["outputs"]
    x = [t[0] for t in s["fracture"]["tests"]]
    assert len(x) == 2 and out["crack_dl"] == pytest.approx(np.mean(x))
    assert out["eps_f_min"] < out["eps_f"] < out["eps_f_max"] and out["crack_place"]
    s = _notched(fake_client, {"mode": "manual", "eps_f": out["eps_f"]})
    now = s["rows"][0]["outputs"]
    assert now["crack_dl"] == pytest.approx(np.mean(x), rel=1e-6)
    assert now["crack_diff_pct"] == pytest.approx(0, abs=1e-3)
    assert now["curve"][-1] == pytest.approx([now["crack_dl"], now["crack_F"]])  # the curve ends at the crack


def test_notched_goes_past_pull_to_reach_the_limit(fake_client):
    free = _notched(fake_client, None, pull=0.5)["rows"][0]["outputs"]
    assert free["curve"][-1][0] == pytest.approx(0.5) and "crack_dl" not in free
    out = _notched(fake_client, {"mode": "manual", "eps_f": 0.55}, pull=0.5)["rows"][0]["outputs"]
    assert out["crack_dl"] > 0.5


def test_limit_not_reached_keeps_the_normal_result(fake_client):
    free = _notched(fake_client, None)["rows"][0]["outputs"]
    s = _notched(fake_client, {"mode": "manual", "eps_f": 2.9})
    out = s["rows"][0]["outputs"]
    assert s["rows"][0]["status"] == "tamam" and "crack_dl" not in out and 0 < out["eps_max"] < 2.9
    assert out["F_max"] == pytest.approx(free["F_max"])


def test_tensile_find_from_the_material_test(fake_client):
    _tensile_run(fake_client)
    assert _run(fake_client, "tensile", {"mode": "test"}).status_code == 200
    s = wait_done(fake_client)
    row = s["rows"][0]
    x = s["fracture"]["tests"][0][0]
    assert row["status"] == "tamam" and row["outputs"]["crack_dl"] == pytest.approx(x * row["params"]["L0"])
    assert row["outputs"]["eps_f"] > 0 and "eps_f_min" not in row["outputs"]  # one test: no range


def test_refusals(fake_client):
    _ap50_material(fake_client)
    bad = [_run(fake_client, "notched", {"mode": "test"}),  # no test uploaded
           _run(fake_client, "tensile", {"mode": "test"}),  # a hardening table has no test
           _run(fake_client, "notched", {"mode": "manual"}), _run(fake_client, "notched", {"mode": "manual", "eps_f": 0}),
           _run(fake_client, "notched", {"mode": "manual", "eps_f": 5})]
    _compare(fake_client)
    bad.append(_run(fake_client, "notched", {"mode": "test"}, sweep={"d": [5, 7, 3]}))
    for r in bad:
        assert r.status_code == 422 and r.json()["error"]["field"] == "fracture", r.text


def test_sweep_compares_only_the_tests_own_size(fake_client):
    _ap50_material(fake_client)
    _compare(fake_client)
    _run(fake_client, "notched", {"mode": "manual", "eps_f": 0.4}, sweep={"d": [5.35, 7.35, 3]}, d=6.35)
    rows = wait_done(fake_client)["rows"]
    assert all("crack_dl" in r["outputs"] for r in rows)
    assert ["crack_diff_pct" in r["outputs"] for r in rows] == [False, True, False]


def test_plate_ignores_the_setting(fake_client):
    r = fake_client.post("/api/run", json={"template": "plate", "base": PLATE_BASE, "sweep": {},
                                           "fracture": {"mode": "manual", "eps_f": 0.5}})
    assert r.status_code == 200 and "fracture" not in wait_done(fake_client)


def test_history_and_report_keep_the_crack(fake_client):
    live = _notched(fake_client, {"mode": "manual", "eps_f": 0.5})
    folder = Path(live["folder"])
    assert json.loads((folder / "inputs.json").read_text(encoding="utf-8"))["fracture"]["eps_f"] == 0.5
    old = history.load_run(folder)
    assert old["fracture"] == live["fracture"]
    for k in ("crack_dl", "crack_F"):
        assert old["rows"][0]["outputs"][k] == pytest.approx(live["rows"][0]["outputs"][k])
    assert old["rows"][0]["outputs"]["crack_place"] == live["rows"][0]["outputs"]["crack_place"]
    fake_client.post("/api/runs/open", json={"folder": live["folder"]})
    assert fake_client.get("/api/run").json()["fracture"] == live["fracture"]
    rep = report.build(folder)
    text = " ".join(b.text for b in rep.blocks if isinstance(b, (report.Para, report.Heading)))
    assert "Çatlak başlangıcı" in text and "çatlak" in text
