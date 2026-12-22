"""The 3D data of a solved case (simlink/scene3d.py): what the file holds, and that it never costs a result."""
import base64
import gzip
import json
from pathlib import Path

import numpy as np
import pytest
import pyvista as pv

from simlink import history, pictures, scene3d
from simlink.runner import refine_study, run_study
from simlink.templates.plate import PLATE
from test_api import PLATE_BASE, _tensile_run, fake_client, wait_done  # noqa: F401 — fixture
from webapi import fake


def _f32(text, width=3):
    a = np.frombuffer(base64.b64decode(text), "<f4")
    return a.reshape(-1, width) if width > 1 else a


def _u32(text, width):
    return np.frombuffer(base64.b64decode(text), "<u4").reshape(-1, width)


def _read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


# ---------------------------------------------------------------- frame_sets

def _curve(forces):
    return [(float(i), float(f)) for i, f in enumerate(forces)]


def _pull(n=69, knee=4, peak=60):
    """A tensile curve as ANSYS solves one: a few steep elastic points, a sharp knee, a long rise, a short neck."""
    dl = np.r_[np.linspace(0, 0.09, knee + 1), 0.09 + 12 * np.linspace(0, 1, n - knee) ** 2][:n]
    i = np.arange(n)
    f = np.where(i <= knee, 16000 * i / knee, 16000 + 3000 * np.clip((dl - 0.09) / (dl[peak] - 0.09), 0, None) ** 0.7)
    f[peak:] = 19000 - 250 * np.arange(n - peak)
    return [(float(x), float(y)) for x, y in zip(dl, f)]


def _off(curve, idx):
    """Largest force error of a blend by elongation between the moments `idx`, as a share of the highest force."""
    c = np.array(curve)
    x, y = c[[0, *idx]].T
    return float(np.max(np.abs(np.interp(c[:, 0], x, y) - c[:, 1])) / c[:, 1].max())


def test_frame_sets_follow_the_bends_of_the_curve():
    curve = _pull()
    got = scene3d.frame_sets([None] + [2 * i for i in range(1, 69)], curve)
    idx = [i for i, _ in got]
    assert len(got) == 12 and idx == sorted(set(idx)) and all(s == 2 * i for i, s in got)
    assert 4 in idx and 60 in idx and idx[-1] == 68  # the end of the elastic part, the peak, the last point
    assert [i for i in idx if 60 < i < 68]  # the neck has one of its own
    assert _off(curve, idx) <= scene3d.FOLLOWED
    even = [int(round(k)) for k in np.linspace(1, 68, 12)]
    assert _off(curve, even) > 0.05  # what an even spread over the points would do


def test_a_few_moments_are_the_peak_the_end_and_the_knee():
    def chosen(n):
        return [i for i, _ in scene3d.frame_sets([None] + list(range(1, 69)), _pull(), n=n)]
    assert chosen(1) == chosen(2) == [60, 68]
    assert chosen(3)[1:] == [60, 68] and chosen(3)[0] in (4, 5, 6)  # the elastic part ends at 4


def test_moments_left_over_divide_the_longest_stretches():
    line = [(float(i), 10.0 * i) for i in range(41)]  # nothing bends
    assert [i for i, _ in scene3d.frame_sets([None] + list(range(1, 41)), line, n=4)] == [10, 20, 30, 40]


def test_frame_sets_when_the_elongation_stands_still_or_goes_back():
    curve = [(0.0, 0.0), (1.0, 5.0), (1.0, 7.0), (0.9, 8.0), (1.2, 9.0), (1.2, 6.0)]
    got = [i for i, _ in scene3d.frame_sets([None, 1, 2, 3, 4, 5], curve, n=4)]
    assert len(got) == 4 and {4, 5} <= set(got)


def test_frame_sets_stop_at_the_kept_curve():
    sets = [None] + list(range(1, 50))  # the solver went on; the curve was cut after 20 points
    got = scene3d.frame_sets(sets, _curve(range(20)), n=4)
    assert got[-1] == (19, 19) and len(got) == 4


def test_frame_sets_short_curve_uses_all():
    assert scene3d.frame_sets([None, 1, 2, 3], _curve([0, 5, 9, 7])) == [(1, 1), (2, 2), (3, 3)]


