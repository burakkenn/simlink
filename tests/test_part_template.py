import subprocess
import sys
from types import SimpleNamespace

import numpy as np
import pytest
from parts import make

from simlink import runner
from simlink.part import template as tpl
from simlink.part.loads import Load, Weight, nodal_forces, weight_forces
from simlink.part.mesher import mesh_part, read_part
from simlink.part.template import PartMaterial, PartTemplate, Setup, model_text
from simlink.part.verdict import judge, summary

AL = PartMaterial(68900, 0.33, 276, 2.7, "Al 6061-T6")


@pytest.fixture(scope="module")
def plate(tmp_path_factory):
    d = tmp_path_factory.mktemp("plate")
    step = make("plate", d / "plate.step")
    return step, read_part(step, d), mesh_part(step, d, 8, 24)


def named(part):
    """The plate's end faces (−x, +x), its hole and its top."""
    left, right = (next(f.id for f in part.faces if f.normal and f.normal[0] * s > 0.99) for s in (-1, 1))
    return left, right, next(f.id for f in part.faces if f.kind == "hole"), next(f.id for f in part.faces if f.normal and f.normal[2] > 0.99)


def forces(plate, *loads):
    _, part, mesh = plate
    return nodal_forces(mesh.xyz, mesh.faces, list(loads), {f.id: f.normal for f in part.faces})


def test_a_force_is_spread_evenly_and_exact(plate):
    _, right, hole, top = named(plate[1])
    f, size = forces(plate, Load(right, 1000, "N", "Y", -1))
    assert f.sum(axis=0) == pytest.approx([0, -1000, 0], abs=1e-9) and size == 1000
    mesh = plate[2]
    corners = np.unique(mesh.faces[right][:, :3])
    assert np.abs(f[corners]).max() < 1e-9  # flat 6-node triangles carry it on their midsides
    assert np.average(mesh.xyz[:, 1], weights=-f[:, 1]) == pytest.approx(0, abs=1e-6)  # acts in the middle
    f, _ = forces(plate, Load(top, 200, "N", "n"))
    assert f.sum(axis=0) == pytest.approx([0, 0, -200], abs=1e-9)  # into the part
    f, _ = forces(plate, Load(hole, 300, "N", "X"))
    assert f.sum(axis=0) == pytest.approx([300, 0, 0], abs=1e-9)


def test_pressure(plate):
    _, right, hole, _ = named(plate[1])
    f, size = forces(plate, Load(right, 2, "MPa", "n"))
    assert f.sum(axis=0) == pytest.approx([-500, 0, 0], abs=1e-6) and size == pytest.approx(500)
    f, _ = forces(plate, Load(right, 2, "MPa", "n", -1))
    assert f.sum(axis=0) == pytest.approx([500, 0, 0], abs=1e-6)
    f, size = forces(plate, Load(hole, 10, "MPa", "n"))
    assert np.abs(f.sum(axis=0)).max() < 1e-3 * size and size == pytest.approx(10 * np.pi * 10 * 5, rel=1e-3)
    away = plate[2].xyz[:, :2]
    assert (np.einsum("ij,ij->i", f[:, :2], away) > -1e-9).all()  # pushes the hole open


@pytest.mark.parametrize("values, edge, sy, code", [
    ([100, 101], 50, None, "no_yield"),
    ([100, 300], 50, 276, "over"),
    ([45, 52, 68], None, 276, "sharp"),
    ([50, 60, 65], None, 276, "rough"),  # still moving, but less and less
    ([50, 60], None, 276, "rough"),
    ([50], None, 276, "rough"),
    ([70, 60, 65], None, 276, "rough"),
    ([100, 101], 300, 276, "edge"),
    ([100, 101], 150, 276, "holds"),
    ([0, 0], 0, 276, "holds"),
])
def test_verdict(values, edge, sy, code):
    assert judge(values, edge, sy) == code


def test_summary_says_what_the_numbers_do_not():
    out = {"s_watch": 138.0, "s_edge": 200.0, "u_max": 3.0, "all_near": 0}
    s = summary(out, [137.0, 138.0], 276, 5.0)
    assert (s["code"], s["factor"], s["edge_higher"], s["large"], s["settled"]) == ("holds", 2.0, True, True, True)
    assert summary({**out, "u_max": 1.0}, [100.0, 138.0], 276, 5.0)["factor"] is None


