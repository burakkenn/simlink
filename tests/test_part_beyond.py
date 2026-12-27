import numpy as np
import pytest
from parts import make

from simlink.part import beyond
from simlink.part.beyond import COLLAPSE, STRETCH, Loading, State
from simlink.part.loads import Load
from simlink.part.mesher import read_part
from simlink.part.template import PartMaterial, PartTemplate, Setup
from webapi.fake import FakePart


@pytest.fixture(scope="module")
def beam(tmp_path_factory):
    d = tmp_path_factory.mktemp("beam")
    step = make("beam", d / "beam.step")
    return step, read_part(step, d)


def flat(part, at):
    return next(f.id for f in part.faces if f.normal and abs(f.normal[0]) > 0.99 and abs(f.center[0] - at) < 1e-3)


def template(beam, tmp_path, cls=FakePart, sy=235.0, load=500):
    step, part = beam
    return cls(step, part, Setup(PartMaterial(210000, 0.3, sy), [flat(part, 0)], [Load(flat(part, 200), load, "N", "Z", -1)]), tmp_path / "w")


class Carries(FakePart):
    """What ANSYS found is given, per mesh."""
    limits = [(np.float64(1.5), COLLAPSE), (np.float64(1.48), COLLAPSE)]  # as ANSYS's numbers come
    shift, calls = 1.0, 0

    def plastic(self, m, mesh, force, curve, strain, watched, u0, end, tell):
        self.asked = curve, strain
        limit, by = self.limits[self.calls]
        n, k = len(mesh.xyz), self.shift if self.calls else 1.0
        self.calls += 1
        self.ends = [*getattr(self, "ends", []), mesh.xyz[end]]
        s = State(min(1.0, limit or 1), np.ones((n, 3)) * k, np.full(n, 200.0), np.full(n, 1e-3))
        return Loading([s], State(0.0, np.ones((n, 3)) * 0.1 * k, s.vm, s.ep), limit, True, by)


def test_carried_let_go_and_kept(beam, tmp_path):
    t = template(beam, tmp_path, Carries)
    out = beyond.solve(t, None, tmp_path, None)
    assert (out["code"], out["limit"], out["limit_by"], out["top"], out["settled"], out["curve"]) == ("yields", 1.48, COLLAPSE, 100, True, False)
    assert out["yielded_pct"] == pytest.approx(100) and out["u_left"] == pytest.approx(0.1 * 3 ** 0.5)
    assert beyond.read(tmp_path) == out and (tmp_path / beyond.SCENE).exists()
    assert t.asked == (None, beyond.STRAIN)


def test_the_finer_mesh_may_say_no(beam, tmp_path):
    class No(Carries):
        limits = [(1.02, COLLAPSE), (0.97, STRETCH)]
    out = beyond.solve(template(beam, tmp_path, No), None, tmp_path, None)
    assert (out["code"], out["limit"], out["limit_by"], out["u_left"]) == ("breaks", 0.97, STRETCH, None)


def test_the_lower_of_the_two_meshes_counts(beam, tmp_path):
    def said(*limits):
        t = template(beam, tmp_path, type("L", (Carries,), {"limits": list(limits)}))
        out = beyond.solve(t, None, tmp_path, None)
        assert np.linalg.norm(t.ends[0] - t.ends[1]) < 5  # both follow the same end of the beam
        return out["limit"], out["limit_by"], out["settled"]
    assert said((1.11, COLLAPSE), (1.05, COLLAPSE)) == (1.05, COLLAPSE, False)
    assert said((1.40, COLLAPSE), (1.42, COLLAPSE)) == (1.40, COLLAPSE, True)
    assert said((1.40, COLLAPSE), (1.2, None)) == (1.40, COLLAPSE, False)  # the search ended before it gave way
    assert said((0.95, COLLAPSE), (0.80, COLLAPSE)) == (0.80, COLLAPSE, False)  # also when the first already says no
    assert said((None, None), (3.9, STRETCH)) == (3.9, STRETCH, False)
    assert said((None, None), (None, None)) == (None, None, True)


def test_a_mesh_that_changes_the_answer_is_not_settled(beam, tmp_path):
    class Moves(Carries):
        shift = 1.2
    assert not beyond.solve(template(beam, tmp_path, Moves), None, tmp_path, None)["settled"]


def test_a_short_curve_ends_the_search_earlier(beam, tmp_path):
    t = template(beam, tmp_path, Carries)
    assert beyond.solve(t, None, tmp_path, [[0, 235], [0.02, 300]])["strain_limit"] == 0.02
    assert t.asked == ([[0.0, 235.0], [0.02, 300.0]], 0.02)


def test_words_of_the_limit():
    assert [beyond.judge(*q) for q in ((None, 1e-3), (1.0, 1e-3), (0.99, 1e-3), (2.0, 0.0))] == ["yields", "yields", "breaks", "elastic"]


def test_frames_keep_the_whole_load():
    states = [State(k / 40, None, None, None) for k in range(1, 41)]
    kept = beyond._frames(states)
    assert len(kept) == 7 and kept[-1].share == 1 and kept[0].share == 1 / 40


def test_curve_of_the_test_itself_only():
    import pandas as pd
    from types import SimpleNamespace as N
    test = N(E=68912.3456, nu=0.33, table=pd.DataFrame({"e": [0, 0.1], "s": [276.12345, 330.0]}))
    assert beyond.curve_of(test, PartMaterial(68912.3, 0.33, 276.123)) == [[0.0, 276.12345], [0.1, 330.0]]
    assert beyond.curve_of(test, PartMaterial(68900, 0.33, 276)) is None and beyond.curve_of(None, PartMaterial(68900, 0.33, 276)) is None
    assert beyond.curve_of(test, PartMaterial(68912.3, 0.33, None)) is None