def test_frame_sets_skip_missing_sets():
    sets = [None, 1, None, 3, 4, None]
    got = scene3d.frame_sets(sets, _curve([0, 1, 9, 3, 2, 1]))  # the peak and the last point have no set
    assert got == [(1, 1), (3, 3), (4, 4)]
    many = [None] + [None if i % 3 == 0 else i for i in range(1, 60)]
    assert all(s is not None for _, s in scene3d.frame_sets(many, _curve(range(60))))
    assert scene3d.frame_sets([None, None], _curve([0, 1])) == []


# ---------------------------------------------------------------- reading ANSYS and writing the file

class _Mesh:
    def __init__(self, grid, nnum):
        self.grid, self.nnum = grid, nnum


class _Post:
    """One value per node of `nnum`: a function of the node number and of the set in memory."""

    def __init__(self, mapdl):
        self.m = mapdl

    def nodal_eqv_stress(self):
        return self.m.nnum * 10.0 * self.m.nset

    def nodal_plastic_eqv_strain(self):
        return self.m.nnum * 0.001 * self.m.nset

    def nodal_displacement(self, comp):
        assert comp == "ALL"
        return np.c_[self.m.nnum * 0.01, self.m.nnum * 0.02, self.m.nnum * 0.03] * self.m.nset


class _Mapdl:
    def __init__(self, grid, nnum=None):
        nnum = np.sort(np.asarray(grid["ansys_node_num"] if nnum is None else nnum))
        self.mesh, self.nnum, self.nset, self.calls = _Mesh(grid, nnum), nnum, 1, []
        self.post_processing = _Post(self)

    def set(self, *a, **kw):
        self.calls.append(("set", a, kw))
        self.nset = kw.get("nset", self.nset)

    def post1(self):
        self.calls.append(("post1",))

    def finish(self):
        self.calls.append(("finish",))


def _quads(nx=2, ny=1, w=10.0, h=5.0, shuffle=False):
    g = pictures.synthetic_grid(nx=nx, ny=ny, w=w, h=h)
    if shuffle:
        g["ansys_node_num"] = np.random.default_rng(1).permutation(g.n_points) + 1
    return g


def test_values_follow_node_numbers(tmp_path):
    g = _quads(3, 2, shuffle=True)
    nums = np.asarray(g["ansys_node_num"])
    name = scene3d.save(_Mapdl(g), [(4, 1), (7, 2)], tmp_path, 3, kinds=("vonmises", "plastic", "deform"),
                        shape="plane", thickness=2.0)
    assert name == "case_003_scene.json"
    d = _read(tmp_path / name)
    assert d["v"] == 1 and d["shape"] == "plane" and d["thickness"] == 2.0
    assert d["kinds"] == ["vonmises", "plastic", "deform"] and [f["i"] for f in d["frames"]] == [4, 7]
    points = _f32(d["points"])
    assert d["n_points"] == len(points) == g.n_points
    def at(p):
        return round(float(p[0]), 3), round(float(p[1]), 3)
    node = {at(p): n for p, n in zip(np.asarray(g.points), nums)}
    n = np.array([node[at(p)] for p in points], float)
    for frame, nset in zip(d["frames"], (1, 2)):
        assert _f32(frame["vonmises"], 1) == pytest.approx(10 * n * nset)
        assert _f32(frame["plastic"], 1) == pytest.approx(0.001 * n * nset, rel=1e-6)
        u = np.c_[n * 0.01, n * 0.02, n * 0.03] * nset
        assert _f32(frame["u"]) == pytest.approx(u, rel=1e-6)
        assert _f32(frame["deform"], 1) == pytest.approx(np.linalg.norm(u, axis=1), rel=1e-6)
    assert d["max"]["vonmises"] == pytest.approx(10 * g.n_points * 2)
    assert d["max"]["deform"] == pytest.approx(g.n_points * 2 * np.linalg.norm([0.01, 0.02, 0.03]))
    tris = _u32(d["tris"], 3)
    assert len(tris) == 2 * 6 and tris.max() < d["n_points"]


