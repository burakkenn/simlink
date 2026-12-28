"""Other sizes on a STEP part: against what comes out by hand."""
from math import pi

import numpy as np
import pytest

from simlink.part import mesher, resize
from tests.parts import make

pytestmark = pytest.mark.skipif(not mesher.available(), reason="Gmsh is not installed")
BLEND = 50 * (1 - pi / 4)  # the corner of a rounding along the bracket, per R²


@pytest.fixture(scope="module")
def bench(tmp_path_factory):
    d = tmp_path_factory.mktemp("bench")
    step = make("bracket", d / "p.step")
    part = mesher.read_part(step, d)
    b = mesher.Bench(step, part, d / "b")
    b.part, b.dir = part, d
    yield b
    b.close()


def face(part, kind, axis=0, at=None, size=None):
    return next(f.id for f in part.faces if f.kind == kind and (at is None or abs(f.center[axis] - at) < 0.5) and (size is None or f.dims[0] == size))


@pytest.fixture(scope="module")
def key(bench):
    p, f = bench.part, lambda *a, **k: f"f{face(bench.part, *a, **k)}"
    k = dict(hole=f("hole", size=12.0), low=f("hole", 1, 12), high=f("hole", 1, 38), blend=f("inner"), end=f("plane", 0, 70), top=f("plane", 2, 70), floor=f("plane", 2, 8),
             wall=f("plane", 0, 8), side=f("plane", 1, 50), under=f("plane", 2, 0))
    a, b = sorted(int(k[q][1:]) for q in ("end", "floor"))
    return {**k, "edge": f"e{a}-{b}-0", "area": p.face(int(k["side"][1:])).area}


CASES = [
    ({"hole": 16}, -8 * pi * 28), ({"hole": 8}, 8 * pi * 20), ({"blend": 10}, BLEND * 64), ({"blend": 0}, -BLEND * 36),
    ({"end": 15}, 6000), ({"end": -10}, -4000), ({"top": 10}, 4000), ({"floor": 2}, 6200 - 72 * pi), ({"wall": -2}, -6200 + 4 * pi * 4.5 ** 2),
    ({"under": 2}, 7000 - 72 * pi), ({"edge": 3}, -BLEND * 9),
    ({"hole": 18, "low": 11, "high": 11, "blend": 10, "end": 10, "edge": 3}, -8 * pi * 45 - 16 * pi * 10 + BLEND * 55 + 4000),
]


@pytest.mark.parametrize("sizes, more", CASES, ids=lambda v: "+".join(v) if isinstance(v, dict) else "")
def test_volume_and_faces(bench, key, sizes, more):
    step = bench.dir / "new.step"
    part, _ = bench.put({key[k]: v for k, v in sizes.items()}, step)
    assert part.volume - bench.part.volume == pytest.approx(more, rel=1e-4, abs=0.05)
    assert part.put and {f.id for f in part.faces} >= {f.id for f in bench.part.faces} - ({int(key["blend"][1:])} if sizes.get("blend") == 0 else set())
    for k, v in sizes.items():
        if k in ("hole", "low", "high") or (k == "blend" and v):
            assert part.face(int(key[k][1:])).dims == [v]
    # the mesh gives every face the number it is drawn with
    m = mesher.mesh_part(step, bench.dir / "m", 12, 12, faces=part.faces)
    assert set(m.faces) == {f.id for f in part.faces}
    for f in part.faces:
        drawn, solved = part.points[part.tris[part.tri_face == f.id]].reshape(-1, 3), m.xyz[m.faces[f.id][:, :3]].reshape(-1, 3)
        assert np.allclose([drawn.min(0), drawn.max(0)], [solved.min(0), solved.max(0)], atol=0.6), f


def test_side_face_with_a_rounding_across(bench, key):
    part, _ = bench.put({key["side"]: 5}, bench.dir / "new.step")
    assert part.volume - bench.part.volume == pytest.approx(5 * key["area"], rel=1e-6)
    assert len(part.faces) == len(bench.part.faces) and part.face(int(key["blend"][1:])).kind == "inner"


def test_a_removed_rounding_leaves_an_edge_with_its_name(bench, key):
    _, more = bench.put({key["blend"]: 0}, bench.dir / "new.step")
    found = next(e for e in more["edges"] if e["key"] == key["blend"])
    assert np.allclose(np.array(found["ends"])[:, [0, 2]], 8)
    _, before = bench.put({}, bench.dir / "new.step")
    assert key["edge"] in {e["key"] for e in before["edges"]} and key["blend"] not in {e["key"] for e in before["edges"]}


@pytest.mark.parametrize("sizes", [{"hole": 45}, {"hole": 60}, {"hole": 0}, {"end": -20}, {"floor": -9}, {"low": 27}, {"edge": 9}, {"blend": -1}, {"end": float("nan")}])
def test_refused(bench, key, sizes):
    with pytest.raises(mesher.PartError):
        bench.put({key[k]: v for k, v in sizes.items()}, bench.dir / "no.step")
    assert bench.put({}, bench.dir / "new.step")[0].volume == pytest.approx(bench.part.volume)


