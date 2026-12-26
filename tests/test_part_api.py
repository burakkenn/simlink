import base64
import gzip
import json
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd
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
    if not os.environ.get("CI"):  # GitHub's machines have no graphics card to draw them with
        assert sum(isinstance(b, report.Image) for b in rep.blocks) >= 3
    text = report.to_html(rep)
    assert ("birbirini" if lang == "tr" else "cancel each other") in text
    if lang == "en":
        assert not set("ığşİĞŞ") & set(text.replace(view["name"], ""))
    else:
        assert "2,7 g/cm³" in text and "276 MPa" in text


def test_the_report_says_what_the_page_says():
    o = {"s_watch": 138.0, "s_edge": 60.0, "u_max": 0.1}
    say = {"code": "holds", "yield": 276.0, "settled": True, "edge_higher": False, "all_near": False, "large": False, "factor": 2.0,
           "buckle": None, "buckle_ok": True, "by_buckle": False, "corner": None}
    assert part_report.verdict_lines(say, o, "tr") == ["Dayanıyor: en yüksek gerilme, akmanın %50 kadarı."]
    for code in ("no_yield", "over", "sharp", "rough"):
        assert "Dayanıyor" not in part_report.verdict_lines({**say, "code": code, "factor": None}, o, "tr")[0]
    assert len(part_report.verdict_lines({**say, "edge_higher": True, "large": True, "all_near": True}, o, "tr")) == 4
    close = part_report.verdict_lines({**say, "code": "close", "factor": 1.39, "buckle": 1.39, "by_buckle": True}, o, "tr")
    assert close[0] == "Dayanıyor, ama pay az: yük 1,39 katına çıkarsa parça burkulur (yana kaçıp çöker)." and len(close) == 2
    assert part_report.verdict_lines({**say, "code": "bent", "factor": 0.5, "buckle": 0.5}, o, "tr")[0].startswith("Dayanmıyor")
    assert "iç köşe" in part_report.verdict_lines({**say, "corner": "flat"}, o, "tr")[1]
    assert "hesaplanamadı" in part_report.verdict_lines({**say, "buckle_ok": False}, o, "tr")[1]


def test_a_pressed_strip_buckles_before_it_yields(client, tmp_path):
    view = opened(client, make("strip", tmp_path / "strip.step"))
    left, right = (face(view, "plane", center=(0, x)) for x in (0, 200))
    r = client.post("/api/part/run", json={"id": view["id"], "material": {"E": 210000, "nu": 0.3, "sy": 235, "rho": 7.85, "name": "S235"}, "fixed": [left],
                                             "loads": [{"face": right, "value": 1000, "unit": "N", "dir": "X", "sign": -1}], "weight": None})
    assert r.status_code == 200, r.text
    st = finish(client)
    say = st["rows"][0]["say"]
    assert say["code"] == "close" and say["factor"] == say["buckle"] == pytest.approx(1.38, abs=0.02) and say["by_buckle"] and say["buckle_ok"]
    text = report.to_html(part_report.build(Path(st["folder"]), "tr"))
    assert "pay az" in text and "Güvenlik katsayısı, burkulmaya göre" in text and "yorulma, burkulma" not in text


@pytest.mark.parametrize("name, load, times", [("strip", 1, 1380), ("strut2", 100, 108)])
def test_buckling_that_comes_first_is_told_of_under_a_light_load_and_of_an_assembly(client, tmp_path, name, load, times):
    view = opened(client, make(name, tmp_path / f"{name}.step"))
    left, right = (face(view, "plane", center=(0, x)) for x in (0, 200))
    steel = {"E": 210000, "nu": 0.3, "sy": 2000, "rho": 7.85, "name": "S"}
    r = client.post("/api/part/run", json={"id": view["id"], "material": steel, "materials": [steel, steel] if name == "strut2" else [], "fixed": [left],
                                             "loads": [{"face": right, "value": load, "unit": "N", "dir": "X", "sign": -1}], "weight": None})
    assert r.status_code == 200, r.text
    st = finish(client)
    say = st["rows"][0]["say"]
    assert say["code"] == "holds" and say["by_buckle"] and say["factor"] == say["buckle"] == pytest.approx(times, rel=0.02)
    rows = [q for b in part_report.build(Path(st["folder"]), "tr").blocks if isinstance(b, report.Table) for q in b.rows]
    assert [float(q[1].replace(".", "").replace(",", ".")) for q in rows if q[0] == "Güvenlik katsayısı, burkulmaya göre"] == [pytest.approx(times, rel=0.02)]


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


