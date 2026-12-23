import base64
import gzip
import json
import time
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from parts import make

from simlink import report
from simlink.part import mesher
from simlink.part import report as part_report
from webapi import main, part


@pytest.fixture(scope="module")
def step(tmp_path_factory):
    return make("bracket", tmp_path_factory.mktemp("step") / "braket.step")


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SIMLINK_FAKE_MAPDL", "1")
    monkeypatch.setenv("SIMLINK_FAKE_DELAY", "0")
    app = main.create_app(dist_dir=tmp_path / "none", settings_path=tmp_path / "s" / "settings.json", out_root=tmp_path / "runs")
    with TestClient(app) as c:
        yield c
        app.state.part_job.stop()
        app.state.part_job.wait(60)


def opened(client, step, name="braket.step"):
    r = client.post("/api/part/open", files={"file": (name, step.read_bytes())})
    assert r.status_code == 200, r.text
    return r.json()


def face(view, kind, **want):
    for f in view["faces"]:
        if f["kind"] == kind and all(abs(f[k][i] - v) < 1e-3 for k, (i, v) in want.items()):
            return f["id"]
    raise AssertionError(kind)


def body(view, **change):
    return {"id": view["id"], "material": {"E": 68900, "nu": 0.33, "sy": 276, "rho": 2.7, "name": "Al 6061-T6"},
            "fixed": [face(view, "plane", normal=(0, -1), center=(0, 0))],
            "loads": [{"face": face(view, "plane", normal=(0, 1), center=(0, 70)), "value": 500, "unit": "N", "dir": "Z", "sign": -1}], **change}


def finish(client):
    for _ in range(600):
        st = client.get("/api/part/run").json()
        if st["state"] not in ("ANSYS açılıyor", "çözülüyor"):
            return st
        time.sleep(0.1)
    raise AssertionError("still running")


def test_open_solve_reopen(client, step, tmp_path):
    view = opened(client, step, "C:\\işler\\braket parça.step")
    assert view["name"] == "braket parça.step" and view["size"] == pytest.approx([70, 50, 70], abs=1e-3)
    tris = np.frombuffer(base64.b64decode(view["tris"]), "<u4")
    assert len(tris) % 3 == 0 and tris.max() < len(base64.b64decode(view["points"])) / 12
    r = client.post("/api/part/run", json=body(view))
    assert r.status_code == 200, r.text
    st = finish(client)
    row = st["rows"][0]
    assert st["state"] == "bitti" and row["status"] == "tamam", (st, row["message"])
    assert row["say"]["code"] in ("holds", "rough") and row["say"]["yield"] == 276
    assert st["part"]["name"] == "braket parça.step" and st["part"]["setup"]["fixed"] == body(view)["fixed"]
    scene = client.get("/api/part/scene", params={"run": st["folder"], "v": row["mesh_level"]})
    assert scene.status_code == 200 and scene.json()["shape"] == "solid" and scene.json()["kinds"] == ["vonmises", "deform"]
    assert client.get("/api/part/scene", params={"run": st["folder"], "v": 9}).status_code == 404
    # the specimens' page has not seen it
    assert client.get("/api/run").json()["template"] is None
    runs = client.get("/api/runs").json()
    assert [r["template"] for r in runs] == ["part"] and runs[0]["note"] == "braket parça.step" and runs[0]["summary"].endswith("MPa")
    assert client.post("/api/runs/open", json={"folder": st["folder"]}).status_code == 404
    assert client.get("/api/runs/curves", params={"folder": st["folder"]}).json()["curves"] == []
    again = client.post("/api/part/runs/open", json={"folder": st["folder"]}).json()
    assert again["old"] and again["rows"][0]["say"] == row["say"] and again["part"]["setup"] == st["part"]["setup"]
    seen = client.get(f"/api/part/view/{again['part']['id']}").json()
    assert {k: v for k, v in seen.items() if k != "id"} == {k: v for k, v in view.items() if k != "id"}
    # and it can be solved again from its own folder, unless its file was changed
    r = client.post("/api/part/run", json=body(view, id=again["part"]["id"]))
    assert r.status_code == 200 and finish(client)["state"] == "bitti"
    from pathlib import Path
    (Path(st["folder"]) / part.STEP_NAME).write_text("x")
    assert client.post("/api/part/run", json=body(view, id=again["part"]["id"])).status_code == 409