def test_reach(bench, key):
    low, high = bench.reach({}, [key["hole"]])
    assert low == 0.5 and 43 <= high <= 44  # 22 mm to the end face
    low, high = bench.reach({}, [key["end"]])
    assert -16 <= low <= -15 and high > 20
    assert bench.reach({}, [key["edge"]])[1] == pytest.approx(7.5, abs=0.5)
    assert bench.reach({key["end"]: 5}, [key["hole"]])[1] >= 43


def test_unknown_key(bench):
    for k in ("f99", "x", "", "e1-2-9"):
        with pytest.raises(mesher.PartError):
            bench.put({k: 5}, bench.dir / "no.step")


def test_other_parts(tmp_path):
    for name, check in (("split", "hole"), ("round", "inner"), ("egg", None)):
        step = make(name, tmp_path / f"{name}.step")
        part = mesher.read_part(step, tmp_path)
        b = mesher.Bench(step, part, tmp_path / name)
        try:
            same, _ = b.put({}, tmp_path / "new.step")
            assert same.volume == pytest.approx(part.volume, rel=1e-6) and [f.id for f in same.faces] and {f.id for f in same.faces} == {f.id for f in part.faces}
            if check:
                f = next(f for f in part.faces if f.kind == check)
                new, _ = b.put({f"f{f.id}": f.dims[0] + 1}, tmp_path / "new.step")
                assert new.face(f.id).dims == [f.dims[0] + 1]
            else:
                with pytest.raises(mesher.PartError, match=resize.ODD_FACE):
                    b.put({"f1": 5}, tmp_path / "new.step")
        finally:
            b.close()


def test_new_rounding_is_named(bench, key):
    part, more = bench.put({key["edge"]: 3}, bench.dir / "new.step")
    (i, name), = more["made"].items()
    assert name == key["edge"] and (part.face(int(i)).kind, part.face(int(i)).dims) == ("outer", [3])
    assert key["edge"] not in {e["key"] for e in more["edges"]}


def test_a_rounding_runs_on_around_the_inner_corner(bench, key, tmp_path):
    """Where the side meets the floor, on through the inner rounding and up the wall; then the same part as a file of its own."""
    a, b = sorted(int(key[q][1:]) for q in ("side", "floor"))
    step = tmp_path / "chain.step"
    part, more = bench.put({f"e{a}-{b}-0": 2}, step)
    new = [f for f in part.faces if f.id not in {g.id for g in bench.part.faces}]
    assert sorted(f.kind for f in new) == ["curved", "outer", "outer"] and set(more["made"].values()) == {f"e{a}-{b}-0"}
    again = mesher.read_part(step, tmp_path)
    chain = {f"f{f.id}": 3 for f in again.faces if f.kind == "outer"}
    b2 = mesher.Bench(step, again, tmp_path / "b")
    try:
        bigger, _ = b2.put(chain, tmp_path / "new.step")
        assert (bench.part.volume - bigger.volume) / (bench.part.volume - again.volume) == pytest.approx(9 / 4, rel=0.02)
        gone, _ = b2.put(dict.fromkeys(chain, 0), tmp_path / "new.step")
        assert gone.volume == pytest.approx(bench.part.volume, rel=1e-6)
        one, _ = b2.put({next(iter(chain)): 3}, tmp_path / "new.step")  # the rest of the chain goes with it
    except mesher.PartError as exc:
        assert str(exc) == resize.NO_FIT, exc
        raise
    finally:
        b2.close()


def test_every_edge(bench):
    _, more = bench.put({}, bench.dir / "new.step")
    for e in more["edges"]:
        part, _ = bench.put({e["key"]: 2}, bench.dir / "new.step")
        assert abs(part.volume - bench.part.volume) > 5, e


def test_all_edges_of_a_block_at_once(tmp_path):
    step = make("beam", tmp_path / "beam.step")
    part = mesher.read_part(step, tmp_path)
    b = mesher.Bench(step, part, tmp_path / "b")
    try:
        _, more = b.put({}, tmp_path / "new.step")
        assert len(more["edges"]) == 12
        round_, named = b.put({e["key"]: 2 for e in more["edges"]}, tmp_path / "round.step")
        assert len(round_.faces) == 26 and len(named["made"]) == 20
        top = next(f for f in part.faces if f.normal[2] > 0.9)
        assert b.put({**{e["key"]: 2 for e in more["edges"]}, f"f{top.id}": 5}, tmp_path / "new.step")[0].size[2] == pytest.approx(25)
        # rounded in the file: moved, its roundings go with it
        file = mesher.read_part(tmp_path / "round.step", tmp_path)
        b2 = mesher.Bench(tmp_path / "round.step", file, tmp_path / "b2")
        try:
            top = next(f for f in file.faces if f.normal and f.normal[2] > 0.9)
            assert b2.put({f"f{top.id}": 5}, tmp_path / "new.step")[0].size[2] == pytest.approx(25, abs=1e-3)
        finally:
            b2.close()
    finally:
        b.close()


