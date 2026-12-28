"""Rare cases a second look at the code found (28.12.2026)."""
import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from test_api import _material, _test_body, fake_client, wait_done  # noqa: F401
from test_calib_api import _solved, calib_done
from test_calibrate import _material as curve_material
from test_helper import signed  # noqa: F401

from simlink import calibrate as cal
from simlink import cleanup, history, materials, meshstats, runner, session
from simlink.materials import COLS
from simlink.part import doctor
from simlink.templates.base import ConvergenceError
from webapi import calib, jobs


# ---------------------------------------------------------------- meshes
def test_uneven_meshes_that_settle():
    n = [1000, 1728, 13824]
    assert meshstats.richardson([100 + 10 * (q / 1000) ** (-2 / 3) for q in n], n, 3) == pytest.approx(100)
    assert meshstats.richardson([100, 101, 103], [1000, 8000, 64000], 3) is None  # grows at even steps


class Blocked:
    key, main_output, local_outputs, tolerance = "x", "v", (("w", "w", "MPa"),), 0.1
    test_outputs, kept_outputs = (), ()

    def can_mesh(self, level):
        return level < 2

    def room_for_more(self, ok):
        return True

    def reference(self, p):
        return None

    def solve(self, m, p, level):
        return {"v": 100.0 + 50 * level, "w": 1.0, "n_elem": 1000 * 8 ** level}


def test_a_mesh_that_cannot_be_made_is_not_offered():
    assert runner._solve_case(Blocked(), None, {}).can_refine is False


def test_a_later_refine_forgets_what_the_earlier_one_said(tmp_path):
    class T(Blocked):
        def solve(self, m, p, level):
            raise ConvergenceError("no", {})
    res = runner.CaseResult({}, "tamam", outputs={"v": 1.0}, mesh_level=1, message=runner.REFINE_DIED_MSG)
    runner._refine_case(T(), None, {}, res, tmp_path, 1)
    assert res.refine_failed and res.message == ""


def test_an_older_meshs_pictures_go(tmp_path):
    (tmp_path / "case_001_vonmises.png").write_bytes(b"old")
    (tmp_path / "case_002_vonmises.png").write_bytes(b"other case")

    def save(*_):
        raise RuntimeError
    assert runner._pictures(SimpleNamespace(save_pictures=save), None, {}, tmp_path, 1) == {}
    assert [q.name for q in tmp_path.iterdir()] == ["case_002_vonmises.png"]


# ---------------------------------------------------------------- ANSYS
def test_any_ansys_version_is_known(monkeypatch):
    monkeypatch.setenv("SIMLINK_ANSYS_EXE", r"D:\x\mapdl_own.exe")
    assert all(cleanup._ansys_name(q) for q in ("ANSYS252.exe", "ansys261.exe", "MAPDL_own.exe"))
    assert not any(cleanup._ansys_name(q) for q in ("ANSYSWBU.exe", "python.exe", ""))
    said = '"ANSYS252.exe","77","Console","1","9 K"\n'
    monkeypatch.setattr(cleanup.subprocess, "run", lambda *a, **k: SimpleNamespace(stdout=said))
    assert cleanup._is_ansys(77)


def test_the_quick_check_forgets_its_ansys(tmp_path, monkeypatch):
    f = tmp_path / "p.pids"
    monkeypatch.setattr(cleanup, "PID_FILE", f)
    cleanup.record_pid(4321, f)
    m = SimpleNamespace(version=26.1, exit=lambda: None, _mapdl_process=SimpleNamespace(pid=4321))
    monkeypatch.setattr(session, "start_mapdl", lambda t: m)
    assert session.mapdl_available()[0] and f.read_text() == ""


# ---------------------------------------------------------------- material
def test_the_tests_curve_starts_where_the_table_does(tmp_path):
    e = np.linspace(0, 0.15, 1500)
    s = np.minimum(200e3 * e, 300 + 1200 * np.maximum(e - 0.0015, 0) ** 0.8)
    for slack in (0.0, 0.008):
        x = np.r_[np.linspace(0, slack, 30)[:-1], e + slack] if slack else e
        y = np.r_[np.zeros(29), s] if slack else s
        pd.DataFrame({"Strain (-)": x, "Stress (MPa)": y}).to_csv(tmp_path / "a.csv", index=False)
        m = materials.material_from_test(tmp_path / "a.csv", "stress_strain", "Strain (-)", "Stress (MPa)", 0.3)
        assert m.eng_strain[0] >= 0 and m.eng_strain[-1] == pytest.approx(0.15, abs=2e-4)
        eu, su = cal.uts_point(m)
        assert eu == pytest.approx(np.log(1.15), abs=2e-4)


def test_a_table_starts_at_zero_plastic_strain(tmp_path):
    for first in ("0,0", "0.002,350", "-0.01,250"):
        (tmp_path / "t.csv").write_text(f"{COLS[0]},{COLS[1]}\n{first}\n0.05,450\n")
        with pytest.raises(ValueError, match="ilk satırında"):
            materials.material_from_csv(tmp_path / "t.csv", 2e5, 0.3)


