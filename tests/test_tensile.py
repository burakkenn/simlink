from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from simlink.materials import COLS, Material, material_from_test
from simlink.references import elastic_force
from simlink.runner import run_study
from simlink.templates.base import ConvergenceError
from simlink.templates.tensile import compare_to_test, make_tensile

SAMPLE = Path(__file__).resolve().parents[1] / "samples" / "ornek_celik.csv"


def _mat(eng=True):
    e = np.linspace(0, 0.2, 201)
    s = np.minimum(200000 * e, 300 + 1000 * e)
    s = np.where(e > 0.15, s - 4000 * (e - 0.15) ** 2, s)
    table = pd.DataFrame([[0.0, 300.0], [0.05, 360.0], [0.2, 450.0]], columns=COLS)
    return Material(200000.0, 0.3, table, e if eng else None, s if eng else None, "test")


TPL = make_tensile(_mat())
BASE = {p.name: p.default for p in TPL.params}


def test_params():
    assert BASE == {"D": 12.5, "L0": 50, "Lc": 60, "R": 10, "Dg": 20, "defect": 0.001}
    assert TPL.main_output == "F_max" and TPL.tolerance == 0.02 and TPL.key == "tensile"
    assert TPL.reference_output == "F_elastic"


def test_validate():
    assert TPL.validate(BASE) is None
    assert TPL.validate({**BASE, "Lc": 40}) is not None
    assert TPL.validate({**BASE, "Dg": 12.5}) is not None
    assert TPL.validate({**BASE, "defect": 0.2}) is not None


def test_reference_is_elastic_force_at_half_yield():
    A0 = np.pi * 12.5 ** 2 / 4
    dl = 0.5 * 300 / 200000 * 50
    assert TPL.reference(BASE) == pytest.approx(elastic_force(200000, A0, dl, 50))


def test_compare_to_test():
    m = _mat()
    same = list(zip(m.eng_strain, m.eng_stress))
    r = compare_to_test(same, m)
    assert r["max_diff_pct"] == pytest.approx(0, abs=1e-9) and r["uts_diff_pct"] == pytest.approx(0, abs=1e-9)
    r = compare_to_test([(a, 1.05 * b) for a, b in same], m)
    assert r["max_diff_pct"] == pytest.approx(5.0) and r["uts_diff_pct"] == pytest.approx(5.0)
    assert compare_to_test(same, _mat(eng=False)) == {}


def test_explanation():
    for w in ("eksenel simetri", "büyük şekil değiştirme", "yer değiştirme kontrollü"):
        assert w in TPL.explanation_md


def test_runner_keeps_partial_curve(tmp_path):
    class Diverging:
        def __getattr__(self, name):
            return getattr(TPL, name)

        def solve(self, mapdl, p, level):
            raise ConvergenceError("yakınsamadı", {"F_max": 1.0, "curve": [(0, 0), (0.1, 1.0)]})

    class M:
        def exit(self):
            pass

    res, folder = run_study(Diverging(), [BASE], mapdl_factory=M, out_root=tmp_path)
    assert res[0].status == "yakınsamadı" and res[0].outputs["curve"][-1] == (0.1, 1.0)


@pytest.mark.mapdl
def test_tensile_matches_materialfit():
    from simlink.session import start_mapdl
    mat = material_from_test(SAMPLE, "force_extension", "Uzama (mm)", "Kuvvet (N)", nu=0.3, A0=78.5, L0=50)
    tpl = make_tensile(mat)
    p = {**{q.name: q.default for q in tpl.params}, "D": 10.0}  # A0 = 78.5 mm² like the test
    m = start_mapdl()
    try:
        out = tpl.solve(m, p, 0)
    finally:
        m.exit()
    assert out["max_diff_pct"] < 2.0, out
    assert abs(out["F_elastic"] - tpl.reference(p)) / tpl.reference(p) < 0.02
    F = np.array(out["curve"])[:, 1]
    assert F[-1] < 0.99 * F.max()  # ran past the force peak