def test_the_scale_ends_at_the_largest_value_of_all_frames(tmp_path):
    m = _Mapdl(_quads())
    m.post_processing.nodal_eqv_stress = lambda: m.nnum * {1: 1.0, 2: 9.0, 3: 5.0}[m.nset]  # highest in the middle
    d = _read(tmp_path / scene3d.save(m, [(1, 1), (2, 2), (3, 3)], tmp_path, 1, kinds=("vonmises", "deform"), shape="plane"))
    top = {k: max(float(_f32(f[k], 1).max()) for f in d["frames"]) for k in ("vonmises", "deform")}
    assert d["max"] == pytest.approx(top) and d["max"]["vonmises"] == pytest.approx(54)


def test_missing_node_gives_no_file(tmp_path):
    g = _quads()
    (tmp_path / "case_001_scene.json").write_text("old", encoding="utf-8")
    m = _Mapdl(g, np.asarray(g["ansys_node_num"])[[0, 1, 3, 4, 5]])
    assert scene3d.save(m, [(1, 1)], tmp_path, 1, kinds=("vonmises",), shape="plane") is None
    assert list(tmp_path.iterdir()) == []  # an older mesh's file never stays


def test_no_sets_no_file(tmp_path):
    assert scene3d.save(_Mapdl(_quads()), [], tmp_path, 1, kinds=("vonmises",), shape="plane") is None


def test_only_the_asked_kinds(tmp_path):
    name = scene3d.save(_Mapdl(_quads()), [(0, None)], tmp_path, 1, kinds=("vonmises", "deform"), shape="plane")
    d = _read(tmp_path / name)
    assert d["kinds"] == ["vonmises", "deform"] and set(d["max"]) == {"vonmises", "deform"}
    assert set(d["frames"][0]) == {"i", "u", "vonmises", "deform"} and d["thickness"] is None


def test_the_set_in_memory_is_used_when_no_set_is_named(tmp_path):
    m = _Mapdl(_quads())
    scene3d.save(m, [(0, None)], tmp_path, 1, kinds=("vonmises",), shape="plane")
    assert m.calls == []


def _area(points, tris):
    a, b, c = (points[tris[:, k]] for k in range(3))
    return 0.5 * np.cross(b - a, c - a)[:, 2]


def test_plane_mirror_keeps_values(tmp_path):
    g = _quads(4, 2)  # a quarter in x, y >= 0
    m = _Mapdl(g)
    name = scene3d.save(m, [(0, None)], tmp_path, 1, kinds=("vonmises", "deform"), shape="plane",
                        mirror=("x", "y"), thickness=5.0)
    d = _read(tmp_path / name)
    points, u = _f32(d["points"]), _f32(d["frames"][0]["u"])
    assert d["n_points"] == 9 * 5  # whole plate, the nodes on the mirror planes only once
    assert points[:, 0].min() == -10 and points[:, 0].max() == 10 and points[:, 1].min() == -5
    assert d["max"]["vonmises"] == pytest.approx(10 * g.n_points)  # mirroring adds no new values
    values = _f32(d["frames"][0]["vonmises"], 1)
    at = {tuple(p[:2]): i for i, p in enumerate(points)}
    for (x, y), i in at.items():
        q = at[(abs(x), abs(y))]
        assert values[i] == values[q]
        want = u[q] * [-1 if x < 0 else 1, -1 if y < 0 else 1, 1]
        assert u[i] == pytest.approx(want)
    tris = _u32(d["tris"], 3)
    assert np.all(_area(points, tris) > 0)  # every triangle the same way round
    assert _area(points, tris).sum() == pytest.approx(20 * 10)
    edges = _u32(d["edges"], 2)
    assert len(edges) == 2 * (8 + 4)  # the outline only, nothing left on the mirror planes
    ends = points[edges]
    assert np.all((np.abs(ends[..., 0]).min(axis=1) == 10) | (np.abs(ends[..., 1]).min(axis=1) == 5))


def test_revolve_keeps_the_half_section_and_leaves_the_axis_open(tmp_path):
    g = _quads(2, 3, w=4.0, h=9.0)  # x: radius, y >= 0
    name = scene3d.save(_Mapdl(g), [(0, None)], tmp_path, 1, kinds=("vonmises",), shape="revolve", mirror=("y",))
    d = _read(tmp_path / name)
    points = _f32(d["points"])
    assert points[:, 0].min() == 0 and points[:, 1].min() == -9 and points[:, 1].max() == 9
    ends = points[_u32(d["edges"], 2)]
    assert len(ends) == 2 + 2 + 6  # both ends and the outer surface; no axis, no mid plane
    assert not np.any((ends[:, 0, 0] == 0) & (ends[:, 1, 0] == 0))
    assert not np.any((ends[:, 0, 1] == 0) & (ends[:, 1, 1] == 0))