@pytest.mark.parametrize("said, code, factor", [
    ({"buckle": 1.4}, "close", 1.4), ({"buckle": 0.8}, "bent", 0.8), ({"buckle": 1.0}, "bent", 1.0),
    ({"buckle": 5.0}, "holds", 5.0), ({"buckle": 12.0}, "holds", 10.0), ({"buckle": None, "buckle_ok": 1}, "holds", 10.0), ({}, "holds", 10.0),
])
def test_buckling_counts_when_it_comes_before_yield(said, code, factor):
    s = summary({"s_watch": 10.0, "s_edge": None, "u_max": 0.1, "all_near": 0, **said}, [10.0, 10.0], 100, 5.0)
    assert (s["code"], s["factor"], s["by_buckle"]) == (code, factor, factor != 10.0)


def test_buckling_beside_the_other_verdicts():
    def s(values, sy, b, edge=None):
        return summary({"s_watch": values[-1], "s_edge": edge, "u_max": 0.1, "all_near": 0, "buckle": b, "buckle_ok": 1}, values, sy, 5.0)
    assert s([300, 300], 235, 0.5)["code"] == "over"  # yields too, and says so first
    assert (s([10, 10], None, 0.5)["code"], s([10, 10], None, 0.5)["factor"]) == ("bent", 0.5)  # no yield stress is needed for that
    assert (s([10, 10], None, 2)["code"], s([10, 10], None, 2)["factor"]) == ("no_yield", None)
    assert s([10, 20], 235, 2)["code"] == "rough" and s([10, 20], 235, 0.9)["code"] == "bent"
    assert (s([100, 100], 235, 2, 300)["code"], s([100, 100], 235, 2, 300)["factor"]) == ("edge", 2)
    assert (s([200, 200], 235, 2)["code"], s([200, 200], 235, 2)["by_buckle"]) == ("holds", False)  # yield comes first


def test_an_inner_corner_is_told_when_it_carries_something():
    def s(corner, flat=1):
        return summary({"s_watch": 100.0, "s_edge": None, "u_max": 0.1, "all_near": 0, "s_corner": corner, "corner_flat": flat}, [100, 100], 235, 5.0)["corner"]
    assert [s(None), s(10), s(30), s(30, 0)] == [None, None, "flat", "round"]


SHAPES = {  # what Gmsh draws -> its inner corners, and how many have two flat sides
    "box": ("o.addBox(0,0,0,40,20,10)", 0, 0),
    "ell": ("o.fuse([(3,o.addBox(0,0,0,40,20,5))],[(3,o.addBox(0,0,0,5,20,30))])", 1, 1),
    "through hole": ("o.cut([(3,o.addBox(0,0,0,40,20,10))],[(3,o.addCylinder(20,10,-1,0,0,12,4))])", 0, 0),
    "blind hole": ("o.cut([(3,o.addBox(0,0,0,40,20,10))],[(3,o.addCylinder(20,10,4,0,0,12,4))])", 1, 0),
    "stepped shaft": ("o.fuse([(3,o.addCylinder(0,0,0,20,0,0,10))],[(3,o.addCylinder(0,0,0,50,0,0,6))])", 1, 0),
}


@pytest.mark.parametrize("name", SHAPES)
def test_inner_corners(name, tmp_path):
    from simlink.part import corner, mesher
    draw, n, flat = SHAPES[name]
    step = tmp_path / "a.step"
    subprocess.run([sys.executable, "-c", f"import gmsh; gmsh.initialize(); o=gmsh.model.occ; {draw}; o.synchronize(); gmsh.write({str(step)!r})"], check=True, capture_output=True)
    part = mesher.read_part(step, tmp_path / "w")
    got = corner.inner(part)
    assert (len(got), sum(got.values())) == (n, flat)
    mesh = mesher.mesh_part(step, tmp_path / "m", 6, 12, [])
    assert all(len(corner.nodes(mesh, pair)) for pair in got)