def test_validate_gauge_shorter_than_parallel_length():
    assert "ince bölge" in TPL.validate({**BASE, "Lc": 50})
    assert TPL.validate({**BASE, "Lc": 51}) is not None  # sliver: < D/6 = 2.08 mm
    assert TPL.validate({**BASE, "Lc": 53}) is None


def test_extra_inputs_has_material():
    ex = TPL.extra_inputs()["material"]
    assert ex["E"] == 200000 and ex["nu"] == 0.3 and len(ex["table"]) == 3


def test_picture_set_is_last_kept_point():
    from simlink.templates.tensile import picture_set_for
    sets = [None, 1, 2, 4, 5]  # curve point -> result set (point 0 is the unloaded start)
    assert picture_set_for(sets, 4) == 4
    assert picture_set_for(sets, 5) == 5
    assert picture_set_for(sets, 1) == 5  # nothing loaded kept: show the last set


@pytest.mark.mapdl
def test_tensile_pictures(tmp_path):
    from simlink.session import start_mapdl
    mat = material_from_test(SAMPLE, "force_extension", "Uzama (mm)", "Kuvvet (N)", nu=0.3, A0=78.5, L0=50)
    tpl = make_tensile(mat)
    p = {**{q.name: q.default for q in tpl.params}, "D": 10.0}
    m = start_mapdl()
    try:
        tpl.solve(m, p, 1)
        got = tpl.save_pictures(m, p, tmp_path, 2)
    finally:
        m.exit()
    assert set(got) == {"vonmises", "plastic", "deform"}
    assert got["plastic"] == "case_002_plastic.png"
    for name in got.values():
        assert (tmp_path / name).stat().st_size > 10_000


def test_run_to_trims_at_target():
    tpl = make_tensile(_mat(), run_to=0.2)
    p = dict(BASE)
    curve = [(e * p["L0"], 1000 * (1 - (e - 0.15) ** 2)) for e in np.linspace(0, 0.3, 61)]
    out, reached = tpl._outputs(p, curve)
    last = out["curve"][-1][0] / p["L0"]
    assert reached and 1.05 * 0.2 <= last < 1.05 * 0.2 + 0.006  # not cut at the 98 % drop
    out, reached = tpl._outputs(p, curve[:30])  # stops at 0.145: short of the target
    assert not reached


def test_run_to_pulls_far_enough():
    tpl, plain = make_tensile(_mat(), run_to=0.5), make_tensile(_mat())
    hc = BASE["Lc"] / 2
    u1, _, u2 = tpl._steps(BASE, hc, 0)
    assert u2 >= 1.05 * 0.5 * hc + u1 and u2 > plain._steps(BASE, hc, 0)[2]


def test_fake_run_to_reaches_target():
    from simlink import calibrate as cal
    from webapi.fake import FakeSolve
    m = material_from_test(SAMPLE, "force_extension", "Uzama (mm)", "Kuvvet (N)", nu=0.3, A0=78.5, L0=50)
    te, _ = cal.target_range(m)
    p = {**BASE, "D": 10.0}
    scores = {}
    for w in np.linspace(0, 1, 21):
        fs = FakeSolve(make_tensile(cal.with_table(m, cal.tail_table(m, w), ""), run_to=float(te[-1])))
        out = fs.solve(None, p, 2)  # the mesh the fake settles on (level 0 is 3 % stiff)
        assert out["eng_curve"][-1][0] >= te[-1]
        scores[w] = cal.mismatch_pct(out["eng_curve"], cal.target_range(m))
    best = min(scores, key=scores.get)
    assert scores[best] < 0.5 < min(scores[0.0], scores[1.0]) and 0 < best < 1  # one knob setting fits the fake