def _bricks(nx=2, ny=2, nz=2):
    g = pv.ImageData(dimensions=(nx + 1, ny + 1, nz + 1), spacing=(1.0, 2.0, 0.5)).cast_to_unstructured_grid()
    g["ansys_node_num"] = np.arange(1, g.n_points + 1)
    return g


def test_solid_is_the_outer_surface_of_the_whole_body(tmp_path):
    g = _bricks()  # an eighth: 2 x 4 x 1
    m = _Mapdl(g)
    name = scene3d.save(m, [(0, None)], tmp_path, 1, kinds=("vonmises",), shape="solid", mirror=("x", "y", "z"))
    d = _read(tmp_path / name)
    points, tris = _f32(d["points"]), _u32(d["tris"], 3)
    assert d["edges"] == ""
    assert d["n_points"] == len(points) == 5 * 5 * 5 - 3 * 3 * 3 and tris.max() < len(points)
    half = np.array([2.0, 4.0, 1.0])
    assert np.all(np.isclose(np.abs(points), half).any(axis=1))  # surface points only
    a, b, c = (points[tris[:, k]] for k in range(3))
    normal = np.cross(b - a, c - a)
    assert np.sum(normal * (a + b + c), axis=1).min() > 0  # all facing out
    assert np.linalg.norm(normal, axis=1).sum() / 2 == pytest.approx(2 * (4 * 8 + 4 * 2 + 8 * 2))


def test_solid_max_is_the_outer_surface(tmp_path):
    g = _bricks()
    ids = np.arange(1, g.n_points + 1)
    inner = 13  # the centre node of the 3 x 3 x 3 block
    ids[inner], ids[-1] = ids[-1], ids[inner]
    g["ansys_node_num"] = ids
    name = scene3d.save(_Mapdl(g), [(0, None)], tmp_path, 1, kinds=("vonmises", "deform"), shape="solid")
    d = _read(tmp_path / name)
    values = _f32(d["frames"][0]["vonmises"], 1)
    assert d["max"]["vonmises"] == pytest.approx(values.max()) and values.max() < 270  # as the PNG's colour bar
    assert d["max"]["deform"] == pytest.approx(_f32(d["frames"][0]["deform"], 1).max())


def test_section_max_counts_every_node_of_the_section(tmp_path):
    g = _quads(2, 2)
    ids = np.arange(1, g.n_points + 1)
    ids[4], ids[-1] = ids[-1], ids[4]  # the largest value in the middle of the section
    g["ansys_node_num"] = ids
    name = scene3d.save(_Mapdl(g), [(0, None)], tmp_path, 1, kinds=("vonmises",), shape="revolve", mirror=("y",))
    assert _read(tmp_path / name)["max"]["vonmises"] == pytest.approx(90)


def test_a_failed_export_is_logged_and_gives_none(tmp_path, caplog):
    m = _Mapdl(_quads())
    m.post_processing.nodal_eqv_stress = lambda: m.nnum * np.nan
    assert scene3d.save(m, [(0, None)], tmp_path, 7, kinds=("vonmises",), shape="plane") is None
    assert "case_007_scene.json" in caplog.text and "non-finite value" in caplog.text


def test_one_name_for_the_file():
    assert scene3d.scene_name(3) == "case_003_scene.json"
    assert scene3d.SCENE_NAME.fullmatch(scene3d.scene_name(12))


# ---------------------------------------------------------------- the size limit

SETS = [(i, i) for i in range(1, 13)]


def _peak_at(k):
    """13 points with the force peak at `k` and the bend at 3."""
    force = [min(17.0 * i, 50.0 + i) for i in range(13)]
    force[k] = 70.0
    return _curve(force)


def _sets_read(m):
    return [c[2]["nset"] for c in m.calls if c[0] == "set"]


