import base64
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest
from parts import make
from test_part_api import body, client, face, finish, opened, step  # noqa: F401

from simlink.part import doctor, mesher
from simlink.part.doctor import Change, Try, ideas, nice, together
from simlink.part.loads import Load
from simlink.part.sketch import sketch, view_of
from simlink.part.template import PartMaterial, Setup

AL = PartMaterial(68900, 0.33, 276, 2.7)


@pytest.fixture(scope="module")
def shaped(tmp_path_factory):
    """name -> (its bench, the part, its edges, the folder)"""
    open_ones = {}

    def get(name):
        if name not in open_ones:
            work = tmp_path_factory.mktemp(name)
            path = make(name, work / "a.step")
            bench = mesher.Bench(path, mesher.read_part(path, work), work)
            part, more = bench.put({}, work / "once.step")
            open_ones[name] = bench, part, more["edges"], work
        return open_ones[name]

    yield get
    for bench, *_ in open_ones.values():
        bench.close()


def of(part, kind, normal=None, **near):
    return next(f.id for f in part.faces if f.kind == kind and (normal is None or np.allclose(f.normal, normal)) and all(abs(f.center["xyz".index(k)] - v) < 1 for k, v in near.items()))


def test_numbers_someone_would_write():
    assert [nice(v) for v in (9.6, 6.75, 2.3, 0.33, 41.0, 137.0, 0.0)] == [10, 7, 2.5, 0.35, 40, 150, 0]


def test_ideas_for_a_bracket(shaped):
    _, part, edges, _ = shaped("bracket")
    hole = of(part, "hole", x=48)
    fixed = of(part, "plane", (-1, 0, 0))
    got = ideas(part, Setup(AL, [fixed], [Load(hole, 2000, "N", "Z", -1)]), edges, np.array([9, 25, 9]))
    said = [(c.what, len(c.keys), c.old, c.new) for c in got]
    assert said[0] == ("round", 1, 6.0, 10.0)  # beside the highest stress
    assert ("wall", 1, 8.0, 10.0) in said and ("wall", 1, 8.0, 6.0) in said and ("hole", 2, 9.0, 7.0) in said and ("extent", 2, 50.0, 44.0) in said
    used = {k for c in got for k in c.keys}
    assert f"f{hole}" not in used and f"f{fixed}" not in used and not any(k.startswith("e") for k in used)  # its sharp edges all point outward
    # what must stay is left out, and leaves its place to others
    kept = [c.what for c in ideas(part, Setup(AL, [fixed], [Load(hole, 2000, "N", "Z", -1)]), edges, np.array([9, 25, 9]), keep=("hole", "round"))]
    assert kept and not {"hole", "round"} & set(kept) and set(kept) == {c.what for c in got} - {"hole", "round"}
    # with other sizes on it, from there on
    wall = of(part, "plane", (0, 0, 1), z=8)
    again = ideas(part, Setup(AL, [fixed], [Load(hole, 2000, "N", "Z", -1)], sizes={f"f{wall}": 1.0}), edges, np.array([9, 25, 9]))
    assert next(c.put for c in again if c.keys == [f"f{wall}"] and c.new > c.old) == 3.0


def test_a_sharp_inner_corner_gets_a_rounding(shaped):
    _, part, edges, _ = shaped("sharp")
    got = ideas(part, Setup(AL, [of(part, "plane", (0, 0, 1), z=60)], [Load(of(part, "plane", (1, 0, 0), x=60), 100, "N", "Z", -1)]), edges, np.array([10, 10, 10]))
    new = [c for c in got if c.what == "edge"]
    assert len(new) == 1 and got[0] is new[0] and (new[0].old, new[0].new) == (0.0, 4.5)
    assert abs(new[0].axis[1]) == pytest.approx(1)


