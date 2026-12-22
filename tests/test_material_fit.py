"""POST /api/material/fit: SimLink's material from exactly the request the Malzeme step sends to MaterialFit."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from material.synthetic import make_curve
from material.test_api_analyze import upload_stress_strain
from simlink.materials import COLS, material_from_csv, material_from_test
from webapi.main import create_app

AL6061 = (Path(__file__).resolve().parents[1] / "validation" / "material" / "raw" / "al6061"
          / "T_020_A_1_001_022_03.csv")


@pytest.fixture
def c(tmp_path):
    (tmp_path / "index.html").write_text("<html>x</html>", encoding="utf-8")
    return TestClient(create_app(dist_dir=tmp_path, settings_path=tmp_path / "s.json", out_root=tmp_path / "runs"))


def _al(c):
    if not AL6061.exists():
        pytest.skip("validation file not present")
    j = c.post("/api/mat/load", files={"file": (AL6061.name, AL6061.read_bytes())}).json()
    return {"file_id": j["file_id"], "mode": "stress_strain", "x_col": "Strain", "y_col": "Stress_MPa", "nu": 0.33}


def _table(resp_text):
    from io import StringIO
    return pd.read_csv(StringIO(resp_text))


def test_fit_defaults_equal_material_from_test(c):
    if not AL6061.exists():
        pytest.skip("validation file not present")
    r = c.post("/api/material/fit", json={"single": _al(c)})
    assert r.status_code == 200, r.text
    ref = material_from_test(AL6061, "stress_strain", "Strain", "Stress_MPa", nu=0.33)
    m = c.app.state.material
    assert np.isclose(m.E, ref.E, rtol=1e-12)
    assert np.allclose(m.table.to_numpy(), ref.table.to_numpy(), rtol=1e-12)
    assert m.source == AL6061.name and m.extra is None
    j = r.json()
    assert j["extra"] is None and j["E"] == m.E and set(j) >= {"E", "nu", "source", "fills", "missing", "extra"}


def test_fit_follows_E_fixed_and_range(c):
    body = {**_al(c), "E_fixed": 68900, "range": [40, 120]}
    assert c.post("/api/material/fit", json={"single": body}).status_code == 200
    rows = _table(c.post("/api/mat/export/csv", json=body).text)
    t = c.app.state.material.table
    assert len(t) == len(rows)
    assert np.allclose(t.to_numpy(), rows.to_numpy(), rtol=1e-5)  # the CSV is rounded text
    assert c.app.state.material.E == 68900


def _avg_body(c, n=3, drop=None):
    sp = [{**upload_stress_strain(c, *make_curve(sigma0=300.0 + 10 * i)), "included": True} for i in range(n)]
    if drop is not None:
        sp[drop]["included"] = False
    return {"specimens": sp, "nu": 0.3}


def test_fit_average_uses_included_only(c):
    body = _avg_body(c, drop=2)
    r = c.post("/api/material/fit", json={"average": body})
    assert r.status_code == 200, r.text
    m = c.app.state.material
    rows = _table(c.post("/api/mat/average/csv", json=body).text)
    assert np.allclose(m.table.to_numpy(), rows.to_numpy(), rtol=1e-5)
    assert len(m.extra) == 2 and len(r.json()["extra"]) == 2
    assert all(e["name"] == "a.csv" and len(e["strain"]) == len(e["stress"]) > 10 for e in m.extra)
    assert m.source == "Ortalama (2 numune)"


def test_fit_force_extension_needs_area(c):
    body = {**_al(c), "mode": "force_extension", "L0": 50}
    r = c.post("/api/material/fit", json={"single": body})
    assert r.status_code == 422
    e = r.json()["error"]
    assert e["field"] == "material" and e["message"]
    mf = c.post("/api/mat/analyze", json=body).json()["error"]["message"]
    assert e["message"] == mf


def test_fit_rejects_both_or_neither(c):
    a = _al(c)
    assert c.post("/api/material/fit", json={}).status_code == 422
    r = c.post("/api/material/fit", json={"single": a, "average": _avg_body(c)})
    assert r.status_code == 422 and r.json()["error"]["field"] == "material"


AP50 = Path(__file__).resolve().parents[1] / "docs" / "veri" / "AP50" / "AP50_malzeme.csv"


def _table_up(c, name=AP50.name, data=None):
    return c.post("/api/material/table", files={"file": (name, data or AP50.read_bytes(), "text/csv")})


def test_fit_table_source(c):
    up = _table_up(c)
    assert up.status_code == 200, up.text
    u = up.json()
    ref = material_from_csv(AP50, E=200000, nu=0.29)
    assert u["name"] == AP50.name and np.allclose(u["rows"], ref.table.to_numpy())
    r = c.post("/api/material/fit", json={"table": {"file_id": u["file_id"], "E": 200000, "nu": 0.29},
                                          "specimen": {"shape": "round", "D": 12.7}})
    assert r.status_code == 200, r.text
    m, j = c.app.state.material, r.json()
    assert m.E == 200000 and m.nu == 0.29 and np.allclose(m.table.to_numpy(), ref.table.to_numpy())
    assert m.eng_strain is None and j["test_curve"] is None and j["extra"] is None
    assert j["source"] == f"CSV: {AP50.name}"
    assert j["fills"]["tensile"] == {"D": 12.7} and j["missing"]["tensile"]["L0"] == "varsayılan — testte yok"


def test_table_is_still_there_after_a_restart(c, tmp_path):
    u = _table_up(c).json()
    again = TestClient(create_app(dist_dir=tmp_path, settings_path=tmp_path / "s.json", out_root=tmp_path / "runs"))
    assert again.get(f"/api/material/table/{u['file_id']}").json() == u
    r = again.post("/api/material/fit", json={"table": {"file_id": u["file_id"], "E": 70000, "nu": 0.3}})
    assert r.status_code == 200, r.text
    gone = again.get("/api/material/table/0123456789ab")
    assert gone.status_code == 422 and gone.json()["error"]["field"] == "file"


def test_a_table_that_is_there_but_cannot_be_read_is_not_missing(c, monkeypatch):
    """The page drops a work only when its file is gone (field "file"), never for a locked file."""
    from pathlib import Path as P
    u = _table_up(c).json()

    def locked(*a, **k):
        raise PermissionError("locked")
    with monkeypatch.context() as mp:
        mp.setattr(pd, "read_csv", locked)
        r = c.get(f"/api/material/table/{u['file_id']}")
        assert r.status_code == 422 and r.json()["error"]["field"] == "read"
    monkeypatch.setattr(P, "iterdir", locked)
    r = c.get(f"/api/material/table/{u['file_id']}")
    assert r.status_code == 422 and r.json()["error"]["field"] == "read"


def test_table_rejects_bad_values(c):
    u = _table_up(c).json()
    r = c.post("/api/material/fit", json={"table": {"file_id": u["file_id"], "E": 0, "nu": 0.3}})
    assert r.status_code == 422 and r.json()["error"]["field"] == "material"
    # E typed in MPa, as on the old material card (200000 GPa), or far too small
    for gpa, shown in ((200000, "200000"), (0.5, "0,5"), (1000.1, "1000,1")):
        r = c.post("/api/material/fit", json={"table": {"file_id": u["file_id"], "E": gpa * 1000, "nu": 0.3}})
        assert r.status_code == 422 and r.json()["error"] == {
            "message": f"E {shown} GPa olamaz: 1 ile 1000 GPa arasında olmalı. Değeri GPa olarak yaz, MPa olarak değil.",
            "field": "material"}
    for gpa in (1, 1000):  # the same limits as a test's fixed E
        assert c.post("/api/material/fit", json={"table": {"file_id": u["file_id"], "E": gpa * 1000, "nu": 0.3}}).status_code == 200
    bad = _table_up(c, "bos.csv", b"Plastic Strain [-],Stress [MPa]\n")
    assert bad.status_code == 422 and bad.json()["error"]["field"] == "file"


def test_fit_takes_exactly_one_source(c):
    table = {"file_id": _table_up(c).json()["file_id"], "E": 200000, "nu": 0.3}
    avg = _avg_body(c)
    single = {k: v for k, v in avg["specimens"][0].items() if k != "included"}
    for body in ({"table": table, "single": single}, {"table": table, "average": avg}, {"specimen": {"shape": "round"}}):
        r = c.post("/api/material/fit", json=body)
        assert r.status_code == 422 and r.json()["error"]["field"] == "material", r.text


def test_the_material_card_route_is_gone(c):
    assert c.post("/api/material", json={}).status_code in (404, 405)


def test_fit_average_curves_reach_the_run(tmp_path, monkeypatch):
    monkeypatch.setenv("SIMLINK_FAKE_MAPDL", "1")
    monkeypatch.setenv("SIMLINK_FAKE_DELAY", "0")
    from test_api import wait_done
    c = TestClient(create_app(dist_dir=tmp_path / "nodist", settings_path=tmp_path / "s.json", out_root=tmp_path / "runs"))
    assert c.post("/api/material/fit", json={"average": _avg_body(c)}).status_code == 200
    base = {p["name"]: p["default"] for p in c.get("/api/templates").json()[1]["params"]}
    assert c.post("/api/run", json={"template": "tensile", "base": base, "sweep": {}}).status_code == 200
    s = wait_done(c)
    assert s["state"] == "bitti", s
    assert [x["name"] for x in s["specimen_curves"]] == ["a.csv"] * 3
    assert len(s["specimen_curves"][0]["points"]) > 10


# ---- one server, several pages: which material a request means -------------------------------------------------
@pytest.fixture
def fc(tmp_path, monkeypatch):
    monkeypatch.setenv("SIMLINK_FAKE_MAPDL", "1")
    monkeypatch.setenv("SIMLINK_FAKE_DELAY", "0")
    return TestClient(create_app(dist_dir=tmp_path / "nodist", settings_path=tmp_path / "s.json", out_root=tmp_path / "runs"))


def _fit(c, body):
    r = c.post("/api/material/fit", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def _curve(c, sigma0):
    return {"single": upload_stress_strain(c, *make_curve(sigma0=sigma0))}


def _run_body(c, template, **extra):
    base = {p["name"]: p["default"] for t in c.get("/api/templates").json() if t["key"] == template for p in t["params"]}
    return {"template": template, "base": base, "sweep": {}, **extra}


def test_the_same_fit_keeps_the_material_and_its_id(c):
    a = _curve(c, 300.0)
    one = _fit(c, a)
    held = c.app.state.material
    again = _fit(c, a)
    assert one["id"] and again["id"] == one["id"] and c.app.state.material is held
    other = _fit(c, {"single": {**a["single"], "nu": 0.31}})
    assert other["id"] != one["id"] and c.app.state.material.nu == 0.31
    assert _fit(c, a)["id"] != other["id"]


def test_the_same_average_and_the_same_table_keep_the_material_too(c):
    avg = {"average": _avg_body(c)}
    assert _fit(c, avg)["id"] == _fit(c, avg)["id"]
    fewer = {"average": {**avg["average"], "specimens": [dict(s) for s in avg["average"]["specimens"]]}}
    fewer["average"]["specimens"][2]["included"] = False
    assert _fit(c, fewer)["id"] != _fit(c, avg)["id"]
    table = {"table": {"file_id": _table_up(c).json()["file_id"], "E": 200000, "nu": 0.3}}
    assert _fit(c, table)["id"] == _fit(c, table)["id"]


@pytest.mark.parametrize("template", ["tensile", "flat", "notched"])
def test_a_run_never_solves_another_pages_material(fc, template):
    from test_api import wait_done
    one, two = _curve(fc, 300.0), _curve(fc, 400.0)
    first = _fit(fc, one)
    _fit(fc, two)  # a second tab
    r = fc.post("/api/run", json=_run_body(fc, template, material_id=first["id"]))
    assert r.status_code == 409 and r.json()["error"]["field"] == "material_id", r.text
    assert fc.get("/api/run").json()["state"] == "boşta"
    back = _fit(fc, one)  # what the page then does
    assert fc.post("/api/run", json=_run_body(fc, template, material_id=back["id"])).status_code == 200
    s = wait_done(fc)
    assert s["state"] == "bitti", s
    if template != "notched":
        assert s["test_curve"] == back["test_curve"]


def test_a_run_after_a_restart_says_the_material_is_gone(fc):
    r = fc.post("/api/run", json=_run_body(fc, "tensile", material_id="eski"))
    assert r.status_code == 409 and r.json()["error"]["field"] == "material_id"


def test_a_run_without_an_id_uses_the_current_material_and_the_plate_needs_none(fc):
    from test_api import wait_done
    _fit(fc, _curve(fc, 300.0))
    two = _fit(fc, _curve(fc, 400.0))
    assert fc.post("/api/run", json=_run_body(fc, "tensile")).status_code == 200
    assert wait_done(fc)["test_curve"] == two["test_curve"]
    assert fc.post("/api/run", json=_run_body(fc, "plate", material_id="eski")).status_code == 200
    wait_done(fc)


def test_a_run_reads_the_material_once(fc, monkeypatch):
    """Another tab's material arriving while the run is being set up: template and test curve stay one material."""
    from test_api import wait_done
    from webapi import main
    one = _fit(fc, _curve(fc, 300.0))
    mine = fc.app.state.material
    _fit(fc, _curve(fc, 400.0))
    other, fc.app.state.material = fc.app.state.material, mine
    seen, real = [], main.make_tensile

    def slow(m):
        seen.append(m)
        fc.app.state.material = other
        return real(m)
    monkeypatch.setattr(main, "make_tensile", slow)
    assert fc.post("/api/run", json=_run_body(fc, "tensile", material_id=one["id"])).status_code == 200
    s = wait_done(fc)
    assert all(m is mine for m in seen) and s["test_curve"] == one["test_curve"]