def test_large_mesh_gets_fewer_frames_and_reads_no_more(tmp_path):
    m = _Mapdl(_bricks(36, 180, 12))  # 12 frames of it would be about 32 MB
    name = scene3d.save(m, SETS, tmp_path, 1, kinds=("vonmises", "plastic", "deform"), shape="solid",
                        mirror=("x", "y", "z"), curve=_peak_at(5))
    size = (tmp_path / name).stat().st_size
    d = _read(tmp_path / name)
    idx = [f["i"] for f in d["frames"]]
    assert scene3d.MAX_BYTES == 24 * 1024 * 1024
    assert 2 < len(idx) < 12 and 5 in idx and idx[-1] == 12 and idx == sorted(idx)
    assert _sets_read(m) == idx  # only the frames that are written are read from ANSYS
    one = len(json.dumps(d["frames"][-1], separators=(",", ":")))
    assert size <= scene3d.MAX_BYTES < size + one  # as many as fit


@pytest.mark.parametrize("peak,want", [(5, [5, 12]), (1, [1, 12]), (12, [12])])
def test_never_below_the_peak_and_the_last_point(tmp_path, monkeypatch, peak, want):
    monkeypatch.setattr(scene3d, "MAX_BYTES", 100)
    m = _Mapdl(_quads())
    d = _read(tmp_path / scene3d.save(m, SETS, tmp_path, 1, kinds=("vonmises",), shape="plane", curve=_peak_at(peak)))
    assert [f["i"] for f in d["frames"]] == want == _sets_read(m)


def test_the_frames_that_fit_are_those_at_the_bends(tmp_path, monkeypatch):
    def frames():
        m = _Mapdl(_quads())
        return [f["i"] for f in _read(tmp_path / scene3d.save(m, SETS, tmp_path, 1, kinds=("vonmises",), shape="plane", curve=_peak_at(8)))["frames"]]
    frames()
    size = (tmp_path / "case_001_scene.json").stat().st_size
    monkeypatch.setattr(scene3d, "MAX_BYTES", size - 1)
    assert len(frames()) == 11
    one = (size - (tmp_path / "case_001_scene.json").stat().st_size)
    monkeypatch.setattr(scene3d, "MAX_BYTES", size - 8 * one - 1)  # room for three
    assert frames() == [3, 8, 12]


def test_a_small_mesh_keeps_all_its_frames(tmp_path):
    d = _read(tmp_path / scene3d.save(_Mapdl(_quads()), SETS, tmp_path, 1, kinds=("vonmises",), shape="plane", curve=_peak_at(5)))
    assert [f["i"] for f in d["frames"]] == list(range(1, 13))


def test_midside_points_are_dropped(tmp_path):
    xy = [[0, 0, 0], [2, 0, 0], [2, 2, 0], [0, 2, 0], [1, 0, 0], [2, 1, 0], [1, 2, 0], [0, 1, 0]]
    nodes = np.arange(8)[None]
    for kind, cell in ((pv.CellType.QUADRATIC_QUAD, nodes),  # quadratic cells: corners only
                       (pv.CellType.QUAD, nodes[:, :4])):  # as PyMAPDL gives it: midside nodes left as unused points
        grid = pv.UnstructuredGrid({kind: cell}, np.array(xy, float))
        grid["ansys_node_num"] = np.arange(1, 9)
        name = scene3d.save(_Mapdl(grid), [(0, None)], tmp_path, 1, kinds=("vonmises",), shape="plane")
        d = _read(tmp_path / name)
        assert d["n_points"] == 4 and _u32(d["tris"], 3).max() == 3
        assert d["max"]["vonmises"] == pytest.approx(40)  # nodes 5-8 are not part of the drawn cells


def test_wedges_and_degenerate_faces_close_the_surface(tmp_path):
    """A hexahedron cut into two wedges, one of them written with a doubled node as ANSYS does."""
    pts = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1]], float)
    wedge = np.array([[0, 1, 2, 4, 5, 6]])
    degenerate = np.array([[0, 2, 3, 3, 4, 6, 7, 7]])
    grid = pv.UnstructuredGrid({pv.CellType.WEDGE: wedge, pv.CellType.HEXAHEDRON: degenerate}, pts)
    grid["ansys_node_num"] = np.arange(1, 9)
    d = _read(tmp_path / scene3d.save(_Mapdl(grid), [(0, None)], tmp_path, 1, kinds=("vonmises",), shape="solid"))
    points, tris = _f32(d["points"]), _u32(d["tris"], 3)
    a, b, c = (points[tris[:, k]] for k in range(3))
    normal = np.cross(b - a, c - a)
    assert len(tris) == 12 and np.linalg.norm(normal, axis=1).sum() / 2 == pytest.approx(6)
    assert np.sum(normal * ((a + b + c) / 3 - 0.5), axis=1).min() > 0