@pytest.mark.mapdl
def test_run_to_real():
    from simlink import calibrate as cal
    from simlink.session import start_mapdl
    mat = material_from_test(SAMPLE, "force_extension", "Uzama (mm)", "Kuvvet (N)", nu=0.3, A0=78.5, L0=50)
    te, _ = cal.target_range(mat)
    tpl = make_tensile(mat, run_to=float(te[-1]))
    p = {**{q.name: q.default for q in tpl.params}, "D": 10.0}
    m = start_mapdl()
    try:
        out = tpl.solve(m, p, 0)
    finally:
        m.exit()
    assert out["eng_curve"][-1][0] >= te[-1]
    assert cal.mismatch_pct(out["eng_curve"], cal.target_range(mat)) < 1e9


def test_local_outputs_declared():
    from simlink.templates.flat import FlatTensileTemplate
    from simlink.templates.notched import NotchedTemplate
    from simlink.templates.plate import PlateTemplate
    from simlink.templates.tensile import TensileTemplate
    assert PlateTemplate.local_outputs == [] and PlateTemplate.mesh_dim == 2
    assert [k for k, _, _ in TensileTemplate.local_outputs] == ["seqv_max", "epeq_max"]
    assert TensileTemplate.mesh_dim == 2
    assert NotchedTemplate.local_outputs == TensileTemplate.local_outputs and NotchedTemplate.mesh_dim == 2
    assert FlatTensileTemplate.mesh_dim == 3


@pytest.mark.mapdl
def test_tensile_real_local_outputs():
    from simlink.session import start_mapdl
    mat = material_from_test(SAMPLE, "force_extension", "Uzama (mm)", "Kuvvet (N)", nu=0.3, A0=78.5, L0=50)
    tpl = make_tensile(mat)
    p = {**{q.name: q.default for q in tpl.params}, "D": 10.0}
    m = start_mapdl()
    try:
        out = tpl.solve(m, p, 0)
    finally:
        m.exit()
    print({k: out[k] for k in ("F_max", "uts_sim", "seqv_max", "epeq_max")})
    assert 0 < out["epeq_max"] < 2
    assert 0.8 * out["uts_sim"] < out["seqv_max"] < 3 * out["uts_sim"]


class _PostMapdl:
    """Answers the post1 calls of _local_at_peak; the plastic strain sort fails (an elastic-only model)."""
    def __init__(self):
        self.calls, self._last = [], None

    def __getattr__(self, name):
        def f(*a, **k):
            self.calls.append(name)
            if name == "nsort":
                self._last = a[0]
                if a[0] == "EPPL":
                    raise RuntimeError("no plastic strain")
            if name == "get_value":
                return 650.0
        return f


def test_local_at_peak_keeps_stress_when_strain_fails():
    tpl = make_tensile(_mat())
    tpl._sets = [1, 2, 3]
    m = _PostMapdl()
    out = tpl._local_at_peak(m, [(0, 0), (1, 5), (2, 3)])
    assert out == {"seqv_max": 650.0}
    assert m.calls[-2:] == ["nusort", "finish"]  # MAPDL left tidy even after the failure


def test_compare_to_test_says_nothing_about_a_peak_it_did_not_see():
    m = _mat()
    same = list(zip(m.eng_strain, m.eng_stress))
    assert set(compare_to_test(same[:60], m)) == {"max_diff_pct"}  # still rising when the solve stopped
    m.table = pd.DataFrame([[0.0, 9000.0], [0.1, 9100.0]], columns=COLS)
    assert compare_to_test(same, m) == {}  # the test never reaches the yield stress


def test_target_not_reached_has_its_own_status(tmp_path):
    from simlink.templates.base import TargetNotReached

    class Short:
        def __getattr__(self, name):
            return getattr(TPL, name)

        def solve(self, mapdl, p, level):
            raise TargetNotReached("kısa", {"F_max": 1.0, "curve": [(0, 0), (0.1, 1.0)]})

    res, _ = run_study(Short(), [BASE], mapdl_factory=lambda: None, out_root=tmp_path)
    assert res[0].status == "hedefe ulaşılamadı" and res[0].outputs["F_max"] == 1.0