def test_a_rounded_corner_is_none(tmp_path):
    from simlink.part import corner, mesher
    step = tmp_path / "a.step"
    draw = "import gmsh; gmsh.initialize(); o=gmsh.model.occ; o.fuse([(3,o.addBox(0,0,0,40,20,5))],[(3,o.addBox(0,0,0,5,20,30))]); o.synchronize(); " \
           "e=[t for _,t in gmsh.model.getEntities(1) if max(abs(gmsh.model.occ.getCenterOfMass(1,t)[k]-(5,10,5)[k]) for k in range(3))<1e-6]; assert len(e)==1; o.fillet([1],e,[2]); o.synchronize(); "
    subprocess.run([sys.executable, "-c", draw + f"gmsh.write({str(step)!r})"], check=True, capture_output=True)
    assert corner.inner(mesher.read_part(step, tmp_path / "w")) == {}


def setup(plate, **change):
    left, right, *_ = named(plate[1])
    return Setup(**{"material": AL, "fixed": [left], "loads": [Load(right, 1000, "N", "X")], **change})


def test_a_pin_with_play_gets_smaller_elements_where_it_leans(plate, tmp_path):
    step, part, _ = plate
    hole = named(part)[2]
    t = PartTemplate(step, part, setup(plate, loads=[Load(hole, 1000, "N", "X", -1, play=0.2)]), tmp_path)
    assert t.setup.problem(part) is None
    places = np.array(t._leaned_on(1))
    d = part.face(hole).dims[0]
    assert len(places) and (places[:, 4] < 2 * np.pi * d / 2 / 24 / 3).all()  # a third of what the hole has anyway
    assert np.array(part.face(hole).center)[0] - places[:, 0] == pytest.approx(np.full(len(places), d / 2), abs=1e-2)
    assert not PartTemplate(step, part, setup(plate, loads=[Load(hole, 1000, "N", "X")]), tmp_path)._leaned_on(1)
    force, size = t.forces(t._mesh(0))
    assert force.sum(axis=0) == pytest.approx([-1000, 0, 0], abs=1e-6) and size == 1000


def test_what_is_refused(plate):
    left, right, hole, _ = named(plate[1])
    part = plate[1]
    assert setup(plate).problem(part) is None
    for change, words in [
        ({"fixed": []}, "sabitle"), ({"loads": []}, "yük"), ({"fixed": [99]}, "bu parçada yok"),
        ({"loads": [Load(left, 1, "N", "X")]}, "hem sabit"), ({"loads": [Load(right, 0, "N", "X")]}, "sıfırdan büyük"),
        ({"loads": [Load(right, float("nan"), "N", "X")]}, "sıfırdan büyük"), ({"loads": [Load(hole, 1, "N", "n")]}, "Eğri"),
        ({"loads": [Load(right, 1, "MPa", "X")]}, "dik"), ({"material": PartMaterial(68.9, 0.33)}, "GPa"),
        ({"material": PartMaterial(68900, 0.5)}, "ν"), ({"material": PartMaterial(68900, 0.3, 0)}, "Akma"),
        ({"loads": [Load(right, 1, "N", "X", play=0.1)]}, "yalnızca bir deliğe"), ({"loads": [Load(hole, 1, "N", "X", play=9)]}, "çapının"),
        ({"loads": [Load(hole, 1, "N", "X", play=-0.1)]}, "çapının"), ({"loads": [Load(hole, 1, "MPa", "n", play=0.1)]}, "yalnızca bir deliğe"),
    ]:
        assert words in setup(plate, **change).problem(part), change
    assert Setup.from_json(setup(plate).to_json()) == setup(plate)


class Made(PartTemplate):
    """Without ANSYS: the stress is highest at the hole and grows as `series` says."""
    series = [100.0, 130.0, 131.0]
    lost = 0.0

    def _ansys(self, m, mesh, force):
        r = np.hypot(mesh.xyz[:, 0], mesh.xyz[:, 1])
        self.solved = getattr(self, "solved", 0) + 1
        self.sizes = [*getattr(self, "sizes", []), len(mesh.xyz)]
        vm = self.series[min(self.solved, len(self.series)) - 1] * r.min() / r
        vm[np.setdiff1d(np.arange(len(r)), mesh.tets[:, :4])] = 0  # as ANSYS does for midside nodes
        return vm, mesh.xyz * 1e-3, -force.sum(axis=0) * (1 - self.lost)


class Off:
    directory = "."
    exit = staticmethod(lambda: None)


def run(plate, tmp_path, cls=Made, **kw):
    t = cls(plate[0], plate[1], setup(plate), tmp_path / "w", **kw)
    results, folder = runner.run_study(t, [{"E": 68900.0, "nu": 0.33}], mapdl_factory=Off, out_root=tmp_path / "runs")
    return t, results[0], folder


