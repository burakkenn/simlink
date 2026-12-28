import base64
import json
from pathlib import Path

import numpy as np
import pytest
from test_part_api import body, client, face, finish, opened, step  # noqa: F401

from simlink.part import live
from simlink.part.loads import Lean, Load, Pin, nodal_forces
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


def tube(n=48, r=5.0, long=8.0):
    """The wall of a hole along Z in curved 6-node triangles, facing into the hole."""
    def p(a, z):
        a = 2 * np.pi * a / n
        return [r * np.cos(a), r * np.sin(a), z]
    out = []
    for i in range(n):
        a, b, c, d = (i, 0), (i + 1, 0), (i + 1, long), (i, long)
        for q in ((a, c, b), (a, d, c)):
            mid = [((q[k][0] + q[(k + 1) % 3][0]) / 2, (q[k][1] + q[(k + 1) % 3][1]) / 2) for k in range(3)]
            out.append([p(*v) for v in (*q, *mid)])
    return np.array(out)


def test_a_pin_presses_on_the_half_it_leans_on():
    p = tube()
    pin = Pin.of(p)
    assert np.abs(pin.axis) == pytest.approx([0, 0, 1], abs=1e-9)
    each = pin.forces(p, np.array([1000.0, 0, 0]))
    at, f = p.reshape(-1, 3), each.reshape(-1, 3)
    assert f.sum(axis=0) == pytest.approx([1000, 0, 0], abs=1e-6)
    assert np.linalg.norm(f[at[:, 0] < -0.5], axis=1).max() < 1e-3 * np.linalg.norm(f, axis=1).max()
    assert np.abs(f[:, 1]).sum() == pytest.approx(1000 * 2 / np.pi, rel=0.03)  # it also presses the hole apart
    along = pin.forces(p, np.array([0, 0, 500.0])).reshape(-1, 3)
    assert along.sum(axis=0) == pytest.approx([0, 0, 500]) and np.abs(along[:, :2]).max() < 1e-9


def test_a_pin_with_play_leans_on_less_of_the_hole():
    assert Lean(1e-9, 5, 100, 70000).half == pytest.approx(np.radians(84.8), abs=0.02)  # no play at all
    halves = [Lean(play, 5, f, 70000).half for play, f in ((0.02, 100), (0.2, 100), (0.2, 10))]
    assert halves == sorted(halves, reverse=True) and halves[-1] > 0  # less with more play, and with less force
    for play, f in ((3, 200), (1, 1)):  # a narrow contact is that of Hertz
        r, e = 10 - play / 2, 2 / 210000
        assert Lean(play, 10, f, 210000).half == pytest.approx((4 * f / np.pi * 10 * r / (10 - r) * e) ** 0.5 / 10, rel=0.003)
    for half in (0.1, 0.6, 1.4):  # what it presses with adds up to the force
        lean = object.__new__(Lean)
        lean.half, lean._b = half, np.tan(half / 2)
        a = np.linspace(-half, half, 20001)
        assert np.trapezoid(lean(a) * np.cos(a), a) == pytest.approx(1, abs=1e-3)
        assert not lean(np.array([half + 0.01, np.pi, -3.0])).any()
    p, force = tube(), np.array([800.0, 0, 300.0])
    pin, at = Pin.of(p), p.reshape(-1, 3)
    each = pin.loose(p, force, 0.05, 70000).reshape(-1, 3)
    half = pin.lean(p, force, 0.05, 70000)
    assert half[1] == pytest.approx(5) and half[0].half == pytest.approx(Lean(0.05, 5, 100, 70000).half, rel=0.01)
    assert each.sum(axis=0) == pytest.approx(force, abs=1e-6)
    pushed = each[:, 0] > 1e-2 * each[:, 0].max()
    assert np.abs(np.arctan2(at[pushed, 1], at[pushed, 0])).max() < half[0].half + 2 * np.pi / 48
    along = np.array([0, 0, 500.0])  # the play does not matter then
    assert np.allclose(pin.loose(p, along, 0.05, 70000), pin.forces(p, along))


def test_a_pin_in_any_direction_is_the_sum_of_its_eight_loads():
    p, rng = tube(), np.random.default_rng(4)
    pin = Pin.of(p)
    parts = np.array(pin.parts(p, 1000.0))
    assert parts.sum(axis=(1, 2)) == pytest.approx(1000 * np.array([pin.e1, pin.e2, pin.axis, *np.zeros((5, 3))]), abs=1e-6)
    ways = rng.normal(size=(20, 3))
    ways /= np.linalg.norm(ways, axis=1)[:, None]
    for d, c in zip(ways, pin.shares(ways)):
        whole = pin.forces(p, 1000 * d)
        assert np.abs(np.tensordot(c, parts, 1) - whole).max() < 0.065 * np.abs(whole).max()  # 1/π − 2/π (1/3 + 1/15): where the pin leaves the wall


def test_only_a_force_on_a_hole_is_a_pin():
    p = tube()
    xyz, tri = p.reshape(-1, 3), {1: np.arange(6 * len(p)).reshape(-1, 6)}
    force = lambda holes, **k: nodal_forces(xyz, tri, [Load(1, 100, "N", "X", **k)], {1: None}, holes)[0]  # noqa: E731
    even = force({})
    assert np.abs(even[:, 1]).max() < 1e-9 and np.array_equal(force({1: 7e4}, pin=False), even)
    assert np.abs(force({1: 7e4})[:, 1]).max() > 0.01