def beyond_yield(client, view, value):
    """Solved with a load above yield, then beyond it."""
    b = body(view)
    b["loads"][0]["value"] = value
    client.post("/api/part/run", json=b)
    st = finish(client)
    r = client.post("/api/part/beyond", json={"folder": st["folder"]})
    assert r.status_code == 200 and r.json()["mode"] == "beyond", r.text
    return st, finish(client)


def yielding(client, view, times):
    """The load at which the made-up stress is `times` the yield."""
    client.post("/api/part/run", json=body(view))
    st = finish(client)
    return 500 * times * 276 / st["rows"][0]["outputs"]["s_watch"]


def test_beyond_yield_and_reopened(client, step, tmp_path):
    view = opened(client, step)
    st = client.post("/api/part/run", json=body(view)) and finish(client)
    r = client.post("/api/part/beyond", json={"folder": st["folder"]})
    assert r.status_code == 422 and "akma aşılmadı" in r.json()["error"]["message"]
    assert client.post("/api/part/beyond", json={"folder": "C:/"}).status_code == 404
    before, after = beyond_yield(client, view, yielding(client, view, 1.3))
    b = after["beyond"]
    assert after["state"] == "bitti" and after["rows"] == before["rows"] and b["code"] == "yields" and b["limit"] > 1 and not b["curve"]
    scene = client.get("/api/part/beyond/scene", params={"run": after["folder"]}).json()
    assert scene["kinds"] == ["vonmises", "plastic", "deform"] and [f["i"] for f in scene["frames"]][-2:] == [100, 200]
    assert client.get("/api/part/beyond/scene", params={"run": "C:/"}).status_code == 404
    client.post("/api/part/run", json=body(view))
    assert not finish(client).get("beyond")
    assert client.post("/api/part/runs/open", json={"folder": after["folder"]}).json()["beyond"] == b


def test_beyond_what_it_carries(client, step):
    view = opened(client, step)
    _, st = beyond_yield(client, view, yielding(client, view, 4))
    b = st["beyond"]
    assert b["code"] == "breaks" and b["limit"] < 1 and b["u_left"] is None and b["top"] == round(100 * b["limit"])


def test_beyond_uses_the_curve_of_the_run(client, step):
    from types import SimpleNamespace as N

    import pandas as pd
    client.app.state.material = N(E=68900.0, nu=0.33, table=pd.DataFrame({"e": [0, 0.1], "s": [276.0, 330.0]}))
    view = opened(client, step)
    load = yielding(client, view, 1.3)
    b = body(view)
    b["loads"][0]["value"] = load
    client.post("/api/part/run", json=b)
    st = finish(client)
    client.app.state.material = None  # another test since: the run keeps its own
    client.post("/api/part/beyond", json={"folder": st["folder"]})
    assert finish(client)["beyond"]["curve"] is True


def test_beyond_can_be_stopped_and_fails_with_words(client, step, monkeypatch):
    from simlink.templates.base import CaseError
    from webapi import fake
    view = opened(client, step)
    load = yielding(client, view, 1.3)
    monkeypatch.setattr(fake.FakePart, "plastic", lambda *a: (_ for _ in ()).throw(CaseError("olmadı")))
    _, st = beyond_yield(client, view, load)
    assert st["state"] == "hata" and st["error"] == "olmadı" and st["rows"][0]["status"] == "tamam" and not st.get("beyond")
    monkeypatch.undo()
    monkeypatch.setenv("SIMLINK_FAKE_MAPDL", "1")
    monkeypatch.setenv("SIMLINK_FAKE_DELAY", "1")
    client.post("/api/part/beyond", json={"folder": st["folder"]})
    client.post("/api/part/stop")
    st = finish(client)
    assert st["state"] == "durduruldu" and not st.get("beyond") and not (Path(st["folder"]) / "akma_sonrasi.json").exists()


def test_the_report_beyond_yield(client, step):
    view = opened(client, step)
    _, st = beyond_yield(client, view, yielding(client, view, 1.3))
    rep = report.build(Path(st["folder"]), "tr")
    text = report.to_html(rep)
    assert "Akmadan sonrası" in text and "Taşıma payı" in text and "Hesap akmaya kadar geçerlidir" not in text


