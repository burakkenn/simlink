"""Several parts in one STEP file: read, meshed, glued or free to part, and what is said about them. Gmsh is real, ANSYS is not."""
import numpy as np
import pytest
from parts import make

from simlink.part import assembly
from simlink.part.loads import Load, Weight, weight_of
from simlink.part.mesher import PartError, mesh_part, read_part
from simlink.part.template import PartMaterial, PartTemplate, Setup, model_text
from simlink.part.verdict import assembly_summary
from webapi.fake import FakePart

STEEL, ALU = PartMaterial(210000, 0.3, 235, 7.85, "S235 çeliği"), PartMaterial(70000, 0.33, 275, 2.7)


@pytest.fixture(scope="module")
def files(tmp_path_factory):
    d, made = tmp_path_factory.mktemp("step"), {}

    def get(name):
        if name not in made:
            made[name] = make(name, d / f"{name}.step")
        return made[name]
    return get


@pytest.fixture(scope="module")
def joint(files, tmp_path_factory):
    d = tmp_path_factory.mktemp("joint")
    return read_part(files("joint"), d), mesh_part(files("joint"), d, 12, 12)


def test_reads_parts_names_and_joints(joint):
    part, _ = joint
    assert [b.name for b in part.bodies] == ["Taban", "Braket", "Cıvata 1", "Somun", "Cıvata 2", "Somun"]
    assert [b.same for b in part.bodies] == [1, 2, 3, 4, 3, 4]
    assert {(p.a, p.b) for p in part.pairs} == {(1, 2), (1, 4), (1, 6), (2, 3), (2, 5), (3, 4), (5, 6)}
    assert next(p.area for p in part.pairs if (p.a, p.b) == (1, 2)) == pytest.approx(70 * 50 - 2 * np.pi * 4.5 ** 2, rel=1e-6)
    assert part.volume == pytest.approx(sum(b.volume for b in part.bodies)) and part.size == pytest.approx([120, 80, 34.3 + 56.7], rel=1e-3)
    assert not part.lapped and {f.body for f in part.faces} == {1, 2, 3, 4, 5, 6}
    rows = assembly.groups([b.__dict__ for b in part.bodies])
    assert [(r["name"], r["ids"]) for r in rows] == [("Taban", [1]), ("Braket", [2]), ("Cıvata", [3, 5]), ("Somun", [4, 6])]


def test_mesh_belongs_to_the_faces_that_were_read(joint):
    part, mesh = joint
    x = mesh.xyz[mesh.tets[:, :4]]
    size = np.abs(np.linalg.det(x[:, 1:] - x[:, :1])) / 6
    for b in part.bodies:
        assert size[mesh.of == b.id].sum() == pytest.approx(b.volume, rel=0.04)
    for f in part.faces:
        p = mesh.xyz[mesh.faces[f.id][:, :3]]
        a = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1) / 2
        assert a.sum() == pytest.approx(f.area, rel=0.06), f
        assert np.einsum("i,ij->j", a, p.mean(axis=1)) / a.sum() == pytest.approx(f.center, abs=0.6), f


@pytest.mark.parametrize("loose", [[], [[1, 2]]])
def test_only_glued_faces_hold_together(joint, loose):
    part, mesh = joint
    split = assembly.separate(mesh, part, loose)
    shared = {}
    for b in part.bodies:
        for k in np.unique(split.tets[split.of == b.id]):
            shared.setdefault(k, set()).add(b.id)
    pairs = {(a, b) for s in shared.values() for a in s for b in s if a < b}
    assert ((1, 2) in pairs) == (not loose) and (3, 4) in pairs
    assert np.allclose(split.xyz[split.tets], mesh.xyz[mesh.tets])
    assert len(split.touching) == len(loose)
    for one, other in split.touching:
        assert not set(one.ravel()) & set(other.ravel())
        for tris, up in ((one, 1), (other, -1)):  # the base looks up, the bracket down
            p = split.xyz[tris[:, :3]]
            assert (np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])[:, 2] * up > 0).all()


def test_a_line_is_no_joint(files, tmp_path):
    part = read_part(files("line"), tmp_path)
    assert part.pairs == []
    split = assembly.separate(mesh_part(files("line"), tmp_path, 6, 12), part, [])
    assert not set(split.tets[split.of == 1].ravel()) & set(split.tets[split.of == 2].ravel())
    assert [b.id for b in part.bodies if b.id in assembly.floating(part, [1], [])] == [2]