def test_the_highest_point_of_every_direction_is_kept_with_a_pin():
    rng, pin = np.random.default_rng(2), Pin(*np.eye(3))
    s = rng.normal(size=(8, 3000, 6)) * rng.lognormal(size=(1, 3000, 1))
    ids, six = live.highest(live.mises_rows(s), pin)
    i, j = live.pairs(8)
    assert 3 < len(ids) < 1500
    d = rng.normal(size=(300, 3))
    for c in pin.shares(d / np.linalg.norm(d, axis=1)[:, None]):
        whole = vm(np.tensordot(c, s, 1))
        assert np.sqrt((six @ (np.where(i == j, 1, 2) * c[i] * c[j])).max()) == pytest.approx(whole.max(), rel=1e-9) and whole.argmax() in ids


def test_only_a_fixed_point_is_stored_as_not_moving():
    xyz, tets = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1.0]]), np.array([[0, 1, 2, 3]])
    u = np.zeros((3, 4, 3))
    u[0, 1], u[1, 2], u[2, 3] = (1e-6, 0, -1e-7), (0, 1e-6, 0), (0, 0, 10)
    d = live.pack(xyz, tets, np.array([0]), np.ones((3, 4, 6)), u, 1.7)
    kept = np.frombuffer(base64.b64decode(d["u"]), "<i2").reshape(3, 4, 3)
    assert (kept != 0).any(axis=(0, 2)).tolist() == [False, True, True, True]
    assert np.abs(kept * d["u_step"] - u).max() <= d["u_step"]


def test_a_run_from_before_the_pin_keeps_its_even_load():
    from simlink.part.template import PartMaterial, Setup
    kept = Setup(PartMaterial(1e5, 0.3), [1], [Load(2, 5, "N", "X")]).to_json()
    assert Setup.from_json(kept).loads[0].pin
    assert Setup.from_json(kept).loads[0].play is None
    del kept["loads"][0]["pin"]
    assert not Setup.from_json(kept).loads[0].pin


def test_live_with_a_pin(client, step):
    view = opened(client, step)
    b = body(view)
    b["loads"] = [{"face": face(view, "hole", dims=(0, 12)), "value": 500, "unit": "N", "dir": "X", "sign": 1}]
    client.post("/api/part/run", json=b)
    folder = finish(client)["folder"]
    client.post("/api/part/live", json={"folder": folder})
    st = finish(client)
    assert st["state"] == "bitti", st["error"]
    d = client.get("/api/part/live/data", params={"run": folder, "v": st["live"]["level"]}).json()
    assert d["v"] == 2 and np.array(d["pin"]).shape == (3, 3) and len(floats(d["s"], "<i2")) == 8 * 6 * d["n"]
    assert len(floats(d["watch"]["m"])) == 36 * len(floats(d["watch"]["at"], "<u4"))


def test_a_pin_with_play_is_solved_but_not_tried_live(client, step):
    view = opened(client, step)
    b = body(view)
    b["loads"] = [{"face": face(view, "hole", dims=(0, 12)), "value": 500, "unit": "N", "dir": "X", "sign": 1, "play": 0.1}]
    client.post("/api/part/run", json=b)
    st = finish(client)
    assert st["state"] == "bitti", st["error"]
    assert st["part"]["setup"]["loads"][0]["play"] == 0.1
    assert "Pim boşluğu" in client.post("/api/part/live", json={"folder": st["folder"]}).json()["error"]["message"]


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


def test_a_loose_pin_never_pulls_at_the_far_side():
    """Pushed at the opening of a slotted hole it leans on both of its lips; so light that it leans on a line, on that line."""
    def ring(start, stop, n=24, r=10.0):
        a = np.linspace(start, stop, n + 1)
        at = lambda w, z: np.stack([r * np.cos(w), r * np.sin(w), np.full_like(w, z)], -1)  # noqa: E731
        p, q = a[:-1], a[1:]
        c = np.concatenate([np.stack([at(p, 0), at(p, 8), at(q, 0)], 1), np.stack([at(q, 0), at(p, 8), at(q, 8)], 1)])  # facing the axis
        t = np.concatenate([c, (c + c[:, [1, 2, 0]]) / 2], 1)
        t[..., :2] *= (r / np.linalg.norm(t[..., :2], axis=2))[..., None]
        return t
    push = np.array([1000.0, 0, 0])
    for p in (ring(np.pi / 6, 11 * np.pi / 6), ring(0.05, 0.05 + 2 * np.pi)):
        for force in (push, push / 1e5):
            each = Pin(*np.eye(3)).loose(p, force, 1.0, 210_000)
            size = np.linalg.norm(force)
            assert each.sum(axis=(0, 1)) == pytest.approx(force, abs=1e-9 * size)
            behind = p.mean(axis=1)[:, 0] < 0
            assert np.abs(each[behind]).sum() < 1e-3 * size and each[~behind].sum(axis=(0, 1))[0] == pytest.approx(size, rel=1e-3)