def test_runs_until_the_watched_stress_settles(plate, tmp_path):
    t, r, folder = run(plate, tmp_path)
    assert r.status == "tamam" and r.outputs["s_watch"] == 131.0 and [m["value"] for m in r.mesh] == [100.0, 130.0, 131.0]
    assert t.sizes == sorted(t.sizes) and t.sizes[-1] < 8 * t.sizes[0]  # finer mostly where it matters: at three places round this hole
    assert r.scene == "case_001_scene.json" and (folder / r.scene).exists() and folder.name.endswith("_part")
    assert not r.can_refine and r.outputs["s_edge"] < 20


@pytest.mark.parametrize("second, places", [(90, 2), (70, 1)])
def test_the_next_mesh_is_finer_at_every_place_near_the_highest_stress(plate, tmp_path, second, places):
    t, mesh = PartTemplate(plate[0], plate[1], setup(plate), tmp_path / "w"), plate[2]
    corners, held = np.unique(mesh.tets[:, :4]), np.unique(np.concatenate([mesh.faces[i].ravel() for i in t.setup.fixed]))
    away = np.linalg.norm(mesh.xyz[corners][:, None] - mesh.xyz[held][None], axis=2).min(axis=1)
    a = corners[away > 0.1 * t.part.diagonal][0]
    b = corners[np.argmax(np.where(away > 0.1 * t.part.diagonal, np.linalg.norm(mesh.xyz[corners] - mesh.xyz[a], axis=1), 0))]
    bump = lambda at: np.exp(-(np.linalg.norm(mesh.xyz - mesh.xyz[at], axis=1) / 8) ** 2)  # noqa: E731
    out = t.outputs(mesh, 0, 100 * bump(a) + second * bump(b), np.zeros((len(mesh.xyz), 3)), [0, 0, -10], np.array([0, 0, 10.0]), 10)
    assert out["s_watch"] == pytest.approx(100, rel=0.01) and [q[0] for q in t._balls] == [1] * places
    assert t._balls[-1][1:4] == tuple(mesh.xyz[a])  # the highest one comes last
    assert places == 1 or t._balls[0][1:4] == tuple(mesh.xyz[b])


def test_a_small_detail_beside_the_highest_stress_gets_its_own_finer_mesh(plate, tmp_path):
    t = PartTemplate(plate[0], plate[1], setup(plate), tmp_path / "w")

    def tet(x, long):  # four corners, the first at x
        return np.array([[x, 0, 0], [x + long, 0, 0], [x, long, 0], [x, 0, long]], float)

    for long, places in ((1.0, 2), (4.0, 1)):  # 10 mm away: 1 mm elements stay too coarse in a mesh of 2 mm, 4 mm ones do not
        at = np.concatenate([tet(0, 4.0), tet(10, long)])
        own = SimpleNamespace(cells=np.arange(8).reshape(2, 4), of=np.ones(8, int))
        got = t._finer_at(own, np.arange(8), at, np.array([100.0, 1, 1, 1, 90, 1, 1, 1]), np.ones(8, bool), 0, 0, 100.0)
        assert len(got) == places and got[-1] == (0, 0, 0, 16, 2) and (places == 1 or got[0][:1] + got[0][3:] == (10, 4, 0.5))


def test_the_stress_right_at_the_border_beside_a_fixed_face_counts():
    off = np.array([1.0, 3.0, 5.0, 8.0, 0.0])  # from the fixed face; up to 4 counts as beside it
    at = np.column_stack([off, off * 0, off * 0])
    a, b, w = tpl.at_border(np.array([[0, 1, 2, 3], [4, 1, 2, 3]]), at, off, 4.0, lambda p: p[:, 0])
    assert sorted(zip(a.tolist(), b.tolist())) == [(0, 2), (0, 3), (1, 2), (1, 3), (4, 2), (4, 3)]
    assert sorted(w.tolist()) == pytest.approx([0.2, 3 / 7, 0.5, 0.5, 0.75, 0.8], abs=1e-3)
    at = np.array([[0.6, 0, 0], [0.6, 1.6, 0], [9, 0, 0], [0, 9, 0]], float)  # an edge that runs beside the fixed point (0, 0, 0)
    a, b, w = tpl.at_border(np.array([[0, 1, 2, 3]]), at, np.linalg.norm(at, axis=1), 1.0, lambda p: np.linalg.norm(p, axis=1))
    assert w[(a == 0) & (b == 1)] == pytest.approx(0.5, abs=1e-3)