def test_what_was_added_and_taken(shaped):
    bench, part, edges, work = shaped("bracket")
    round_one, shelf = f"f{of(part, 'inner')}", f"f{of(part, 'plane', (0, 0, 1), z=8)}"
    for sizes, name in (({round_one: 10.0}, "add"), ({shelf: -2.0}, "gone")):
        new, _ = bench.put(sizes, work / "new.step")
        seen = bench.compare(work / "once.step", work / "new.step", *view_of([Change("round", [round_one], int(round_one[1:]), 6, 10, 10, [0, 1, 0])], part))
        p = seen[name].astype(float)
        volume = abs(np.einsum("ij,ij->i", p[:, 0], np.cross(p[:, 1], p[:, 2])).sum()) / 6
        assert volume == pytest.approx(abs(new.volume - part.volume), rel=0.04) and ("gone" if name == "add" else "add") not in seen
        assert len(seen["old"]) == len(seen["new"]) == 1 and len(seen["plus" if name == "add" else "minus"]) == 1


def test_the_drawing_has_both_sizes(shaped):
    bench, part, edges, work = shaped("bracket")
    wall = of(part, "plane", (1, 0, 0), x=8)
    back = of(part, "plane", (-1, 0, 0))
    changes = [Change("wall", [f"f{wall}"], wall, 8, 10, 2, [1, 0, 0], back)]
    new, more = bench.put({f"f{wall}": 2.0}, work / "new.step")
    look, u, v = view_of(changes, part)
    d = sketch(changes, part, new, more["made"], np.array([9, 25, 9]), bench.compare(work / "once.step", work / "new.step", look, u, v), look, u, v)
    (a,), (b,) = d["dims"]
    assert (a["kind"], a["size"], b["size"]) == ("h", 8, 10) and abs(a["b"] - a["a"]) == pytest.approx(8) and abs(b["b"] - b["a"]) == pytest.approx(10)
    x, y, w, h = d["box"]
    assert x < a["a"] and x + w > b["b"] and y < a["at"] < y + h


def test_the_best_ones_together():
    c = lambda k, v=1.0: Change("wall", [k], 1, 5, 5 + v, v)  # noqa: E731
    one = lambda k, s, volume: Try([c(k)], {}, volume, s)  # noqa: E731
    before = Try([], {}, 100, 100)
    strong, cheap, light, lighter, no = one("f1", 60, 120), one("f2", 80, 101), one("f3", 102, 90), one("f4", 101, 95), one("f5", 100, 105)
    got = [{k for q in row for k in q.keys} for row in together([strong, cheap, light, lighter, no], before)]
    assert got == [{"f1", "f2"}, {"f2", "f3"}, {"f2", "f3", "f4"}]
    assert together([no], before) == []
    # the wall of f2 is measured from f1
    behind = Try([replace(c("f2"), other=1)], {}, 101, 80)
    assert together([strong, behind], before) == []
    # both ways of one face are never put together
    assert together([one("f1", 60, 120), one("f1", 120, 80)], before) == []


def test_what_it_cannot_do():
    ok = Setup(AL, [1], [Load(2, 1, "N", "Z", -1)])
    assert doctor.problem(ok) is None
    assert doctor.problem(replace(ok, material=replace(AL, sy=None))) and doctor.problem(replace(ok, sweep=SimpleNamespace())) and doctor.problem(replace(ok, materials=[AL, AL]))


def test_doctor_kept_and_reopened(client, step):
    view = opened(client, step)
    client.post("/api/part/run", json=body(view))
    st = finish(client)
    folder, row = st["folder"], st["rows"][0]
    assert client.get("/api/part/doctor", params={"run": folder}).status_code == 404
    r = client.post("/api/part/doctor", json={"folder": folder})
    assert r.status_code == 200 and r.json()["mode"] == "doctor", r.text
    st = finish(client)
    assert st["state"] == "bitti" and st["rows"][0]["outputs"] == row["outputs"], st["error"]
    d = client.get("/api/part/doctor", params={"run": folder}).json()
    assert d["whole"] and len(d["tries"]) == st["doctor"]["n"] >= 6 and d["yield"] == 276 and d["before"]["s"] == row["outputs"]["s_watch"]
    assert any(len(q["changes"]) > 1 for q in d["tries"])
    taken = {f"f{i}" for i in (*body(view)["fixed"], body(view)["loads"][0]["face"])}
    for i, q in enumerate(d["tries"], 1):
        assert not taken & set(q["sizes"]) and q["s"] > 0 and q["factor"] == pytest.approx(276 / q["s"])
        s = client.get("/api/part/doctor/shape", params={"run": folder, "i": i}).json()
        assert s["add"] or s["gone"]
        assert len(s["draw"]["dims"][0]) == len(s["draw"]["dims"][1]) >= 1
        assert s["view"]["volume"] == pytest.approx(q["volume"])
        assert client.get("/api/part/doctor/scene", params={"run": folder, "i": i}).json()["shape"] == "solid"
        n = len(np.frombuffer(base64.b64decode(s["add"] or s["gone"]), "<f4"))
        assert n and n % 9 == 0
    assert client.get("/api/part/doctor/shape", params={"run": folder, "i": 99}).status_code == 404
    said = st["doctor"]
    assert client.post("/api/part/runs/open", json={"folder": folder}).json()["doctor"] == said


