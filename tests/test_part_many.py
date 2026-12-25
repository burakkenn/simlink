import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from test_part_api import body, client, finish, opened, step  # noqa: F401
from test_part_doctor import AL, of, shaped  # noqa: F401

from simlink.part import many
from simlink.part.doctor import Change
from simlink.part.loads import Load, Weight
from simlink.part.template import PartMaterial, Setup


def test_the_nearest_sizes_each_once(shaped):  # noqa: F811
    _, part, _, _ = shaped("bracket")
    hole, fixed = of(part, "hole", x=48), of(part, "plane", (-1, 0, 0))
    got = many.sizes_of(part, Setup(AL, [fixed], [Load(hole, 2000, "N", "Z", -1)]), np.array([9, 25, 9]))
    assert 2 <= len(got) <= many.MOST and got[0].what == "round"
    keys = [k for c in got for k in c.keys]
    assert len(keys) == len(set(keys)) and not {f"f{hole}", f"f{fixed}"} & set(keys)
    faces = [{c.face, c.other} for c in got if c.what in ("wall", "extent")]
    assert faces and all(not a & b for i, a in enumerate(faces) for b in faces[:i])


def test_what_the_keys_get(shaped):  # noqa: F811
    wall = Change("wall", ["f3"], 3, 8.0, 10.0, 2.0, [0, 0, 1], 5, 0.5)
    assert many.put_of(wall, 8.8) == pytest.approx(1.3)
    ends = Change("extent", ["f1", "f2"], 1, 50.0, 56.0, 3.0, [0, 1, 0], 2, 0.0)
    assert many.put_of(ends, 45.0) == pytest.approx(-2.5)
    assert many.put_of(Change("hole", ["f7"], 7, 9.0, 7.0, 7.0), 9.9) == pytest.approx(9.9)
    bench, part, _, work = shaped("bracket")
    f = of(part, "plane", (0, 0, 1), z=8)
    thick, _ = bench.put({f"f{f}": many.put_of(replace(wall, keys=[f"f{f}"], base=0.0), 8.8)}, work / "thick.step")
    assert next(q for q in thick.faces if q.id == f).center[2] == pytest.approx(8.8)  # the wall has the size that was asked for


def test_what_it_cannot_do():
    ok = Setup(AL, [1], [Load(2, 100, "N", "Z", -1)])
    assert many.problem(ok) is None
    for bad in (replace(ok, material=PartMaterial(68900, 0.33)), replace(ok, weight=Weight("Z", -1)), replace(ok, materials=[AL, AL]), replace(ok, loads=[Load(2, 100, "N", "Z", -1, play=0.1)])):
        assert many.problem(bad)


def test_many_kept_and_reopened(client, step):  # noqa: F811
    client.post("/api/part/run", json=body(opened(client, step)))
    st = finish(client)
    folder, row = st["folder"], st["rows"][0]
    assert not st.get("many")
    r = client.post("/api/part/many", json={"folder": folder})
    assert r.status_code == 200 and r.json()["mode"] == "many", r.text
    st = finish(client)
    assert st["state"] == "bitti" and st["rows"][0]["outputs"] == row["outputs"], st["error"]
    d = st["many"]
    assert d["s"] == row["outputs"]["s_watch"] and 2 <= len(d["sizes"]) <= many.MOST
    for q in d["sizes"]:
        assert q["at"][0] < q["at"][1] == q["old"] < q["at"][2] and q["s"][1] == d["s"] and min(q["s"]) > 0 and max(q["s"]) != min(q["s"])
    assert client.post("/api/part/runs/open", json={"folder": folder}).json()["many"] == d
    (Path(folder) / many.NAME).write_text(json.dumps({"v": 1, "stamp": 1, "s": 1, "sizes": [], "left_out": 0}), encoding="utf-8")
    assert many.read(folder) is None


def test_many_can_be_stopped_and_needs_a_yield_stress(client, step, monkeypatch):  # noqa: F811
    view = opened(client, step)
    client.post("/api/part/run", json=body(view))
    folder, job = finish(client)["folder"], client.app.state.part_job
    real = many.Many._at

    def stopping(self, *a):
        job.stop()
        return real(self, *a)
    monkeypatch.setattr(many.Many, "_at", stopping)
    client.post("/api/part/many", json={"folder": folder})
    st = finish(client)
    assert st["state"] == "durduruldu" and not st.get("many") and not (Path(folder) / many.NAME).exists()
    soft = body(view)
    soft["material"] = {**soft["material"], "sy": None}
    client.post("/api/part/run", json=soft)
    assert client.post("/api/part/many", json={"folder": finish(client)["folder"]}).status_code == 422