def test_small_changes_order_and_corners(tmp_path):
    step = make("beam", tmp_path / "beam.step")
    part = mesher.read_part(step, tmp_path)
    b = mesher.Bench(step, part, tmp_path / "b")
    new = tmp_path / "new.step"
    try:
        low, high = (next(f"f{f.id}" for f in part.faces if f.normal[2] * q > 0.9) for q in (-1, 1))
        thick = part.size[2]
        for sizes in ({low: -thick - 2, high: 6}, {high: 6, low: -thick - 2}):  # asked for in either order
            assert b.put(sizes, new)[0].size[2] == pytest.approx(4, abs=1e-5)
        assert b.put({high: 0.0005}, new)[0].volume / part.volume - 1 == pytest.approx(0.0005 / thick, rel=1e-3)
        every = {e["key"]: 2 for e in b.put({}, new)[1]["edges"]}
        corner = {f.id: f.center for f in b.put(every, new)[0].faces if f.id >= 20000}
        assert len(corner) == 8
        for gone in every:  # what is left of the corners keeps its number
            left = b.put({k: v for k, v in every.items() if k != gone}, new)[0]
            for f in left.faces:
                if f.id in corner:
                    assert np.linalg.norm(np.subtract(f.center, corner[f.id])) < 3, gone
    finally:
        b.close()


def test_a_bench_that_does_not_open_leaves_nothing_behind(tmp_path, monkeypatch):
    started = []
    popen = mesher.subprocess.Popen
    monkeypatch.setattr(mesher.subprocess, "Popen", lambda *a, **k: started.append(popen(*a, **k)) or started[-1])
    step = make("beam", tmp_path / "beam.step")
    part = mesher.read_part(step, tmp_path)
    with pytest.raises(mesher.PartError):
        mesher.Bench(tmp_path / "none.step", part, tmp_path / "b")
    assert started and all(c.poll() is not None for c in started)


def opened(name, tmp_path):
    step = make(name, tmp_path / f"{name}.step")
    part = mesher.read_part(step, tmp_path)
    return part, mesher.Bench(step, part, tmp_path / name)


def test_two_faces_on_one_plane_stay_two(tmp_path):
    part, b = opened("pieces", tmp_path)
    try:
        ids, hole = {f.id for f in part.faces}, face(part, "hole")
        assert len(ids) == 11 and b.reach({}, [f"f{hole}"])[1] > 15
        new, _ = b.put({f"f{hole}": 10}, tmp_path / "new.step")
        assert {f.id for f in new.faces} == ids and new.volume == pytest.approx(14000 - 250 * pi)
        mesh = mesher.mesh_part(tmp_path / "new.step", tmp_path / "m", 6, 12, faces=new.faces)
        for f in new.faces:
            assert np.linalg.norm(mesh.xyz[mesh.faces[f.id]].mean(axis=(0, 1)) - f.center) < 3, f
    finally:
        b.close()


def test_a_pocket_does_not_become_a_boss(tmp_path):
    part, b = opened("pocket", tmp_path)
    try:
        top = f"f{face(part, 'plane', 2, 10)}"
        assert b.put({top: -4}, tmp_path / "new.step")[0].volume == pytest.approx(50 * 50 * 6 - 400 - 9 * pi)
        with pytest.raises(mesher.PartError, match=resize.NO_FIT):
            b.put({top: -6}, tmp_path / "new.step")
        low, high = b.reach({}, [top])
        assert -5 <= low < -4 and high > 5
        assert b.fits({}, [top], [-4, -6]) == [True, False]
    finally:
        b.close()


def test_a_rounding_around_a_shaft_does_not_go_with_another(tmp_path):
    """The one of the arm runs on around the post: changed, the post's would be gone without a word."""
    part, b = opened("foot", tmp_path)
    try:
        assert face(part, "curved") in {f.id for f in b.put({}, tmp_path / "new.step")[0].faces}
        with pytest.raises(mesher.PartError, match=resize.ODD_ROUND):
            b.put({f"f{face(part, 'outer')}": 1}, tmp_path / "new.step")
    finally:
        b.close()


def test_a_new_rounding_cannot_be_negative(bench, key):
    for v in (-2, float("nan"), float("inf")):
        with pytest.raises(mesher.PartError, match=resize.NO_FIT):
            bench.put({key["edge"]: v}, bench.dir / "no.step")
    assert bench.fits({}, [key["edge"]], [-2, 0, 2]) == [False, True, True]