def test_the_report_without_pictures(client, step, monkeypatch):
    monkeypatch.setattr(part_report.subprocess, "run", lambda *a, **k: None)  # as where nothing can be drawn
    client.post("/api/part/run", json=body(opened(client, step)))
    rep = report.build(Path(finish(client)["folder"]), "tr")
    assert not any(isinstance(b, report.Image) and b.caption == "Yer değiştirme" for b in rep.blocks)


@pytest.fixture(scope="module")
def joint(tmp_path_factory):
    return make("joint", tmp_path_factory.mktemp("step") / "montaj.step")


def joined(view, **change):
    alu = {"E": 68900, "nu": 0.33, "sy": 276, "rho": 2.7, "name": "Al 6061-T6"}
    steel = {"E": 210000, "nu": 0.3, "sy": 235, "rho": 7.85, "name": "S235 çeliği"}
    ends = [f["id"] for f in view["faces"] if f["body"] == 1 and f["normal"] and abs(f["normal"][0]) > 0.9]
    hole = next(f["id"] for f in view["faces"] if f["body"] == 2 and f["kind"] == "hole" and abs(f["dims"][0] - 12) < 0.01)
    return {"id": view["id"], "material": alu, "materials": [alu, *[steel] * 5], "fixed": ends, "loose": [[1, 2]],
            "loads": [{"face": hole, "value": 2000, "unit": "N", "dir": "X", "sign": -1}], **change}


def test_an_assembly_solved_reopened_and_reported(client, joint):
    view = opened(client, joint, "montaj.step")
    assert [b["name"] for b in view["bodies"]][:3] == ["Taban", "Braket", "Cıvata 1"] and len(view["pairs"]) == 7
    r = client.post("/api/part/run", json=joined(view, loose=[[1, 2], [2, 3], [2, 5]]))
    assert r.status_code == 422 and r.json()["error"]["message"].startswith("Braket hiçbir sabit yüzeye bağlı değil")
    r = client.post("/api/part/run", json=joined(view, materials=[]))
    assert r.status_code == 422 and "uyuşmuyor" in r.json()["error"]["message"]
    r = client.post("/api/part/run", json=joined(view))
    assert r.status_code == 200, r.text
    st = finish(client)
    row = st["rows"][0]
    assert st["state"] == "bitti" and row["status"] == "tamam", row["message"]
    say = row["say"]
    assert len(say["bodies"]) == 6 and 1 <= say["body"] <= 6
    assert row["outputs"]["s_watch"] in [b["s"] for b in say["bodies"]]
    again = client.post("/api/part/runs/open", json={"folder": st["folder"]}).json()
    assert again["rows"][0]["say"] == say and again["part"]["setup"]["loose"] == [[1, 2]] and len(again["part"]["setup"]["materials"]) == 6
    shown = client.get(f"/api/part/view/{again['part']['id']}").json()
    assert shown["bodies"] == view["bodies"] and shown["pairs"] == view["pairs"]
    scene = client.get("/api/part/scene", params={"run": st["folder"], "v": row["mesh_level"]}).json()
    assert set(np.frombuffer(base64.b64decode(scene["group"]), "<u4")) == {1, 2, 3, 4, 5, 6}
    for lang in ("tr", "en"):
        rep = report.build(Path(st["folder"]), lang)
        tables = [b.rows for b in rep.blocks if isinstance(b, report.Table)]
        text = report.to_html(rep)
        assert any(len(t) == 6 and t[2][0].startswith("Cıvata 1") for t in tables), tables
        assert not any(r[0] == "E" for t in tables for r in t), "one material for all parts"
        assert any(["Taban – Braket", "Ayrılabilir" if lang == "tr" else "Separable"] == t[0] for t in tables)
        assert ("sıkılması" if lang == "tr" else "tightening") in text
        if lang == "en":
            assert not set("ığşİĞŞ") & set(text.replace("Cıvata", "").replace(view["name"], ""))
    (Path(st["folder"]) / "parcalar.json").unlink()  # without it nothing is said, rather than something with one material
    assert "say" not in client.get("/api/part/run").json()["rows"][0]
    assert client.get("/api/part/report", params={"fmt": "docx", "run": st["folder"]}).status_code == 409
    assert client.post("/api/part/runs/open", json={"folder": st["folder"]}).status_code >= 400