def test_unread_plastic_strain_is_not_a_crack_result():
    from simlink.fracture import Fracture
    curve = [(0.0, 0.0), (1.0, 100.0), (2.0, 120.0), (3.0, 90.0)]
    for f in (Fracture(None, [(0.02, 100.0)]), Fracture(0.5)):
        t = make_tensile(_mat())
        t.fracture, t._spots = f, [None] * 4
        for strains, gap in (([0.0] * 4, False), ([0.0, 0.1, 0.1, 0.7], True)):
            t._strains, t._strain_gap = strains, gap
            out, _ = t._results(BASE, curve)
            assert out["eps_max"] == 0 and "crack_dl" not in out and "eps_f" not in out


@pytest.mark.mapdl
def test_a_shoulder_higher_than_its_radius_leaves_no_ring_beside_the_fillet():
    """Beyond the arc the shoulder is a straight step; the grip's corner once stayed there as a loose ring."""
    from simlink.session import start_mapdl
    from simlink.templates.notched import make_notched
    from simlink.templates.tensile import TensileTemplate

    m = start_mapdl()
    try:
        for t, sizes in ((TensileTemplate(_mat()), {"D": 12, "Dg": 30, "R": 5}),
                         (make_notched(_mat()), {"D": 10, "d": 6, "r": 2, "Dg": 25.4, "R": 6.35})):
            p = {s.name: s.default for s in t.params} | sizes
            assert t.validate(p) is None
            hc, _ = t._build(m, p, 0)
            x, y, _ = m.mesh.nodes.T
            beside = (y > hc + 0.1 * p["R"]) & (y < hc + 0.9 * p["R"])
            assert beside.any()
            assert x[beside].max() < p["D"] / 2 + p["R"]
            assert x.max() == pytest.approx(p["Dg"] / 2)
    finally:
        m.exit()


def test_uniform_elongation_looks_past_a_yield_plateau():
    from simlink.templates.tensile import _uniform_elongation
    et = np.log1p([235 / 210e3, 0.05, 0.11, 0.2, 0.3, 0.7])
    s = np.array([235.0, 246.75, 340, 420, 450, 500])
    table = pd.DataFrame(np.c_[et - s / 210e3, s], columns=COLS)
    table.iloc[0, 0] = 0.0
    m = Material(210e3, 0.3, table, None, None, "csv")
    assert _uniform_elongation(m) == pytest.approx(0.2, abs=0.11) and _uniform_elongation(m) > 0.15


def test_the_minimum_length_in_the_message_is_accepted():
    p = {**BASE, "D": 13.8, "Lc": 52.0}
    assert "2.3 mm" in TPL.validate(p)
    assert TPL.validate({**p, "Lc": 52.3}) is None


def test_a_pull_that_ends_while_the_force_still_rises_is_told():
    from simlink.templates.base import TargetNotReached
    t = make_tensile(_mat())
    out, reached = t._outputs(BASE, [(0.0, 0.0), (0.1, 30e3), (1.0, 40e3), (2.0, 41e3)])
    with pytest.raises(TargetNotReached, match="hâlâ artıyordu"):
        t._finish(out, reached, False)
    out, reached = t._outputs(BASE, [(0.0, 0.0), (0.1, 30e3), (1.0, 41e3), (2.0, 40.9e3)])
    assert t._finish(out, reached, False)["F_max"] == 41e3  # past the peak: F_max is known


def test_nothing_is_read_from_a_step_that_never_converged():
    class M:
        asked = []

        def __getattr__(self, name):
            self.asked.append(name)
            return lambda *a, **k: 1.0

    t = make_tensile(_mat())
    t._sets = [None]
    assert t._local_at_peak(M(), [(0.0, 0.0)]) == {} and not M.asked
