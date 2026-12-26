import numpy as np
import pytest
from parts import make

from simlink.part import mesher
from simlink.part.mesher import PartError, Stopped, mesh_part, read_part


@pytest.fixture(scope="module")
def files(tmp_path_factory):
    folder, made = tmp_path_factory.mktemp("step"), {}

    def get(name):
        if name not in made:
            made[name] = make(name, folder / f"{name}.step")
        return made[name]
    return get


@pytest.fixture(scope="module")
def bracket(files, tmp_path_factory):
    return read_part(files("bracket"), tmp_path_factory.mktemp("read"))


def kinds(part):
    return sorted((f.kind, *(round(d, 2) for d in f.dims)) for f in part.faces)


def test_reads_size_volume_and_faces(bracket):
    assert bracket.size == pytest.approx([70, 50, 70], abs=1e-3)
    hole = np.pi * 8 * (2 * 4.5 ** 2 + 6 ** 2)
    assert bracket.volume == pytest.approx(50 * (8 * 70 + 62 * 8) + 50 * 36 * (1 - np.pi / 4) - hole, rel=1e-6)
    got = kinds(bracket)
    assert got.count(("hole", 9.0)) == 2 and got.count(("hole", 12.0)) == 1 and got.count(("inner", 6.0)) == 1
    assert ("plane", 70.0, 50.0) in got and ("plane", 50.0, 8.0) in got


def test_drawn_triangles_face_out(bracket):
    p = bracket.points[bracket.tris]
    volume = np.einsum("ij,ij->", p[:, 0], np.cross(p[:, 1], p[:, 2])) / 6
    assert volume == pytest.approx(bracket.volume, rel=5e-3)
    back = next(f for f in bracket.faces if f.kind == "plane" and f.normal[0] < -0.99)
    assert back.center[0] == pytest.approx(0, abs=1e-6)
    assert set(bracket.tri_face) == {f.id for f in bracket.faces}


def test_other_units_become_mm(files, tmp_path):
    assert read_part(files("cm"), tmp_path).size == pytest.approx([20, 10, 10], rel=1e-4)


def test_split_hole_is_one_face(files, tmp_path):
    part = read_part(files("split"), tmp_path)
    holes = [f for f in part.faces if f.kind == "hole"]
    assert len(holes) == 1 and len(holes[0].tags) == 2 and holes[0].area == pytest.approx(np.pi * 10 * 10, rel=1e-4)
    mesh = mesh_part(files("split"), tmp_path, 6, 16)
    assert area(mesh, holes[0].id) == pytest.approx(holes[0].area, rel=0.02)


@pytest.mark.parametrize("name, wide", [("slanted", 10), ("crossed", 14)])
def test_a_hole_that_is_not_equally_long_all_round_is_a_hole(files, tmp_path, name, wide):
    got = kinds(read_part(files(name), tmp_path))
    assert ("hole", wide) in got and not [k for k in got if k[0] in ("inner", "outer")]


def test_the_angle_a_round_face_covers(files, tmp_path):
    def arc(a, b, n=24):
        t = np.linspace(a, b, n + 1)
        p = np.c_[5 * np.cos(t), 5 * np.sin(t), 0 * t]
        up = [0, 0, 3]
        return np.concatenate([np.stack([p[:-1], p[1:], p[1:] + up], 1), np.stack([p[:-1], p[1:] + up, p[:-1] + up], 1)])
    z = np.array([0.0, 0, 1])
    for a, b in ((0, 1), (-1, 2.5), (3, 9.2), (0.3, 0.3 + 2 * np.pi)):
        assert mesher._around(arc(a, b), z) == pytest.approx(b - a, abs=1e-6)
    assert mesher._around(np.concatenate([arc(0, 1), arc(2, 3), arc(0.5, 1.2)]), z) == pytest.approx(2.2, abs=1e-6)


@pytest.mark.parametrize("name, words", [("surface", "katı gövde yok")])
def test_refused_files(files, tmp_path, name, words):
    with pytest.raises(PartError, match=words):
        read_part(files(name), tmp_path)


def test_not_a_step_file(tmp_path):
    for i, text in enumerate(("hello", "ISO-10303-21;\nHEADER;\nbroken", "")):
        f = tmp_path / f"{i}.step"
        f.write_text(text)
        with pytest.raises(PartError, match="okunamadı"):
            read_part(f, tmp_path / "w")


def test_too_big_and_no_gmsh(files, tmp_path, monkeypatch):
    monkeypatch.setattr(mesher, "available", lambda: False)
    with pytest.raises(PartError, match="Gmsh"):
        read_part(files("beam"), tmp_path)
    monkeypatch.setattr(mesher, "MAX_BYTES", 100)
    with pytest.raises(PartError, match="büyük"):
        read_part(files("beam"), tmp_path)


def area(mesh, i):
    p = mesh.xyz[mesh.faces[i][:, :3]]
    return np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1).sum() / 2


def test_mesh_is_right_side_out(files, bracket, tmp_path):
    mesh = mesh_part(files("bracket"), tmp_path, 5, 24)
    a, b, c, d = (mesh.xyz[mesh.tets[:, k]] for k in range(4))
    v = np.einsum("ij,ij->i", np.cross(b - a, c - a), d - a) / 6
    assert v.min() > 0 and v.sum() == pytest.approx(bracket.volume, rel=5e-3)
    # ANSYS's order: the midsides of IJ JK KI IL JL KL
    for m, (i, j) in enumerate(((0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3)), start=4):
        middle = (mesh.xyz[mesh.tets[:, i]] + mesh.xyz[mesh.tets[:, j]]) / 2
        assert np.linalg.norm(mesh.xyz[mesh.tets[:, m]] - middle, axis=1).max() < 0.6
    assert set(mesh.faces) == {f.id for f in bracket.faces}
    total = np.zeros(3)
    for f in bracket.faces:
        assert area(mesh, f.id) == pytest.approx(f.area, rel=0.02)
        p = mesh.xyz[mesh.faces[f.id][:, :3]]
        n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]).sum(axis=0) / 2
        total += n
        if f.normal:
            assert n / np.linalg.norm(n) == pytest.approx(f.normal, abs=1e-6)
    assert np.abs(total).max() < 1e-6


def test_a_ball_makes_elements_smaller_there(files, tmp_path):
    def nodes_near(mesh):
        return (np.linalg.norm(mesh.xyz - [100, 5, 20], axis=1) < 5).sum()
    plain, fine = mesh_part(files("beam"), tmp_path, 8, 12), mesh_part(files("beam"), tmp_path, 8, 12, [(100, 5, 20, 5, 1.5)])
    assert nodes_near(fine) > 8 * nodes_near(plain) and len(fine.xyz) < 12 * len(plain.xyz)


def test_stop_ends_gmsh(files, tmp_path):
    with pytest.raises(Stopped):
        mesh_part(files("bracket"), tmp_path, 1, 40, stop=lambda: True)


def test_too_slow(files, tmp_path, monkeypatch):
    monkeypatch.setattr(mesher, "MESH_SECONDS", 0)
    with pytest.raises(PartError, match="karmaşık"):
        mesh_part(files("bracket"), tmp_path, 1, 40)


def test_size_of_a_free_form_part(tmp_path):
    part = read_part(make("egg", tmp_path / "egg.step"), tmp_path)
    assert part.size == pytest.approx([40, 20, 20], rel=0.01)
    assert part.low == pytest.approx([-20, -10, -10], rel=0.01)