# ---------------------------------------------------------------- templates

def test_templates_export_and_leave_the_session_finished(tmp_path):
    m = _Mapdl(_quads())
    name = PLATE.save_scene(m, PLATE_BASE, tmp_path, 1)
    d = _read(tmp_path / name)
    assert d["shape"] == "plane" and d["thickness"] == 5 and [f["i"] for f in d["frames"]] == [0]
    assert d["kinds"] == list(PLATE.picture_kinds)
    assert m.calls == [("post1",), ("set", ("LAST",), {}), ("finish",)]


@pytest.mark.parametrize("make,shape", [("tensile", "revolve"), ("flat", "solid"), ("notched", "revolve")])
def test_tensile_templates_export_their_frames(tmp_path, monkeypatch, make, shape):
    from simlink.templates.flat import make_flat
    from simlink.templates.notched import make_notched
    from simlink.templates.tensile import make_tensile
    from test_tensile import _mat
    tpl = {"tensile": make_tensile, "flat": make_flat, "notched": make_notched}[make](_mat())
    assert tpl.save_scene(None, {}, tmp_path, 1) is None  # nothing solved yet: ANSYS is not asked
    tpl.scene_frames = [(1, 1), (5, 3)]
    tpl.scene_curve = _peak_at(1)
    m = _Mapdl(_bricks() if shape == "solid" else _quads())
    d = _read(tmp_path / tpl.save_scene(m, {}, tmp_path, 1))
    assert d["shape"] == shape and d["thickness"] is None and [f["i"] for f in d["frames"]] == [1, 5]
    assert d["kinds"] == ["vonmises", "plastic", "deform"]
    assert m.calls[0] == ("post1",) and m.calls[-1] == ("finish",)
    assert [c[2]["nset"] for c in m.calls if c[0] == "set"] == [1, 3]
    monkeypatch.setattr(scene3d, "MAX_BYTES", 100)  # too big: the template's peak and the last point stay
    tpl.scene_frames = [(1, 1), (3, 2), (5, 3), (8, 4)]
    tpl.scene_curve = _peak_at(3)
    d = _read(tmp_path / tpl.save_scene(m, {}, tmp_path, 1))
    assert [f["i"] for f in d["frames"]] == [3, 8]


# ---------------------------------------------------------------- runner, API, history

class _Broken(fake.FakeSolve):
    def save_scene(self, mapdl, p, folder, index):
        raise RuntimeError("3B yazılamadı")


def test_failed_export_keeps_result(tmp_path, monkeypatch):
    monkeypatch.setenv("SIMLINK_FAKE_DELAY", "0")
    monkeypatch.setenv("CI", "true")  # blank PNGs: this test is not about drawing
    res, folder = run_study(_Broken(PLATE), [dict(PLATE_BASE)], mapdl_factory=fake.fake_factory, out_root=tmp_path)
    r = res[0]
    assert r.status == "tamam" and r.scene is None
    assert sorted(r.pictures) == ["deform", "vonmises"] and all((folder / n).exists() for n in r.pictures.values())


class _PerMesh:
    """Local values keep moving, so a refine is offered; the scene file says which mesh it is from."""
    key, main_output, tolerance, broken_from = "fake", "y", 0.05, 99
    local_outputs = [("s", "s", "")]

    def __init__(self):
        self.level = None

    def validate(self, p):
        return None

    def reference(self, p):
        return None

    def solve(self, mapdl, p, level):
        self.level = level
        return {"y": 100.0, "s": [1.0, 2.0, 3.0, 4.0, 5.0][level], "n_elem": 100 * 4 ** level}

    def save_scene(self, mapdl, p, folder, index):
        if self.level >= self.broken_from:
            raise RuntimeError("yazılamadı")
        name = f"case_{index:03d}_scene.json"
        (folder / name).write_text(str(self.level), encoding="utf-8")
        return name


class _M:
    def exit(self):
        pass


