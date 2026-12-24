import base64
import json
from pathlib import Path

import numpy as np
import pytest
from test_part_api import body, client, face, finish, opened, step  # noqa: F401

from simlink.part import live
from simlink.part.loads import Load, nodal_forces
from simlink.part.template import balls_name


def vm(s):
    x, y, z, xy, yz, xz = np.moveaxis(s, -1, 0)
    return np.sqrt(0.5 * ((x - y) ** 2 + (y - z) ** 2 + (z - x) ** 2) + 3 * (xy ** 2 + yz ** 2 + xz ** 2))


def at(six, d):
    x, y, z = d
    return np.sqrt(six @ [x * x, y * y, z * z, 2 * x * y, 2 * y * z, 2 * x * z])


def test_no_direction_is_further_away_than_the_gap():
    some = np.random.default_rng(3).normal(size=(20000, 3))
    some /= np.linalg.norm(some, axis=1)[:, None]
    some[some[:, 2] < 0] *= -1
    looked = live.ball(live.WAYS)
    looked = np.vstack([looked, -looked])
    assert max(np.linalg.norm(looked - d, axis=1).min() for d in some) < live.GAP


def test_the_highest_point_of_every_direction_is_kept():
    rng = np.random.default_rng(1)
    s = rng.normal(size=(3, 4000, 6)) * rng.lognormal(size=(1, 4000, 1))
    ids, six = live.highest(live.mises_rows(s))
    assert 3 < len(ids) < 400
    for d in rng.normal(size=(300, 3)):
        d /= np.linalg.norm(d)
        whole = vm(np.tensordot(d, s, 1))
        assert at(six, d).max() == pytest.approx(whole.max(), rel=1e-9) and whole.argmax() in ids


def test_a_free_direction():
    xyz, tri = np.array([[0, 0, 0], [2, 0, 0], [0, 2, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], float), {1: np.arange(6)[None]}
    f, size = nodal_forces(xyz, tri, [Load(1, 100, "N", "v", 1, [3, 0, -4])], {1: [0, 0, 1]})
    assert f.sum(axis=0) == pytest.approx([60, 0, -80]) and size == 100


def floats(text, kind="<f4"):
    return np.frombuffer(base64.b64decode(text), kind).astype(float)


def solved(client, step, **change):
    view = opened(client, step)
    client.post("/api/part/run", json=body(view, **change))
    return view, finish(client)


def test_live_against_the_solve_kept_and_reopened(client, step):
    view, st = solved(client, step)
    row, folder = st["rows"][0], st["folder"]
    level = row["mesh_level"]
    assert client.get("/api/part/live/data", params={"run": folder, "v": level}).status_code == 404
    r = client.post("/api/part/live", json={"folder": folder})
    assert r.status_code == 200 and r.json()["mode"] == "live", r.text
    st = finish(client)
    assert st["state"] == "bitti" and st["live"] == {"level": level} and st["rows"][0]["outputs"] == row["outputs"], st["error"]
    d = client.get("/api/part/live/data", params={"run": folder, "v": level}).json()
    way = [0, 0, -1]  # 500 N as it was solved
    top = {k: at(floats(d[k]["m"]).reshape(-1, 6), way).max() * 500 / d["N"] for k in ("watch", "edge", "move")}
    assert top["watch"] == pytest.approx(row["outputs"]["s_watch"], rel=1e-5) and top["move"] == pytest.approx(row["outputs"]["u_max"], rel=1e-5)
    assert top["edge"] == pytest.approx(row["outputs"]["s_edge"], rel=1e-5)
    s = floats(d["s"], "<i2").reshape(3, 6, d["n"]) * d["s_step"]
    scene = client.get("/api/part/scene", params={"run": folder, "v": level}).json()
    seen = floats(scene["frames"][0]["vonmises"])
    assert d["n"] == scene["n_points"] and np.abs(vm(np.tensordot(way, s, 1).T) / 2 - seen).max() < 1e-3 * seen.max()
    assert all(floats(d[k]["at"], "<u4").max() < d["n"] for k in ("watch", "edge", "move"))
    assert client.get("/api/part/live/data", params={"run": folder, "v": level + 1}).status_code == 404
    again = client.post("/api/part/runs/open", json={"folder": folder}).json()
    assert again["live"] == {"level": level} and client.get("/api/part/live/data", params={"run": folder, "v": level}).status_code == 200


def test_an_older_run_finds_its_mesh_again(client, step):
    _, st = solved(client, step)
    folder = Path(st["folder"])
    client.post("/api/part/live", json={"folder": st["folder"]})
    finish(client)
    first = json.loads((folder / live.NAME).read_text())
    (folder / balls_name(1)).unlink()
    (folder / live.NAME).unlink()
    assert client.post("/api/part/runs/open", json={"folder": st["folder"]}).json()["live"] is None
    client.post("/api/part/live", json={"folder": st["folder"]})
    assert finish(client)["state"] == "bitti" and json.loads((folder / live.NAME).read_text()) == first


def test_live_only_where_it_is_right(client, step):
    view = opened(client, step)
    heavy = body(view, weight={"dir": "Z", "sign": -1})
    press = body(view)
    press["loads"][0].update(unit="MPa", dir="n", value=1)
    two = body(view)
    two["loads"].append({"face": face(view, "hole", dims=(0, 12)), "value": 5, "unit": "N", "dir": "Z", "sign": -1})
    for b in (heavy, press, two):
        client.post("/api/part/run", json=b)
        r = client.post("/api/part/live", json={"folder": finish(client)["folder"]})
        assert r.status_code == 422 and "tek kuvvetle" in r.json()["error"]["message"]
    assert client.post("/api/part/live", json={"folder": "C:/"}).status_code == 404


def test_solved_the_free_way(client, step):
    b = body(opened(client, step))
    b["loads"][0].update(dir="v", sign=1, way=None)
    assert client.post("/api/part/run", json=b).status_code == 422
    b["loads"][0]["way"] = [0.6, 0, -0.8]
    client.post("/api/part/run", json=b)
    st = finish(client)
    assert st["state"] == "bitti" and st["part"]["setup"]["loads"][0]["way"] == [0.6, 0, -0.8]
    from simlink import report
    text = report.to_html(report.build(Path(st["folder"]), "tr"))
    assert "(0,60; 0,00; -0,80)" in text or "(0,60; 0,00; −0,80)" in text