# ---------------------------------------------------------------- other sizes
def test_sizes(client, step):
    v = opened(client, step)
    hole, end = f"f{face(v, 'hole', dims=(0, 12.0))}", f"f{face(v, 'plane', normal=(0, 1), center=(0, 70))}"
    new = client.post("/api/part/sizes", json={"id": v["id"], "sizes": {hole: 16, end: 10}}).json()
    assert new["id"] == v["id"] and new["size"][0] == pytest.approx(80) and new["edges"]
    assert next(f for f in new["faces"] if f"f{f['id']}" == hole)["dims"] == [16]
    assert client.get(f"/api/part/view/{v['id']}").json()["volume"] == v["volume"]  # the opened one stays
    r = client.post("/api/part/sizes", json={"id": v["id"], "sizes": {hole: 60}})
    assert r.status_code == 422 and r.json()["error"] == {"message": "Bu ölçü parçaya sığmıyor.", "field": "sizes"}
    r = client.post("/api/part/reach", json={"id": v["id"], "sizes": {hole: 16}, "keys": [hole]}).json()
    assert r["low"] < 16 < r["high"]
    assert client.post("/api/part/reach", json={"id": v["id"]}).status_code == 422
    kept = client.post("/api/part/step", json={"id": v["id"], "sizes": {hole: 16}})
    assert kept.content.startswith(b"ISO-10303-21") and "braket-yeni.step" in kept.headers["content-disposition"]


def test_sizes_need_a_single_part(client, tmp_path):
    v = opened(client, make("stack", tmp_path / "s.step"))
    r = client.post("/api/part/sizes", json={"id": v["id"]})
    assert r.status_code == 422 and r.json()["error"]["message"] == part.ONE_ONLY


def test_run_with_sizes_and_open_it_again(client, step, tmp_path):
    v = opened(client, step)
    hole = f"f{face(v, 'hole', dims=(0, 12.0))}"
    assert client.post("/api/part/run", json=body(v, sizes={hole: 90})).status_code == 422
    r = client.post("/api/part/run", json=body(v, sizes={hole: 20}))
    assert r.status_code == 200, r.text
    st = finish(client)
    assert st["rows"][0]["status"] == "tamam" and st["part"]["setup"]["sizes"] == {hole: 20}
    folder = Path(st["folder"])
    solved = json.loads((folder / part.VIEW_NAME).read_text(encoding="utf-8"))
    assert solved["volume"] < v["volume"] - 1500 and solved["put"]
    assert (folder / part.FILE_STEP).read_bytes() == step.read_bytes()
    st = client.post("/api/part/runs/open", json={"folder": str(folder)}).json()
    key = st["part"]["id"]
    assert client.get(f"/api/part/view/{key}").json()["volume"] == pytest.approx(v["volume"])
    again = client.post("/api/part/sizes", json={"id": key, "sizes": st["part"]["setup"]["sizes"]}).json()
    assert again["volume"] == pytest.approx(solved["volume"])
    doc = part_report.build(folder, "tr")
    assert any(getattr(b, "rows", None) == [["Delik Ø12 mm", "Ø12", "Ø20"]] for b in doc.blocks)
    (folder / part.FILE_VIEW).unlink()
    assert client.post("/api/part/runs/open", json={"folder": str(folder)}).status_code == 422


def test_a_face_that_is_gone_cannot_be_held(client, step):
    v = opened(client, step)
    blend = face(v, "inner")
    r = client.post("/api/part/run", json=body(v, fixed=[blend], sizes={f"f{blend}": 0}))
    assert r.status_code == 422 and "bu parçada yok" in r.json()["error"]["message"]