def test_what_two_parts_claim_goes_to_the_smaller(files, tmp_path):
    part = read_part(files("lap"), tmp_path)
    assert part.lapped and part.bodies[1].volume == pytest.approx(np.pi * 9 * 20, rel=1e-6)
    assert part.volume == pytest.approx(4000 + np.pi * 9 * 18, rel=1e-6)
    assert mesh_part(files("lap"), tmp_path, 5, 12).seams.keys() == {(1, 2)}


def test_every_part_is_in_a_row(files, tmp_path):
    bodies = read_part(files("alike"), tmp_path).bodies
    assert all(bodies[b.same - 1].same == b.same for b in bodies)
    assert sorted(i for g in assembly.groups([b.__dict__ for b in bodies]) for i in g["ids"]) == [1, 2, 3]


def test_a_neighbours_fixed_face_hides_nothing(files, tmp_path):
    part = read_part(files("near"), tmp_path)
    face = lambda b, axis, at: next(f.id for f in part.faces if f.body == b and f.normal and abs(f.normal[axis]) > 0.9 and abs(f.center[axis] - at) < 1e-3)  # noqa: E731
    s = Setup(STEEL, [face(1, 0, 0), face(2, 2, 5.5)], [Load(face(1, 0, 80), 10, "N", "Z")], None, [STEEL, STEEL], [])
    t = PartTemplate(files("near"), part, s, tmp_path)
    mesh = t._mesh(0)
    at = mesh.xyz[mesh.own.node]
    hot = (mesh.own.of == 1) & (np.linalg.norm(at - [80, 60, 5], axis=1) < 1e-6)
    assert hot.sum() == 1
    t.outputs(mesh, 0, np.where(hot, 300.0, 100.0), np.zeros((len(mesh.xyz), 3)), [0, 0, -10], np.array([0, 0, 10.0]), 10)
    assert t._rows[0][0]["s"] == 300


def test_too_many_parts(tmp_path):
    with pytest.raises(PartError, match="31 parça var, en fazla 30"):
        read_part(make("crowd", tmp_path / "crowd.step"), tmp_path)


def setup(part, **change):
    ends = [f.id for f in part.faces if f.body == 1 and f.normal and abs(f.normal[0]) > 0.9]
    hole = next(f.id for f in part.faces if f.body == 2 and f.kind == "hole" and abs(f.dims[0] - 12) < 0.01)
    return Setup(**{"material": ALU, "fixed": ends, "loads": [Load(hole, 2000, "N", "X", -1)], "materials": [ALU, *[STEEL] * 5], "loose": [], **change})


def test_setup_problems(joint):
    part, _ = joint
    assert setup(part).problem(part) is None and setup(part, loose=[[1, 2]]).problem(part) is None
    assert "Braket" in setup(part, loose=[[1, 2], [2, 3], [2, 5]]).problem(part)  # rests on everything, tied to nothing
    assert "uyuşmuyor" in setup(part, materials=[ALU]).problem(part)
    assert "uyuşmuyor" in setup(part, loose=[[2, 4]]).problem(part)
    light = PartMaterial(210000, 0.3)
    assert "yoğunluğunu" in setup(part, materials=[ALU, light, *[STEEL] * 4], weight=Weight()).problem(part)
    assert Setup.from_json(setup(part, loose=[[1, 2]]).to_json()) == setup(part, loose=[[1, 2]])


def test_every_part_weighs_with_its_own_density(files, joint, tmp_path):
    part, _ = joint
    t = FakePart(files("joint"), part, setup(part, loads=[], weight=Weight()), tmp_path)
    force, size = t.forces(t._mesh(0))
    want = weight_of(part.bodies[0].volume, 2.7) + weight_of(sum(b.volume for b in part.bodies[1:]), 7.85)
    assert size == pytest.approx(want, rel=0.03) and force.sum(axis=0) == pytest.approx([0, 0, -size])


def test_model_text(joint):
    part, mesh = joint
    split = assembly.separate(mesh, part, [[1, 2]])
    text = model_text(split, 1, 0.3, [1], np.zeros((len(split.xyz), 3)), [(70000, 0.33), *[(210000, 0.3)] * 5], split.touching)
    lines = text.splitlines()
    assert "MP,EX,1,70000" in lines and "MP,EX,6,210000" in lines and "MP,MU,7,0.15" in lines
    at = lines.index("(19i9)") + 1
    assert [int(lines[at + 2 * i][:9]) for i in range(len(split.tets))] == split.of.tolist()
    assert sum(x.startswith("E,") for x in lines) == 2 * len(split.touching[0][0])
    one = next(x for x in lines[lines.index("TYPE,3"):] if x.startswith("E,")).split(",")
    assert len(one) == 9 and one[3] == one[4] == one[7]