def test_doctor_leaves_alone_what_must_stay(client, step):
    client.post("/api/part/run", json=body(opened(client, step)))
    folder = finish(client)["folder"]
    assert client.post("/api/part/doctor", json={"folder": folder, "keep": ["colour"]}).status_code == 422
    assert client.post("/api/part/doctor", json={"folder": folder, "keep": ["hole", "wall"]}).status_code == 200
    assert finish(client)["state"] == "bitti"
    d = client.get("/api/part/doctor", params={"run": folder}).json()
    assert d["keep"] == ["hole", "wall"] and d["tries"]
    assert not {c["what"] for q in d["tries"] for c in q["changes"]} & {"hole", "wall"}


def test_doctor_stopped_half_way_keeps_what_it_has(client, step, monkeypatch):
    view = opened(client, step)
    client.post("/api/part/run", json=body(view))
    folder = finish(client)["folder"]
    job = client.app.state.part_job
    real, n = doctor.Doctor._try, []

    def two(self, m, changes):
        if len(n) == 2:
            job.stop()
        n.append(1)
        real(self, m, changes)

    monkeypatch.setattr(doctor.Doctor, "_try", two)
    client.post("/api/part/doctor", json={"folder": folder})
    finish(client)
    d = client.get("/api/part/doctor", params={"run": folder}).json()
    assert not d["whole"] and len(d["tries"]) == 2


def test_doctor_needs_a_yield_stress(client, step):
    view = opened(client, step)
    client.post("/api/part/run", json=body(view, material={"E": 68900, "nu": 0.33, "sy": None, "rho": None, "name": ""}))
    st = finish(client)
    r = client.post("/api/part/doctor", json={"folder": st["folder"]})
    assert r.status_code == 422 and "akma" in r.json()["error"]["message"]


def test_the_corner_before_a_rounding_is_where_the_two_faces_met():
    from types import SimpleNamespace as N
    from simlink.part.sketch import _arc

    for angle, away in ((90, 4 * (2 ** 0.5 - 1)), (60, 4.0), (120, 4 / np.sin(np.pi / 3) - 4)):  # of the corner
        half = np.radians(180 - angle) / 2
        t = np.linspace(-half, half, 41)
        ring = np.stack([-4 * np.cos(t), 4 * np.sin(t)], axis=1)  # around (0, 0), the corner to the left
        points, tris = [], []
        for y in (0.0, 10.0):
            points += [[a, y, b] for a, b in ring]
        for k in range(40):
            tris += [[k, k + 1, k + 41], [k + 1, k + 42, k + 41]]
        p = np.array(points)
        q = p[np.array(tris)]
        area = np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1)
        way = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]).sum(axis=0)
        if way[0] < 0:  # out of the material, to the middle of the circle
            tris = [[a, c, b] for a, b, c in tris]
        center = (q.mean(axis=1) * area[:, None]).sum(axis=0) / area.sum()
        part = N(face=lambda _, c=center: N(dims=[4.0], center=c.tolist()), points=points, tris=tris, tri_face=[1] * len(tris))
        at, d, r, off = _arc(part, 1, np.array([1.0, 0, 0]), np.array([0, 0, 1.0]))
        assert r == 4 and off == pytest.approx(away, rel=0.01)
        assert at == pytest.approx([-4, 0], abs=0.02) and d == pytest.approx([1, 0], abs=1e-6)