def test_the_stress_at_the_border_is_not_read_too_low(plate, tmp_path):
    t = PartTemplate(plate[0], plate[1], setup(plate), tmp_path / "w")
    said, next_, reach = [], [], tpl.AWAY * t.part.diagonal
    for size in (reach, reach / 2.5):
        mesh = mesh_part(plate[0], tmp_path / f"m{size:.2f}", size, 24)
        held = np.unique(np.concatenate([mesh.faces[i].ravel() for i in t.setup.fixed]))
        off = np.linalg.norm(mesh.xyz[:, None] - mesh.xyz[held][None], axis=2).min(axis=1)
        vm = 100 * np.exp(-off / reach)  # falls steeply from the fixed face on
        said.append(t.outputs(mesh, 0, vm, np.zeros((len(mesh.xyz), 3)), [0, 0, -10], np.array([0, 0, 10.0]), 10)["s_watch"])
        next_.append([b[1:] for b in t._balls])
    coarse, fine = (v / (100 / np.e) for v in said)  # a straight line over a curve that falls: a little high on a coarse mesh
    assert 1 <= coarse < 1.12 and 0.99 < fine < 1.03 and fine < coarse
    tight = [[b for b in q if b[3:] == pytest.approx((2 * reach, reach / 4))] for q in next_]
    assert [len(q) for q in tight] == [1, 1]  # elements too long for the way there become small enough at once, not half as long
    x = np.array(tight[0][0][:3])
    assert np.linalg.norm(mesh.xyz[held] - x, axis=1).min() == pytest.approx(reach, rel=0.1) and next_[0][-1] is not tight[0][0]  # right at the border; the highest place still comes last


def test_a_false_peak_at_the_border_does_not_hide_a_real_one(plate, tmp_path):
    t, reach = PartTemplate(plate[0], plate[1], setup(plate), tmp_path / "w"), tpl.AWAY * plate[1].diagonal
    mesh = mesh_part(plate[0], tmp_path / "m", 1.4 * reach, 24)
    held = np.unique(np.concatenate([mesh.faces[i].ravel() for i in t.setup.fixed]))
    off = np.linalg.norm(mesh.xyz[:, None] - mesh.xyz[held][None], axis=2).min(axis=1)
    y = mesh.xyz[:, 1] - mesh.xyz[:, 1].min()
    low = y < np.ptp(y) / 2
    vm = np.where(low, np.where(off < 0.01 * reach, 5000.0, 1.0), 100 * np.exp(-off / reach))  # a peak on the fixed face itself, and far from it a stress that falls steeply
    said = t.outputs(mesh, 0, vm, np.zeros((len(mesh.xyz), 3)), [0, 0, -10], np.array([0, 0, 10.0]), 10)["s_watch"]
    assert said == pytest.approx(100 / np.e, rel=0.25)
    tight = [b[1:4] for b in t._balls if b[4:] == pytest.approx((2 * reach, reach / 4))]
    assert sorted(q[1] - mesh.xyz[:, 1].min() < np.ptp(y) / 2 for q in tight) == [False, True]  # both places get small elements


@pytest.mark.parametrize("on, long, body, sy, more", [
    (95, 4, 0, (0, 0), 1), (70, 4, 0, (0, 0), 0),  # near the highest stress of 100, or not
    (95, 1.4, 0, (0, 0), 0),  # the elements are small enough for the 4 mm to the face
    (48, 4, 1, (200, 100), 1), (30, 4, 1, (200, 100), 0),  # another body: as near to its own yield, or not
    (95, 4, 1, (0, 0), 1), (70, 4, 1, (0, 0), 0),  # without any yield the stresses themselves are compared, as in `weakest`
    (95, 4, 1, (200, 0), 0)])  # one without a yield beside one with it is not compared