class Ansys:
    """Answers like MAPDL for a part that carries `limit` times its load: which sets there are, and what lies in them."""

    def __init__(self, n, limit):
        self.n, self.limit, self.done, self.now, self.up, self.said = n, limit, [], None, 1.0, []
        self.full = None
        self.mesh = self.post_processing = self

    def __getattr__(self, name):
        return lambda *a, **k: self.said.append((name, *a))

    n_node = property(lambda s: s.n)
    nsets = property(lambda s: len(s.done))

    def input(self, path):
        text = open(path, encoding="ascii").read().split("\n")
        forces = [float(x.split(",")[3]) for x in text if x.startswith("F,")]
        self.full = self.full or max(map(abs, forces))
        self.up = max(map(abs, forces)) / self.full

    def fdele(self, *a):
        self.up = 0.0

    def time(self, t):
        self.t = t

    def solve(self):
        last = self.done[-1][1] if self.done else 0.0
        self.ok = True
        for k in range(1, 6):
            q = last + (self.up - last) * k / 5
            if q > self.limit:
                self.ok = False
                self.done.append((self.t - 1 + k / 5, q, 999999))
                return
            self.done.append((self.t - 1 + k / 5, q, k))

    def set(self, nset):
        self.now = self.done[nset - 1]

    def get_value(self, a, b, what, item):
        if a == "NODE":
            return self.done[-1][1] / 3 ** 0.5
        return {"CNVG": self.ok, "SBST": self.now and self.now[2], "TIME": self.now and self.now[0]}[item]

    def nodal_plastic_eqv_strain(self):
        return np.full(self.n, max(0.0, self.now[1] - 0.5) / 100)

    def nodal_displacement(self, _):
        return np.full((self.n, 3), self.now[1])

    def nodal_eqv_stress(self):
        return np.full(self.n, self.now[1])


@pytest.mark.parametrize("carried,strain,limit,by,left", [(1.37, 1, 1.35, COLLAPSE, True), (0.83, 1, 0.8, COLLAPSE, False), (99, 1, None, None, True), (99, 0.0101, 1.5, STRETCH, True)])
def test_reads_the_limit_from_the_result_sets(beam, tmp_path, carried, strain, limit, by, left):
    t = template(beam, tmp_path, PartTemplate)
    mesh = FakePart(t.step, t.part, t.setup, tmp_path / "f")._mesh(0)
    m = Ansys(len(mesh.xyz), carried)
    m.n_elem = len(mesh.tets)
    out = t.plastic(m, mesh, t.forces(mesh)[0], None, strain, np.arange(5), 1.0, 3, lambda s: None)
    assert (out.limit is None) == (limit is None) and (limit is None or limit - 0.1 < out.limit <= limit + 0.02) and out.by == by and (out.left is not None) == left
    assert out.states[-1].share == pytest.approx(min(1, limit or 1), abs=0.05) and all(s.share <= 1 for s in out.states)
    assert ("eresx", "NO") in m.said and ("tbdata", 1, 235.0, 0) in m.said
    assert m.said[:2] == [("clear",), ("run", "/NERR,,99999999")]  # ANSYS closes at 10,000 warnings otherwise


@pytest.mark.parametrize("u0,by", [(1.0, STRETCH), (0.4, COLLAPSE)])
def test_far_from_elastic_is_a_collapse(beam, tmp_path, u0, by):
    t = template(beam, tmp_path, PartTemplate)
    mesh = FakePart(t.step, t.part, t.setup, tmp_path / "f")._mesh(0)
    m = Ansys(len(mesh.xyz), 99)
    m.n_elem = len(mesh.tets)
    out = t.plastic(m, mesh, t.forces(mesh)[0], None, 0.0101, np.arange(5), u0, 3, lambda s: None)
    assert out.by == by and 1.4 < out.limit < 1.52


def test_yielded_share_counts_corners():
    from types import SimpleNamespace as N
    mesh = N(xyz=np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1.0]]), tets=np.arange(4)[None])
    assert beyond.yielded(mesh, np.array([8e-5, 0, 0, 0])) == pytest.approx(25)


def test_no_number_where_ansys_gave_none(beam, tmp_path):
    t = template(beam, tmp_path, PartTemplate)
    mesh = FakePart(t.step, t.part, t.setup, tmp_path / "f")._mesh(0)

    class Holes(Ansys):
        def nodal_displacement(self, _):
            return super().nodal_displacement(_) * (np.nan if self.now[1] > 1.1 else 1)
    m = Holes(len(mesh.xyz), 99)
    m.n_elem = len(mesh.tets)
    with pytest.raises(beyond.CaseError):
        t.plastic(m, mesh, t.forces(mesh)[0], None, 1, np.arange(5), 1.0, 3, lambda s: None)


def test_a_search_that_ran_out_of_steps_is_no_collapse(beam, tmp_path, monkeypatch):
    monkeypatch.setattr(beyond, "STEPS", 6)
    t = template(beam, tmp_path, PartTemplate)
    mesh = FakePart(t.step, t.part, t.setup, tmp_path / "f")._mesh(0)
    m = Ansys(len(mesh.xyz), 99)
    m.n_elem = len(mesh.tets)
    out = t.plastic(m, mesh, t.forces(mesh)[0], None, 1, np.arange(5), 1.0, 3, lambda s: None)
    assert out.by is None and 1 < out.limit < 4
