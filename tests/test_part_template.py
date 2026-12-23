import numpy as np
import pytest
from parts import make

from simlink import runner
from simlink.part import template as tpl
from simlink.part.loads import Load, nodal_forces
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


def setup(plate, **change):
    left, right, *_ = named(plate[1])
    return Setup(**{"material": AL, "fixed": [left], "loads": [Load(right, 1000, "N", "X")], **change})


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
    assert t.sizes == sorted(t.sizes) and t.sizes[-1] < 6 * t.sizes[0]  # finer mostly where it matters
    assert r.scene == "case_001_scene.json" and (folder / r.scene).exists() and folder.name.endswith("_part")
    assert not r.can_refine and r.outputs["s_edge"] < 20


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