def test_refine_rewrites_scene(tmp_path):
    t = _PerMesh()
    res, folder = run_study(t, [{"x": 1.0}], mapdl_factory=_M, out_root=tmp_path)
    assert res[0].can_refine and res[0].scene == "case_001_scene.json"
    assert (folder / res[0].scene).read_text(encoding="utf-8") == "1"
    refine_study(t, [{"x": 1.0}], res, folder, mapdl_factory=_M)
    assert res[0].scene == "case_001_scene.json" and (folder / res[0].scene).read_text(encoding="utf-8") == "2"
    t.broken_from = 3
    refine_study(t, [{"x": 1.0}], res, folder, mapdl_factory=_M)
    assert res[0].scene is None and not (folder / "case_001_scene.json").exists()  # the old mesh's would mislead
    assert res[0].status == "tamam" and res[0].mesh_level == 3


def test_fake_tensile_run_serves_the_scene(fake_client, monkeypatch):
    monkeypatch.setenv("CI", "true")
    s = _tensile_run(fake_client)
    row = s["rows"][0]
    name = row["scene"]
    assert name == "case_001_scene.json"
    r = fake_client.get(f"/api/run/scene/{name}", params={"run": s["folder"], "v": 2})
    assert r.status_code == 200 and r.headers["content-encoding"] == "gzip"
    assert r.headers["cache-control"] == "no-store" and r.headers["content-type"] == "application/json"
    d = r.json()  # the client unpacks it
    on_disk = (Path(s["folder"]) / name).read_bytes()
    assert d == json.loads(on_disk) and on_disk.startswith(b"{")  # plain JSON on disk
    assert d["shape"] == "revolve" and d["kinds"] == ["vonmises", "plastic", "deform"]
    curve = row["outputs"]["curve"]
    idx = [f["i"] for f in d["frames"]]
    assert len(idx) == scene3d.FRAMES and idx[-1] == len(curve) - 1 and int(np.argmax(np.array(curve)[:, 1])) in idx


@pytest.mark.parametrize("key,shape", [("plate", "plane"), ("flat", "solid"), ("notched", "revolve")])
def test_fake_scene_has_the_right_shape(tmp_path, monkeypatch, key, shape):
    from simlink.templates.flat import make_flat
    from simlink.templates.notched import make_notched
    from test_notched import _ap50  # a real hardening table
    monkeypatch.setenv("SIMLINK_FAKE_DELAY", "0")
    tpl = {"plate": lambda: PLATE, "flat": lambda: make_flat(_ap50()), "notched": lambda: make_notched(_ap50())}[key]()
    t = fake.FakeSolve(tpl)
    p = {q.name: q.default for q in tpl.params}
    t.solve(None, p, 0)
    d = _read(tmp_path / t.save_scene(None, p, tmp_path, 1))
    assert d["shape"] == shape and 1 <= len(d["frames"]) <= scene3d.FRAMES and (len(d["frames"]) == 1) == (key == "plate")
    assert d["thickness"] == (p["t"] if key == "plate" else None)
    assert len(_u32(d["tris"], 3)) > 10 and (d["edges"] == "") == (shape == "solid")


def test_scene_endpoint_rejects_other_runs_and_names(fake_client, monkeypatch):
    monkeypatch.setenv("CI", "true")
    name = "case_001_scene.json"
    assert fake_client.get(f"/api/run/scene/{name}").status_code == 404  # no run yet
    fake_client.post("/api/run", json={"template": "plate", "base": PLATE_BASE, "sweep": {}})
    s = wait_done(fake_client)
    assert fake_client.get(f"/api/run/scene/{name}", params={"run": s["folder"]}).status_code == 200
    r = fake_client.get(f"/api/run/scene/{name}", params={"run": s["folder"] + "-eski"})
    assert r.status_code == 404 and r.json()["error"]["field"] == "run"
    for bad in ("inputs.json", "results.csv", "..%2Finputs.json", "case_1_scene.json", "case_002_scene.json"):
        assert fake_client.get(f"/api/run/scene/{bad}").status_code == 404, bad


def test_history_finds_the_scene_file(fake_client, monkeypatch):
    monkeypatch.setenv("CI", "true")
    fake_client.post("/api/run", json={"template": "plate", "base": PLATE_BASE, "sweep": {}})
    folder = Path(wait_done(fake_client)["folder"])
    assert history.load_run(folder)["rows"][0]["scene"] == "case_001_scene.json"
    (folder / "case_001_scene.json").unlink()  # a run from before the 3D view
    assert history.load_run(folder)["rows"][0]["scene"] is None