def test_own_weight_and_report(client, step):
    view = opened(client, step)
    st = client.get("/api/part/run").json()
    assert client.get("/api/part/report", params={"fmt": "docx", "run": "C:/"}).status_code == 404
    light = body(view, loads=[], weight={"dir": "Y", "sign": 1})
    light["material"]["rho"] = None
    r = client.post("/api/part/run", json=light)
    assert r.status_code == 422 and "yoğunluğunu" in r.json()["error"]["message"]
    assert client.post("/api/part/run", json=body(view, loads=[], weight={"dir": "Y", "sign": 1})).status_code == 200
    st = finish(client)
    assert st["state"] == "bitti" and st["rows"][0]["status"] == "tamam" and st["part"]["setup"]["weight"] == {"dir": "Y", "sign": 1}
    again = client.post("/api/part/runs/open", json={"folder": st["folder"]}).json()
    assert again["part"]["setup"]["weight"] == {"dir": "Y", "sign": 1}
    r = client.get("/api/part/report", params={"fmt": "docx", "lang": "en", "run": st["folder"]})
    assert r.status_code == 200 and r.content[:2] == b"PK" and "simlink_report_part_" in r.headers["content-disposition"]


@pytest.mark.parametrize("lang", ["tr", "en"])
def test_what_the_report_says(client, step, lang):
    view = opened(client, step)
    hole = face(view, "hole")
    loads = [{"face": hole, "value": 2, "unit": "MPa", "dir": "n", "sign": 1}, *body(view)["loads"]]
    assert client.post("/api/part/run", json=body(view, loads=loads, weight={"dir": "Z", "sign": -1})).status_code == 200
    st = finish(client)
    rep = report.build(Path(st["folder"]), lang)
    heads = [b.text for b in rep.blocks if isinstance(b, report.Heading)]
    assert len(heads) == 5 and heads[0] == ("1. Sonuç" if lang == "tr" else "1. Result")
    tables = [b.rows for b in rep.blocks if isinstance(b, report.Table)]
    area = next(f["area"] for f in view["faces"] if f["id"] == hole)
    held = tables[2]
    assert len(held) == 4 and held[1][3] == f"{2 * area:.0f} N *" and held[2][2:] == ["500 N", "500 N", "−Z"]
    newton = float(held[3][3].split()[0].replace(",", "."))
    assert newton == pytest.approx(view["volume"] * 2.7e-6 * 9.80665, rel=0.01) and held[3][4] == "−Z"
    assert sum(isinstance(b, report.Image) for b in rep.blocks) >= 3
    text = report.to_html(rep)
    assert ("birbirini" if lang == "tr" else "cancel each other") in text
    if lang == "en":
        assert not set("ığşİĞŞ") & set(text.replace(view["name"], ""))
    else:
        assert "2,7 g/cm³" in text and "276 MPa" in text


def test_the_report_says_what_the_page_says():
    o = {"s_watch": 138.0, "s_edge": 60.0, "u_max": 0.1}
    say = {"code": "holds", "yield": 276.0, "settled": True, "edge_higher": False, "all_near": False, "large": False, "factor": 2.0}
    assert part_report.verdict_lines(say, o, "tr") == ["Dayanıyor: en yüksek gerilme, akmanın %50 kadarı."]
    for code in ("no_yield", "over", "sharp", "rough"):
        assert "Dayanıyor" not in part_report.verdict_lines({**say, "code": code, "factor": None}, o, "tr")[0]
    assert len(part_report.verdict_lines({**say, "edge_higher": True, "large": True, "all_near": True}, o, "tr")) == 4