def test_the_tail_is_always_a_table_ansys_takes():
    m = curve_material()
    peak = replace(m, eng_strain=np.array([0, .002, .01, .02, .03, .04]), eng_stress=np.array([0, 400, 395, 390, 385, 380.0]))
    low = pd.DataFrame({COLS[0]: np.linspace(0, 1.4, 20), COLS[1]: np.linspace(20, 290, 20)})
    soft = replace(m, E=1000.0, table=low, eng_strain=np.array([0, 5.2, 5.3, 5.4, 5.5]), eng_stress=np.array([0, 50, 49, 48, 47.0]))
    for q in (peak, soft):
        for k in (0.0, cal.NEUTRAL, 1.0):
            t = cal.tail_table(q, k).to_numpy()
            assert t[0, 0] == 0 and (np.diff(t, axis=0) > 0).all()


def test_the_search_does_not_step_over_the_part_that_solves():
    m = curve_material()
    e, s = cal.target_range(m)
    ok = cal.tail_table(m, 0.39), cal.tail_table(m, 0.60)
    at = lambda t: float(np.interp(0.8, *t.to_numpy().T))  # noqa: E731

    def solve(mat):
        if not at(ok[0]) <= at(mat.table) <= at(ok[1]):
            raise ConvergenceError("no", {})
        return list(zip(np.r_[0, e], np.r_[0, s * 1.01]))
    f = cal.fit(m, solve)
    assert f.ok and 0.39 <= f.w <= 0.6


# ---------------------------------------------------------------- history, own parts
def test_a_run_whose_finer_mesh_did_not_solve_is_about(tmp_path):
    f = tmp_path / "20261228-120000_part"
    f.mkdir()
    (f / "inputs.json").write_text(json.dumps({"template": "part", "cases": [{}]}))
    pd.DataFrame([{"s_watch": 185.0, "durum": "tamam", "uyarilar": "ağ yakınsamadı"}]).to_csv(f / "results.csv", index=False)
    assert history.list_runs(tmp_path)[0]["summary"].startswith("≈")


def test_the_axis_of_a_face_of_two_triangles():
    s = doctor.Shape.__new__(doctor.Shape)
    s.of, s.cross = np.array([5, 5, 6]), np.array([[1.0, 0.1, 0], [1.0, -0.1, 0], [0, 0, 1.0]])
    assert np.abs(s.axis(5)) == pytest.approx([0, 0, 1])


def test_an_outer_edge_in_line_with_an_inner_one():
    tri = [[[0, 0, 10], [-5, 0, 10], [0, 10, 10]],  # beside the inner edge, y 0–10: on the side the wall's normal points to
           [[0, 20, 10], [5, 20, 10], [0, 30, 10]]]  # beside the outer one, y 20–30
    a, b = SimpleNamespace(id=1, normal=[-1, 0, 0]), SimpleNamespace(id=2, normal=[0, 0, 1])
    s = doctor.Shape.__new__(doctor.Shape)
    s.p, s.of, s.eps = np.array(tri, float), np.array([2, 2]), 1e-4
    s.part = SimpleNamespace(face=lambda i: {1: a, 2: b}[i])
    assert s.corner({"key": "e1-2-0", "ends": [[0, 0, 10], [0, 10, 10]]})
    assert s.corner({"key": "e1-2-1", "ends": [[0, 20, 10], [0, 30, 10]]}) is None


# ---------------------------------------------------------------- ters çözüm
def test_another_material_with_the_same_curve_is_solved_first(fake_client):  # noqa: F811
    body = _solved(fake_client)
    r = fake_client.post("/api/material/fit", json={**body, "single": {**body["single"], "nu": 0.35}}) if body.get("single") else None
    assert r is not None and r.status_code == 200, body
    r = fake_client.post("/api/calibrate")
    assert r.status_code == 422 and "bu malzemeyle" in r.json()["error"]["message"]


def test_a_new_search_leaves_nothing_of_the_old_one(fake_client, monkeypatch):  # noqa: F811
    _solved(fake_client)
    fake_client.post("/api/calibrate")
    folder = Path(calib_done(fake_client)["folder"])
    assert (folder / "egri.csv").exists()
    monkeypatch.setattr(cal, "mismatch_pct", lambda *_: cal.FAIL)
    fake_client.post("/api/calibrate")
    assert calib_done(fake_client)["state"] == "hata"
    assert not (folder / "egri.csv").exists() and fake_client.get("/api/calibrate/csv").status_code == 404


def test_stopped_while_ansys_opens_and_busy_until_it_is_closed(tmp_path):
    job, seen = calib.CalibJob(), []
    m = SimpleNamespace(exit=lambda: seen.append(job.busy))

    def factory():
        job.stop()
        return m
    job.start(curve_material(), {}, 0, tmp_path, factory)
    job.wait(20)
    assert job.state == jobs.STOPPED and seen == [True] and not job.trials


def test_nothing_to_apply(fake_client):  # noqa: F811
    assert fake_client.post("/api/calibrate/apply").status_code == 409


# ---------------------------------------------------------------- the login of the helper
def test_a_login_that_stays_on_the_disk_stays_on_the_page(signed, monkeypatch):  # noqa: F811
    def no(*_, **__):
        raise OSError
    monkeypatch.setattr(type(signed.vault), "save", no)
    monkeypatch.setattr(Path, "unlink", no)
    with pytest.raises(OSError):
        signed.logout()
    assert signed.state()["signed"]