def test_the_mesh_is_fine_enough_at_once_where_the_border_is_stressed_most(plate, tmp_path, on, long, body, sy, more):
    t = PartTemplate(plate[0], plate[1], setup(plate), tmp_path / "w")
    t.setup = SimpleNamespace(of=lambda b: SimpleNamespace(sy=sy[b - 1]))
    at = np.array([[0, 0, 0], [4, 0, 0], [0, 4, 0], [0, 0, 4], [50, 0, 0], [54, 0, 0], [50, 4, 0], [50, 0, 4]], float)
    own = SimpleNamespace(cells=np.array([[0, 1, 2, 3], [4, 5, 6, 7]]), of=np.repeat([1, 2], 4))
    got = t._finer_at(own, np.arange(8), at, np.array([100.0, 1, 1, 1, 1, 1, 1, 1]), np.ones(8, bool), 0, 0, 100.0, [(on, np.array([9.0, 0, 0]), 4.0, long, body)])
    assert got[-1] == (0, 0, 0, 16, 2) and got[:-1] == [(9, 0, 0, 8, 1)] * more


def test_stops_before_a_mesh_that_is_too_big(plate, tmp_path, monkeypatch):
    first = len(PartTemplate(plate[0], plate[1], setup(plate), tmp_path / "w")._mesh(0).xyz)
    monkeypatch.setattr(tpl, "MAX_NODES", first + 10)
    t, r, _ = run(plate, tmp_path)
    assert r.status == "tamam" and len(r.mesh) == 1 and r.flags == ["ağ yetersiz"] and not r.can_refine
    monkeypatch.setattr(tpl, "MAX_NODES", 100)
    _, r, _ = run(plate, tmp_path)
    assert r.status == "geçersiz" and "çok ayrıntılı" in r.message


def test_no_result_when_the_forces_do_not_balance(plate, tmp_path):
    class Lost(Made):
        lost = 0.002
    _, r, _ = run(plate, tmp_path, Lost)
    assert r.status == "hata" and r.message.startswith("Tepki kuvvetleri")


def test_model_text(plate):
    left, *_ = named(plate[1])
    mesh = plate[2]
    f = np.zeros((len(mesh.xyz), 3))
    f[4, 2] = -12.5
    lines = model_text(mesh, 68900, 0.33, [left], f).splitlines()
    at = lines.index("(3i9,6e21.13e3)") + 1
    assert [float(lines[at + 6][27 + 21 * i:48 + 21 * i]) for i in range(3)] == pytest.approx(mesh.xyz[6].tolist(), abs=1e-12)
    assert lines[at][27:48].count("E") == 1 and len(lines[at]) == 90 and "F,5,FZ,-12.5" in lines
    assert sum(q.startswith("D,") for q in lines) == len(np.unique(mesh.faces[left]))


def test_own_weight(plate):
    _, part, mesh = plate
    f, size = weight_forces(mesh.xyz, mesh.tets, 7.85, Weight("Y", 1))
    want = part.volume * 7.85e-6 * 9.80665  # kg × m/s²
    assert size == pytest.approx(want, rel=1e-4) and f.sum(axis=0) == pytest.approx([0, size, 0], rel=1e-9)
    moment = (mesh.xyz * f[:, 1:2]).sum(axis=0) / size  # it acts at the centre of mass: here the middle of the plate
    b = np.array([mesh.xyz.min(axis=0), mesh.xyz.max(axis=0)]).mean(axis=0)
    assert moment == pytest.approx(b, abs=1e-3)


def test_own_weight_of_one_straight_element():
    c = np.array([[0, 0, 0], [6, 0, 0], [0, 6, 0], [0, 0, 6]], float)
    mids = [(c[a] + c[b]) / 2 for a, b in ((0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3))]
    f, size = weight_forces(np.array([*c, *mids]), np.arange(10)[None], 1.0, Weight())
    assert -f[:, 2] / size == pytest.approx([-0.05] * 4 + [0.2] * 6)  # the textbook shares


def test_weight_in_the_setup(plate, tmp_path):
    alone = setup(plate, loads=[], weight=Weight())
    assert alone.problem(plate[1]) is None and Setup.from_json(alone.to_json()) == alone
    assert "yoğunluğunu" in setup(plate, material=PartMaterial(68900, 0.33), weight=Weight()).problem(plate[1])
    old = setup(plate).to_json()
    del old["weight"]  # a run from before it could be chosen
    assert Setup.from_json(old) == setup(plate)
    one, both = (PartTemplate(plate[0], plate[1], s, tmp_path).forces(plate[2]) for s in (setup(plate), setup(plate, weight=Weight("Z", -1))))
    assert both[0].sum(axis=0) - one[0].sum(axis=0) == pytest.approx([0, 0, one[1] - both[1]])