def test_refused(client, step):
    r = client.post("/api/part/open", files={"file": ("a.step", b"hello")})
    assert r.status_code == 422 and r.json()["error"]["field"] == "part" and "okunamadı" in r.json()["error"]["message"]
    assert not list(client.app.state.parts.root.iterdir())  # nothing of it stays
    view = opened(client, step)
    r = client.post("/api/part/run", json=body(view, fixed=[]))
    assert r.status_code == 422 and "sabitle" in r.json()["error"]["message"]
    assert client.post("/api/part/run", json=body(view, id="x")).status_code == 404
    assert client.post("/api/part/runs/open", json={"folder": "C:/"}).status_code == 404


def test_no_gmsh_says_how_to_get_it(client, step, monkeypatch):
    monkeypatch.setattr(mesher, "available", lambda: False)
    r = client.post("/api/part/open", files={"file": ("a.step", step.read_bytes())})
    assert r.status_code == 422 and "Gmsh" in r.json()["error"]["message"]


def test_one_solve_at_a_time(client, step, monkeypatch):
    view = opened(client, step)
    monkeypatch.setenv("SIMLINK_FAKE_DELAY", "1")
    plate = {"template": "plate", "base": {q["name"]: q["default"] for q in client.get("/api/templates").json()[0]["params"]}}
    assert client.post("/api/run", json=plate).status_code == 200
    assert client.post("/api/part/run", json=body(view)).status_code == 409
    client.app.state.job.wait(30)
    assert client.post("/api/part/run", json=body(view)).status_code == 200
    assert client.post("/api/run", json=plate).status_code == 409
    assert client.post("/api/part/run", json=body(view)).status_code == 409
    assert client.post("/api/part/open", files={"file": ("a.step", b"")}).status_code == 409


def test_stop_while_it_is_at_work(client, step, monkeypatch):
    view = opened(client, step)
    monkeypatch.setenv("SIMLINK_FAKE_DELAY", "0.5")
    client.post("/api/part/run", json=body(view))
    time.sleep(0.3)
    client.post("/api/part/stop")
    t0 = time.time()
    st = finish(client)
    assert st["state"] == "durduruldu" and time.time() - t0 < 5 and st["rows"][0]["status"] == "hata"
    monkeypatch.setenv("SIMLINK_FAKE_DELAY", "0")
    assert client.post("/api/part/run", json=body(view)).status_code == 200  # usable at once
    assert finish(client)["state"] == "bitti"
    assert not [p for p in client.app.state.parts.root.iterdir() if p.name.startswith("work-")]


def test_settings_keep_the_bay(client):
    assert client.get("/api/settings").json()["bay"] == "ready"
    assert client.put("/api/settings", json={"bay": "own"}).json()["bay"] == "own"
    assert client.put("/api/settings", json={"theme": "dark"}).json()["bay"] == "own"


def test_one_more_mesh_is_made_from_the_copy_in_the_run_folder(client, step, monkeypatch):
    view = opened(client, step)
    client.post("/api/part/run", json=body(view))
    st = finish(client)
    job, seen = client.app.state.part_job, []
    monkeypatch.setattr(job, "refine", lambda factory: seen.append(factory))
    for _ in range(part.KEPT):  # the opened file is gone by now
        opened(client, step)
    assert client.get(f"/api/part/view/{view['id']}").status_code == 404
    assert client.post("/api/part/refine").status_code == 200 and len(seen) == 1
    copy = Path(st["folder"]) / part.STEP_NAME
    copy.write_bytes(copy.read_bytes() + b"\n")
    r = client.post("/api/part/refine")
    assert r.status_code == 409 and r.json()["error"]["message"] == part.CHANGED and len(seen) == 1