# ---------------------------------------------------------------- real ANSYS (VPN on)

def _solve_and_export(tpl, p, tmp_path, monkeypatch, level=1):  # level 1: the coarsest a study reports
    """Solve, draw the PNGs (keeping each colour bar's top) and export the scene, all in one real session."""
    import time

    from simlink.session import start_mapdl
    tops = {}
    plain = pv.Plotter.add_mesh

    def spy(self, mesh, *a, **kw):
        if "scalar_bar_args" in kw:
            title = kw["scalar_bar_args"]["title"].strip()
            tops[next(k for k, v in pictures.LABELS.items() if v == title)] = float(np.max(mesh[kw["scalars"]]))
        return plain(self, mesh, *a, **kw)

    monkeypatch.setattr(pv.Plotter, "add_mesh", spy)
    m = start_mapdl()
    try:
        out = tpl.solve(m, p, level)
        tpl.save_pictures(m, p, tmp_path, 1)
        t0 = time.monotonic()
        name = tpl.save_scene(m, p, tmp_path, 1)
        seconds = time.monotonic() - t0
    finally:
        m.exit()
    assert name, "3D export failed"
    d = _read(tmp_path / name)
    size = (tmp_path / name).stat().st_size
    packed = len(gzip.compress((tmp_path / name).read_bytes(), 5))
    print(f"\n{tpl.key} level {level}: export {seconds:.1f} s, {size / 1e6:.2f} MB ({packed / 1e6:.2f} MB gzip), "
          f"{d['n_points']} points, {len(d['frames'])} frames\n  scene max {d['max']}\n  PNG bar top {tops}")
    assert seconds < 20 and size <= scene3d.MAX_BYTES
    if out.get("curve"):
        assert int(np.argmax(np.array(out["curve"])[:, 1])) in [f["i"] for f in d["frames"]]
    last = float(_f32(d["frames"][-1]["vonmises"], 1).max())  # the PNG is the last moment; the 3D scale covers all
    assert last == pytest.approx(tops["vonmises"], rel=0.005) and d["max"]["vonmises"] >= last * (1 - 1e-6)
    return d, out


@pytest.mark.mapdl
def test_real_scene_notched_ap50(tmp_path, monkeypatch):
    from simlink.templates.notched import NotchedTemplate, pull_from_tests
    from test_notched import BASE, _ap50, _tests
    tests = _tests("r3.18")
    d, out = _solve_and_export(NotchedTemplate(_ap50(), tests), {**BASE, "pull": pull_from_tests(tests)},
                               tmp_path, monkeypatch)
    assert d["shape"] == "revolve" and d["frames"][-1]["i"] == len(out["curve"]) - 1


@pytest.mark.mapdl
def test_real_scene_round(tmp_path, monkeypatch):
    from simlink.templates.tensile import make_tensile
    from test_tensile import SAMPLE, material_from_test
    mat = material_from_test(SAMPLE, "force_extension", "Uzama (mm)", "Kuvvet (N)", nu=0.3, A0=78.5, L0=50)
    tpl = make_tensile(mat)
    d, out = _solve_and_export(tpl, {**{q.name: q.default for q in tpl.params}, "D": 10.0}, tmp_path, monkeypatch)
    assert d["shape"] == "revolve" and d["frames"][-1]["i"] == len(out["curve"]) - 1


@pytest.mark.mapdl
def test_real_scene_flat(tmp_path, monkeypatch):
    from simlink.templates.flat import make_flat
    from test_flat import BASE, _mat
    d, out = _solve_and_export(make_flat(_mat()), dict(BASE), tmp_path, monkeypatch)
    assert d["shape"] == "solid" and d["edges"] == "" and d["frames"][-1]["i"] == len(out["curve"]) - 1


@pytest.mark.mapdl
def test_real_scene_plate(tmp_path, monkeypatch):
    d, _ = _solve_and_export(PLATE, dict(PLATE_BASE), tmp_path, monkeypatch)
    assert d["shape"] == "plane" and d["thickness"] == PLATE_BASE["t"] and len(d["frames"]) == 1