def test_a_range_of_sizes(client, step):
    v = opened(client, step)
    hole = f"f{face(v, 'hole', dims=(0, 12.0))}"
    blend = face(v, "inner")
    ask = {"id": v["id"], "keys": [hole], "values": [5, 10, 15, 60]}
    assert client.post("/api/part/fits", json=ask).json() == {"fits": [True, True, True, False]}
    assert client.post("/api/part/fits", json={**ask, "values": [5, 5]}).status_code == 422

    def run(**sweep):
        return client.post("/api/part/run", json=body(v, sweep={"keys": [hole], "values": [5, 10, 15], **sweep}))
    for bad, said in (({"values": [5]}, "2 ile 20"), ({"values": [5, 60]}, "sığmıyor"), ({"keys": []}, "Bitiş")):
        r = run(**bad)
        assert r.status_code == 422 and said in r.json()["error"]["message"], bad
    r = client.post("/api/part/run", json=body(v, fixed=[blend], sweep={"keys": [f"f{blend}"], "values": [0, 2]}))
    assert r.status_code == 422 and r.json()["error"]["message"] == part.NO_FACE
    r = run()
    assert r.status_code == 200 and r.json()["n"] == 3, r.text
    st = finish(client)
    assert [q["status"] for q in st["rows"]] == ["tamam"] * 3 and [q["params"]["size"] for q in st["rows"]] == [5, 10, 15]
    assert all(q["say"]["factor"] for q in st["rows"])
    volumes = [q["volume"] for q in st["part"]["cases"]]
    assert volumes[0] - volumes[2] == pytest.approx(np.pi / 4 * (15**2 - 5**2) * 8, rel=1e-3)
    folder = Path(st["folder"])
    scenes = [client.get("/api/part/scene", params={"run": str(folder), "v": q["mesh_level"], "i": i}) for i, q in enumerate(st["rows"])]
    assert all(s.status_code == 200 for s in scenes) and len({s.content for s in scenes}) == 3
    assert client.get("/api/part/scene", params={"run": str(folder), "v": 1, "i": 3}).status_code == 404
    # the middle one is what it is when solved alone
    client.post("/api/part/run", json=body(v, sizes={hole: 10}))
    alone = finish(client)["rows"][0]["outputs"]
    assert alone["s_watch"] == pytest.approx(st["rows"][1]["outputs"]["s_watch"], rel=1e-6)
    for lang in ("tr", "en"):
        doc = part_report.build(folder, lang)
        rows = next(b.rows for b in doc.blocks if len(getattr(b, "rows", [])) == 3 and len(b.rows[0]) == 5 and "Ø5" in b.rows[0][0])
        assert [q[0] for q in rows] == ["Ø5", "Ø10", "Ø15"]
    old = client.post("/api/part/runs/open", json={"folder": str(folder)}).json()
    assert old["part"]["setup"]["sweep"] == {"keys": [hole], "values": [5, 10, 15]} and old["part"]["cases"] == st["part"]["cases"]
    assert [q["say"] for q in old["rows"]] == [q["say"] for q in st["rows"]]
    note = next(q for q in client.get("/api/runs").json() if q["folder"] == str(folder))
    assert note["n"] == 3 and note["note"] == "braket.step"
    # a size that failed: neither the report nor the page says "every size"
    rows = pd.read_csv(folder / "results.csv", encoding="utf-8-sig")
    whole = rows.copy()
    rows.loc[2, "durum"] = "hata"
    rows.to_csv(folder / "results.csv", index=False, encoding="utf-8-sig")
    said = " ".join(b.text for b in part_report.build(folder, "tr").blocks if hasattr(b, "text"))
    assert "Bütün ölçülerde" not in said and "3 ölçünün" in said and "1 ölçü çözülemedi." in said
    # rows in another order belong to other sizes
    whole.iloc[[1, 0, 2]].to_csv(folder / "results.csv", index=False, encoding="utf-8-sig")
    assert client.post("/api/part/runs/open", json={"folder": str(folder)}).status_code == 422
    whole.to_csv(folder / "results.csv", index=False, encoding="utf-8-sig")
    assert client.post("/api/part/runs/open", json={"folder": str(folder)}).status_code == 200
    (folder / part.size_name(2, "json")).unlink()
    assert client.post("/api/part/runs/open", json={"folder": str(folder)}).status_code == 422


def test_one_more_mesh_for_every_size(client, step):
    """Refining a range works from the copies in the run folder: the work folder is gone by then."""
    v = opened(client, step)
    hole = f"f{face(v, 'hole', dims=(0, 12.0))}"
    client.post("/api/part/run", json=body(v, sweep={"keys": [hole], "values": [10, 12]}))
    st = finish(client)
    job = client.app.state.part_job
    for r in job._last["results"]:
        r.can_refine = True
    levels = [q["mesh_level"] for q in st["rows"]]
    assert client.post("/api/part/refine").status_code == 200
    st = finish(client)
    assert st["state"] == "bitti" and [q["mesh_level"] for q in st["rows"]] == [n + 1 for n in levels], st["rows"][0]["message"]