def test_each_part_is_watched_away_from_its_joints(files, joint, tmp_path):
    part, _ = joint
    t = PartTemplate(files("joint"), part, setup(part), tmp_path)
    mesh = t._mesh(0)
    at, own = mesh.xyz[mesh.own.node], mesh.own
    vm = np.where(own.of == 3, 50.0, 10.0)
    seam = np.zeros(len(at), bool)
    for b, rim in mesh.rims.items():
        seam |= (own.of == b) & (np.linalg.norm(at[:, None] - rim[None, ::3], axis=2).min(axis=1) < 1e-6)
    vm[seam] = 900.0  # at the edges of the joints
    out = t.outputs(mesh, 0, vm, np.zeros((len(mesh.xyz), 3)), [2000, 0, 0], np.array([-2000.0, 0, 0]), 2000)
    assert out["s_watch"] == 50 and out["s_edge"] == 900
    assert [r["s"] for r in t._rows[0]] == [10, 10, 50, 10, 10, 10]


def rows(*meshes):
    return [[{"s": s, "edge": e, "all_near": 0} for s, e in m] for m in meshes]


def test_verdict():
    say = lambda m, y=(275, 235): assembly_summary({"u_max": 0.1}, m, list(y), 8)  # noqa: E731
    holds = say(rows([(20, 30), (170, 180)], [(20, 30), (171, 300)]))
    assert (holds["code"], holds["body"]) == ("edge", 2) and holds["edge"] == 300
    holds = say(rows([(20, 30), (170, 180)], [(30, 40), (171, 180)]))  # the first still moves, far below its yield
    assert (holds["code"], holds["body"], holds["bodies"][0]["settled"]) == ("holds", 2, False)
    assert holds["factor"] == pytest.approx(235 / 171)
    assert say(rows([(150, 0), (170, 0)], [(200, 0), (171, 0)]))["code"] == "rough"
    over = say(rows([(20, 0), (300, 0)]), (275, None))
    assert (over["code"], over["body"], over["factor"]) == ("no_yield", 2, None)
    over = say(rows([(280, 0), (300, 0)]), (275, None))
    assert (over["code"], over["body"]) == ("over", 1)


def test_the_factor_is_that_of_the_body_nearest_to_its_yield():
    """Also where the sentence is about the edge of another one."""
    say = assembly_summary({"u_max": 0.1, "buckle": 2.0}, rows([(219, 200), (20, 120)], [(220, 200), (20, 120)]), [250, 100], 8)
    assert (say["code"], say["body"], say["by_buckle"]) == ("edge", 2, False) and say["factor"] == pytest.approx(250 / 220)


def test_the_body_that_counts_is_never_calm():
    say = lambda *m: assembly_summary({"u_max": 0.1}, rows(*m), [250, 250], 8)["code"]  # noqa: E731
    assert say([(120, 0), (10, 0)]) == "rough"  # one mesh only
    assert say([(20, 0), (10, 0)], [(50, 0), (10, 0)], [(110, 0), (10, 0)]) == "sharp"


def test_a_mesh_is_held_against_the_same_body(files, joint, tmp_path):
    part, _ = joint
    t = PartTemplate(files("joint"), part, setup(part), tmp_path)
    sy = [t.setup.of(b.id).sy for b in part.bodies]
    calm = [(0, None)] * (len(sy) - 2)
    t._rows = dict(enumerate(rows([(0.6 * sy[0], 0), (0.4 * sy[1], 0), *calm], [(0.6 * sy[0], 0), (0.61 * sy[1], 0), *calm])))
    assert t.moved_pct() == pytest.approx(52.5)
    t._rows = dict(enumerate(rows([(0.6 * sy[0], 0), (0.1 * sy[1], 0), *calm], [(0.606 * sy[0], 0), (0.2 * sy[1], 0), *calm])))
    assert t.moved_pct() == pytest.approx(1)  # the second decides nothing
    del t._rows[1]
    assert t.moved_pct() is None
