import json

import pandas as pd
import pytest

from simlink.runner import run_study
from simlink.session import MapdlUnavailable
from simlink.sweep import ParamSpec
from simlink.templates.base import ConvergenceError


class FakeMapdl:
    def __init__(self):
        self.exited = False

    def exit(self):
        self.exited = True


class MapdlExitedError(RuntimeError):
    pass


class FakeTemplate:
    key = "fake"
    title = "Sahte"
    explanation_md = "test"
    params = [ParamSpec("x", "x", "mm", 1.0, 0.0, 100.0)]
    main_output = "y"
    tolerance = 0.03

    def __init__(self, mesh_gain=0.0, ref=None, fail_at=None, die_at=None, diverge_at=None):
        self.mesh_gain, self.ref, self.fail_at, self.die_at, self.diverge_at = \
            mesh_gain, ref, fail_at, die_at, diverge_at
        self.calls = []

    def validate(self, p):
        return "x negatif olamaz" if p["x"] < 0 else None

    def solve(self, mapdl, p, mesh_level):
        self.calls.append((p["x"], mesh_level))
        if p["x"] == self.fail_at:
            raise RuntimeError("patladı")
        if p["x"] == self.die_at:
            raise MapdlExitedError("gone")
        if p["x"] == self.diverge_at:
            raise ConvergenceError("yakınsamadı", {"y": 1.0, "curve": [(0, 0), (1, 1)]})
        return {"y": 10.0 * p["x"] * (1 + self.mesh_gain * (1 - mesh_level)), "curve": [(0, 0), (1, p["x"])]}

    def reference(self, p):
        return self.ref


def _run(tpl, xs, tmp_path, **kw):
    m = FakeMapdl()
    res, folder = run_study(tpl, [{"x": x} for x in xs], mapdl_factory=lambda: m,
                            out_root=tmp_path, **kw)
    return res, folder, m


def test_ok_case_solves_two_mesh_levels(tmp_path):
    t = FakeTemplate()
    res, folder, m = _run(t, [1.0], tmp_path)
    assert res[0].status == "tamam" and t.calls == [(1.0, 0), (1.0, 1)]
    assert res[0].mesh_change_pct == pytest.approx(0.0) and res[0].flags == []
    assert m.exited


def test_mesh_flag(tmp_path):
    res, _, _ = _run(FakeTemplate(mesh_gain=0.05), [1.0], tmp_path)
    assert "ağ yetersiz" in res[0].flags


def test_reference_flag_and_error(tmp_path):
    res, _, _ = _run(FakeTemplate(ref=9.0), [1.0], tmp_path)
    assert res[0].ref_error_pct == pytest.approx(100 * 1 / 9)
    assert "referanstan sapma" in res[0].flags
    res, _, _ = _run(FakeTemplate(ref=10.1), [1.0], tmp_path)
    assert res[0].flags == []


def test_invalid_case_not_solved(tmp_path):
    t = FakeTemplate()
    res, _, _ = _run(t, [-1.0, 2.0], tmp_path)
    assert res[0].status == "geçersiz" and "negatif" in res[0].message
    assert res[1].status == "tamam" and all(c[0] == 2.0 for c in t.calls)


def test_all_invalid_does_not_start_mapdl(tmp_path):
    def factory():
        raise AssertionError("should not start")
    res, folder = run_study(FakeTemplate(), [{"x": -1.0}], mapdl_factory=factory, out_root=tmp_path)
    assert res[0].status == "geçersiz" and (folder / "results.csv").exists()


def test_failure_isolated(tmp_path):
    res, _, m = _run(FakeTemplate(fail_at=1.0), [1.0, 2.0], tmp_path)
    assert res[0].status == "hata" and "patladı" in res[0].message
    assert res[1].status == "tamam" and m.exited


def test_mapdl_death_marks_rest(tmp_path):
    res, folder, m = _run(FakeTemplate(die_at=2.0), [1.0, 2.0, 3.0], tmp_path)
    assert [r.status for r in res] == ["tamam", "hata", "hata"]
    assert "kapandı" in res[2].message
    df = pd.read_csv(folder / "results.csv")
    assert len(df) == 3 and df.loc[0, "y"] == pytest.approx(10.0)


def test_convergence_keeps_partial(tmp_path):
    res, folder, _ = _run(FakeTemplate(diverge_at=1.0), [1.0], tmp_path)
    assert res[0].status == "yakınsamadı" and res[0].outputs["curve"] == [(0, 0), (1, 1)]
    assert (folder / "case_001_curve.csv").exists()


def test_factory_failure_propagates_and_writes_nothing(tmp_path):
    def factory():
        raise MapdlUnavailable("VPN?")
    with pytest.raises(MapdlUnavailable):
        run_study(FakeTemplate(), [{"x": 1.0}], mapdl_factory=factory, out_root=tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_exit_called_on_unexpected_error(tmp_path):
    m = FakeMapdl()

    def boom(i, n):
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        run_study(FakeTemplate(), [{"x": 1.0}], mapdl_factory=lambda: m, out_root=tmp_path, progress=boom)
    assert m.exited


def test_run_folder_and_progress(tmp_path):
    calls = []
    res, folder, _ = _run(FakeTemplate(), [1.0, 2.0], tmp_path, progress=lambda i, n: calls.append((i, n)))
    assert calls == [(1, 2), (2, 2)]
    assert folder.parent == tmp_path and folder.name.endswith("_fake")
    inp = json.loads((folder / "inputs.json").read_text(encoding="utf-8"))
    assert inp["template"] == "fake" and len(inp["cases"]) == 2
    assert len(pd.read_csv(folder / "results.csv")) == 2


def test_reference_output_separate_from_main(tmp_path):
    class T(FakeTemplate):
        reference_output = "z"

        def solve(self, mapdl, p, mesh_level):
            return {"y": 10.0, "z": 5.0}

    res, _, _ = _run(T(ref=5.0), [1.0], tmp_path)
    assert res[0].ref_error_pct == pytest.approx(0.0) and res[0].flags == []


def test_interrupted_study_keeps_finished_cases(tmp_path):
    m = FakeMapdl()

    def stop_after_first(i, n):
        if i == 1:
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        run_study(FakeTemplate(), [{"x": 1.0}, {"x": 2.0}], mapdl_factory=lambda: m,
                  out_root=tmp_path, progress=stop_after_first)
    [folder] = list(tmp_path.iterdir())
    df = pd.read_csv(folder / "results.csv")
    assert list(df["durum"]) == ["tamam", "hata"] and "kesildi" in df.loc[1, "mesaj"]
    assert m.exited


def test_pid_forgotten_after_exit(tmp_path, monkeypatch):
    from simlink import cleanup
    f = tmp_path / "pids"
    monkeypatch.setattr(cleanup, "PID_FILE", f)
    cleanup.record_pid(77, f)
    cleanup.record_pid(88, f)

    class P:
        pid = 77

    m = FakeMapdl()
    m._mapdl_process = P()
    run_study(FakeTemplate(), [{"x": 1.0}], mapdl_factory=lambda: m, out_root=tmp_path / "o")
    assert f.read_text().split() == ["88"]


def test_mapdl_log_and_extra_inputs_saved(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    (work / "file.err").write_text("*** WARNING *** test", encoding="utf-8")
    m = FakeMapdl()
    m.directory = str(work)

    class T(FakeTemplate):
        def extra_inputs(self):
            return {"material": {"E": 1.0}}

    _, folder = run_study(T(), [{"x": 1.0}], mapdl_factory=lambda: m, out_root=tmp_path / "o")
    assert "WARNING" in (folder / "mapdl.log").read_text(encoding="utf-8")
    assert json.loads((folder / "inputs.json").read_text(encoding="utf-8"))["material"] == {"E": 1.0}


class Stop(Exception):
    pass


def test_on_update_called_after_folder_and_each_case(tmp_path):
    seen = []
    res, folder, _ = _run(FakeTemplate(), [1.0, 2.0, 3.0], tmp_path,
                          on_update=lambda r, f: seen.append((len(r), f)))
    assert seen == [(0, folder), (1, folder), (2, folder), (3, folder)]


def test_on_update_raise_stops_and_marks_rest(tmp_path):
    from simlink.runner import STOPPED_MSG

    def hook(results, folder):
        if len(results) == 1:
            raise Stop()

    m = FakeMapdl()
    with pytest.raises(Stop):
        run_study(FakeTemplate(), [{"x": x} for x in (1.0, 2.0, 3.0)], mapdl_factory=lambda: m,
                  out_root=tmp_path, on_update=hook)
    folder = next(tmp_path.iterdir())
    df = pd.read_csv(folder / "results.csv")
    assert list(df["durum"]) == ["tamam", "hata", "hata"]
    assert list(df["mesaj"])[1:] == [STOPPED_MSG, STOPPED_MSG]
    assert m.exited


def test_on_update_raise_before_first_case(tmp_path):
    from simlink.runner import STOPPED_MSG

    def hook(results, folder):
        raise Stop()

    t, m = FakeTemplate(), FakeMapdl()
    with pytest.raises(Stop):
        run_study(t, [{"x": x} for x in (1.0, 2.0, 3.0)], mapdl_factory=lambda: m,
                  out_root=tmp_path, on_update=hook)
    df = pd.read_csv(next(tmp_path.iterdir()) / "results.csv")
    assert list(df["mesaj"]) == [STOPPED_MSG] * 3
    assert t.calls == [] and m.exited


class PictureTemplate(FakeTemplate):
    def __init__(self, broken=False, **kw):
        super().__init__(**kw)
        self.broken, self.pic_calls = broken, []

    def save_pictures(self, mapdl, p, folder, index):
        self.pic_calls.append((p["x"], index))
        if self.broken:
            raise RuntimeError("çizilemedi")
        name = f"case_{index:03d}_vonmises.png"
        (folder / name).write_bytes(b"png")
        return {"vonmises": name}


def test_pictures_saved_for_ok_cases_only(tmp_path):
    tpl = PictureTemplate(diverge_at=3.0)
    res, folder, _ = _run(tpl, [1.0, -1.0, 3.0, 4.0], tmp_path)
    assert tpl.pic_calls == [(1.0, 1), (4.0, 4)]
    assert [r.pictures for r in res] == [{"vonmises": "case_001_vonmises.png"}, {}, {},
                                         {"vonmises": "case_004_vonmises.png"}]
    assert (folder / "case_004_vonmises.png").exists()


def test_picture_failure_keeps_case(tmp_path):
    res, _, _ = _run(PictureTemplate(broken=True), [1.0], tmp_path)
    assert res[0].status == "tamam" and res[0].pictures == {} and res[0].outputs["y"] == 10.0
    assert res[0].flags == []


def test_meta_written_to_inputs(tmp_path):
    _, folder, _ = _run(FakeTemplate(), [1.0], tmp_path, meta={"param_sources": {"x": "elle"}})
    assert json.loads((folder / "inputs.json").read_text(encoding="utf-8"))["param_sources"] == {"x": "elle"}


class Scripted(FakeTemplate):
    """Main output per mesh level from a list; None = ConvergenceError at that level."""

    def __init__(self, values):
        super().__init__()
        self.values = values

    def solve(self, mapdl, p, mesh_level):
        self.calls.append((p["x"], mesh_level))
        v = self.values[mesh_level]
        if v is None:
            raise ConvergenceError("yakınsamadı", {"y": 0.0, "n_elem": 100 * 4 ** mesh_level, "curve": [(0, 0)]})
        return {"y": v, "n_elem": 100 * 4 ** mesh_level, "curve": [(0, 0), (1, v)]}

    def save_pictures(self, mapdl, p, folder, index):
        self.calls.append(("resim", None))
        return {}


def test_stops_when_change_small(tmp_path):
    t = Scripted([10.0, 9.0, 8.9, 1.0])
    res, _, _ = _run(t, [1.0], tmp_path)
    r = res[0]
    assert r.status == "tamam" and r.mesh_level == 2 and r.outputs["y"] == 8.9 and r.flags == []
    assert [{k: m[k] for k in ("level", "n_elem", "value")} for m in r.mesh] == [
                     {"level": 0, "n_elem": 100, "value": 10.0}, {"level": 1, "n_elem": 400, "value": 9.0},
                      {"level": 2, "n_elem": 1600, "value": 8.9}]
    assert "n_elem" not in r.outputs
    assert r.mesh_change_pct == pytest.approx(100 * 0.1 / 9.0)  # change relative to the previous mesh


def test_max_level_flags(tmp_path):
    res, _, _ = _run(Scripted([10.0, 8.0, 6.0, 4.0]), [1.0], tmp_path)
    assert res[0].mesh_level == 3 and len(res[0].mesh) == 4 and res[0].flags == ["ağ yetersiz"]


def test_finer_failure_with_big_change_is_also_yetersiz(tmp_path):
    res, _, _ = _run(Scripted([10.0, 8.0, None, 1.0]), [1.0], tmp_path)  # 10 -> 8 is 25 %, then mesh 3 fails
    assert res[0].flags == ["ağ yakınsamadı", "ağ yetersiz"] and res[0].mesh_level == 1


def test_finer_failure_with_small_change_is_not_yetersiz(tmp_path):
    res, _, _ = _run(Scripted([10.0, 9.0, 8.9, None]), [1.0], tmp_path)  # 9 -> 8.9 settles first: never reaches 4
    assert res[0].flags == []
    res, _, _ = _run(Scripted([10.0, None, 1.0, 1.0]), [2.0], tmp_path)  # only one mesh: nothing measured
    assert res[0].flags == ["ağ yakınsamadı"]


def test_finer_failure_falls_back(tmp_path):
    t = Scripted([10.0, 8.0, None, 1.0])
    res, _, _ = _run(t, [1.0], tmp_path)
    r = res[0]
    assert r.status == "tamam" and r.mesh_level == 1 and r.outputs["y"] == 8.0
    assert r.flags == ["ağ yakınsamadı", "ağ yetersiz"] and len(r.mesh) == 2
    assert t.calls == [(1.0, 0), (1.0, 1), (1.0, 2), (1.0, 1), ("resim", None)]  # pictures from the chosen mesh


def test_first_mesh_failure_is_yakinsamadi(tmp_path):
    res, _, _ = _run(Scripted([None, 8.0, 7.0, 6.0]), [1.0], tmp_path)
    assert res[0].status == "yakınsamadı"
    assert "n_elem" not in res[0].outputs  # n_elem never reaches the results table


class ResolveFails(Scripted):
    """Like Scripted, but the fallback re-solve of the chosen mesh fails too."""

    def solve(self, mapdl, p, mesh_level):
        if self.calls.count((p["x"], mesh_level)) == 1:
            self.calls.append((p["x"], mesh_level))
            raise ConvergenceError("yakınsamadı", {"y": 0.0})
        return super().solve(mapdl, p, mesh_level)


def test_fallback_resolve_failure_keeps_results(tmp_path):
    t = ResolveFails([10.0, 8.0, None, 1.0])
    res, _, _ = _run(t, [1.0], tmp_path)
    r = res[0]
    assert r.status == "tamam" and r.mesh_level == 1 and r.outputs["y"] == 8.0
    assert r.flags == ["ağ yakınsamadı", "ağ yetersiz"] and r.pictures == {}
    assert ("resim", None) not in t.calls  # the model in memory is the failed one: no pictures of it


def test_zero_output_stops_at_level_1(tmp_path):
    t = Scripted([0.0, 5.0, 5.0, 5.0])
    res, _, _ = _run(t, [1.0], tmp_path)
    assert res[0].mesh_level == 1 and res[0].mesh_change_pct is None and len(res[0].mesh) == 2


def test_csv_has_ag_adimi(tmp_path):
    _, folder, _ = _run(Scripted([10.0, 9.0, 8.9, 1.0]), [1.0], tmp_path)
    assert pd.read_csv(folder / "results.csv")["ag_adimi"].tolist() == [3]


def test_mesh_history_saved_to_disk(tmp_path):
    _, folder, _ = _run(Scripted([10.0, 9.0, 8.9, 1.0]), [1.0, 2.0], tmp_path)
    df = pd.read_csv(folder / "ag_gecmisi.csv")
    assert list(df.columns) == ["durum", "ag", "eleman_sayisi", "deger"]
    assert df["durum"].tolist() == [1, 1, 1, 2, 2, 2] and df["ag"].tolist() == [1, 2, 3, 1, 2, 3]
    assert df["eleman_sayisi"].tolist()[:3] == [100, 400, 1600] and df["deger"].tolist()[2] == 8.9


# ---------------------------------------------------------------- local values + refine

from simlink.runner import MAX_REFINE_LEVEL, REFINE_DIED_MSG, REFINE_STOPPED_MSG, refine_study  # noqa: E402


class Local(FakeTemplate):
    """Per x: main output and epeq per mesh level (None main = ConvergenceError at that level)."""
    local_outputs = [("epeq_max", "en büyük eşdeğer plastik gerinim", "")]
    mesh_dim = 2

    def __init__(self, scripts, die_at_level=None):
        super().__init__()
        self.scripts, self.die_at_level = scripts, die_at_level

    def solve(self, mapdl, p, mesh_level):
        self.calls.append((p["x"], mesh_level))
        if self.die_at_level == mesh_level:
            raise MapdlExitedError("gone")
        main, epeq = self.scripts[p["x"]]
        if main[mesh_level] is None:
            raise ConvergenceError("yakınsamadı", {"y": 0.0, "curve": [(0, 0)]})
        return {"y": main[mesh_level], "epeq_max": epeq[mesh_level], "n_elem": 100 * 4 ** mesh_level,
                "curve": [(0, 0), (1, main[mesh_level])]}


def _results_csv(folder):
    return pd.read_csv(folder / "results.csv").astype(object).fillna("").to_dict("records")


def test_history_has_local_values_and_flag(tmp_path):
    res, _, _ = _run(Local({1.0: ([100, 101], [0.10, 0.11])}), [1.0], tmp_path)
    r = res[0]
    assert r.mesh_level == 1 and r.mesh[1]["local"]["epeq_max"] == pytest.approx(0.11) and "seconds" in r.mesh[1]
    assert "yerel değer oturmadı" in r.flags and r.unsettled == ["epeq_max"] and r.can_refine
    assert r.next_seconds is not None and r.richardson == {}


def test_settled_case_has_no_button(tmp_path):
    res, _, _ = _run(Local({1.0: ([100, 101], [0.10, 0.101])}), [1.0], tmp_path)
    assert res[0].unsettled == [] and not res[0].can_refine and "yerel değer oturmadı" not in res[0].flags


def test_refine_adds_one_level_and_clears_flag(tmp_path):
    t = Local({1.0: ([100, 101, 101.1], [0.10, 0.11, 0.111])})
    res, folder, m = _run(t, [1.0], tmp_path)
    res = refine_study(t, [{"x": 1.0}], res, folder, mapdl_factory=lambda: m)
    r = res[0]
    assert t.calls[-1] == (1.0, 2) and r.mesh_level == 2 and len(r.mesh) == 3
    assert r.outputs["y"] == 101.1 and r.unsettled == [] and not r.can_refine
    assert "yerel değer oturmadı" not in r.flags and r.richardson["epeq_max"] is not None
    assert r.richardson["y"] is not None
    mh = pd.read_csv(folder / "ag_gecmisi.csv", encoding="utf-8-sig")
    assert mh["ag"].tolist() == [1, 2, 3] and mh["epeq_max"].tolist()[2] == pytest.approx(0.111)
    assert _results_csv(folder)[0]["ag_adimi"] == 3


def test_refine_only_touches_eligible_cases(tmp_path):
    t = Local({1.0: ([100, 101, 999], [0.10, 0.101, 9]), 2.0: ([100, 101, 101.1], [0.10, 0.11, 0.111])})
    cases = [{"x": -1.0}, {"x": 1.0}, {"x": 2.0}]
    res, folder, m = _run(t, [-1.0, 1.0, 2.0], tmp_path)
    before = _results_csv(folder)
    res = refine_study(t, cases, res, folder, mapdl_factory=lambda: m)
    after = _results_csv(folder)
    assert (1.0, 2) not in t.calls and (2.0, 2) in t.calls
    assert after[0] == before[0] and after[1] == before[1] and after[2]["ag_adimi"] == 3


def test_refine_convergence_error_keeps_previous(tmp_path):
    t = Local({1.0: ([100, 101, None], [0.10, 0.11, 0.2])})
    res, folder, m = _run(t, [1.0], tmp_path)
    res = refine_study(t, [{"x": 1.0}], res, folder, mapdl_factory=lambda: m)
    r = res[0]
    assert r.status == "tamam" and r.mesh_level == 1 and r.outputs["y"] == 101
    assert r.refine_failed and not r.can_refine and r.mesh[-1]["failed"] is True


def test_refine_stop_keeps_previous_results(tmp_path):
    t = Local({1.0: ([100, 101, 101.1], [0.10, 0.11, 0.111]), 2.0: ([100, 101, 101.1], [0.10, 0.11, 0.111])})
    cases = [{"x": 1.0}, {"x": 2.0}]
    res, folder, m = _run(t, [1.0, 2.0], tmp_path)

    def stop_after_first(results, folder):
        raise Stop()
    with pytest.raises(Stop):
        refine_study(t, cases, res, folder, mapdl_factory=lambda: m, on_update=stop_after_first)
    assert res[0].mesh_level == 2 and res[1].mesh_level == 1 and res[1].outputs["y"] == 101
    assert res[1].status == "tamam" and res[1].message == REFINE_STOPPED_MSG
    rows = _results_csv(folder)
    assert rows[1]["durum"] == "tamam" and rows[1]["mesaj"] == REFINE_STOPPED_MSG


def test_refine_ansys_death_keeps_previous_results(tmp_path):
    t = Local({1.0: ([100, 101, 101.1], [0.10, 0.11, 0.111]), 2.0: ([100, 101, 101.1], [0.10, 0.11, 0.111])})
    res, folder, m = _run(t, [1.0, 2.0], tmp_path)
    t.die_at_level = 2
    res = refine_study(t, [{"x": 1.0}, {"x": 2.0}], res, folder, mapdl_factory=lambda: m)
    assert [r.status for r in res] == ["tamam", "tamam"] and [r.mesh_level for r in res] == [1, 1]
    assert all(r.message == REFINE_DIED_MSG for r in res) and m.exited  # says ANSYS closed, not just 'stopped'


def test_main_unsettled_again_keeps_button(tmp_path):
    t = Local({1.0: ([100, 101, 104], [0.10, 0.11, 0.111])})
    res, folder, m = _run(t, [1.0], tmp_path)
    res = refine_study(t, [{"x": 1.0}], res, folder, mapdl_factory=lambda: m)
    r = res[0]
    assert r.unsettled == ["y"] and r.can_refine and "yerel değer oturmadı" not in r.flags
    assert "ağ yetersiz" in r.flags


def test_limit_level_has_no_button(tmp_path):
    epeq = [0.1 * 2 ** k for k in range(MAX_REFINE_LEVEL + 1)]
    t = Local({1.0: ([100, 101] + [101.0] * (MAX_REFINE_LEVEL - 1), epeq)})
    res, folder, m = _run(t, [1.0], tmp_path)
    for _ in range(MAX_REFINE_LEVEL - 1):
        res = refine_study(t, [{"x": 1.0}], res, folder, mapdl_factory=lambda: m)
    r = res[0]
    assert r.mesh_level == MAX_REFINE_LEVEL and r.unsettled == ["epeq_max"] and not r.can_refine
    n_calls = len(t.calls)
    refine_study(t, [{"x": 1.0}], res, folder, mapdl_factory=lambda: m)
    assert len(t.calls) == n_calls  # nothing to refine: ANSYS not asked


def test_successful_refine_clears_old_stop_message(tmp_path):
    t = Local({1.0: ([100, 101, 101.1], [0.10, 0.11, 0.111]), 2.0: ([100, 101, 101.1], [0.10, 0.11, 0.111])})
    cases = [{"x": 1.0}, {"x": 2.0}]
    res, folder, m = _run(t, [1.0, 2.0], tmp_path)

    def stop(results, folder):
        raise Stop()
    with pytest.raises(Stop):
        refine_study(t, cases, res, folder, mapdl_factory=lambda: m, on_update=stop)
    assert res[1].message == REFINE_STOPPED_MSG
    res = refine_study(t, cases, res, folder, mapdl_factory=lambda: m)
    assert res[1].mesh_level == 2 and res[1].message == ""
    assert _results_csv(folder)[1]["mesaj"] == ""


class LocalPics(Local):
    """Pictures work on the first meshes and fail from level 2 on."""
    def save_pictures(self, mapdl, p, folder, index):
        if self.calls[-1][1] >= 2:
            raise RuntimeError("çizilemedi")
        name = f"case_{index:03d}_vonmises.png"
        (folder / name).write_bytes(b"png")
        return {"vonmises": name}


def test_refine_without_new_pictures_drops_the_old_ones(tmp_path):
    t = LocalPics({1.0: ([100, 101, 101.1], [0.10, 0.11, 0.111])})
    res, folder, m = _run(t, [1.0], tmp_path)
    assert res[0].pictures == {"vonmises": "case_001_vonmises.png"}
    res = refine_study(t, [{"x": 1.0}], res, folder, mapdl_factory=lambda: m)
    assert res[0].mesh_level == 2 and res[0].pictures == {} and not res[0].pictures_ok


def test_template_without_local_values_is_never_refinable(tmp_path):
    res, _, _ = _run(Scripted([10.0, 9.0, 8.0, 7.0]), [1.0], tmp_path)  # plate-like: "ağ yetersiz" at level 3
    assert "ağ yetersiz" in res[0].flags and res[0].unsettled == ["y"] and not res[0].can_refine


# ---------------------------------------------------------------- sweep vs tests: compare only the test's own size

class FromTests(FakeTemplate):
    """Like the notched template: the reference and a 'diff' output come from the uploaded tests."""
    test_outputs = ("diff",)
    reference_from_tests = True

    def __init__(self):
        super().__init__(ref=5.0)

    def solve(self, mapdl, p, mesh_level):
        out = super().solve(mapdl, p, mesh_level)
        return {**out, "diff": 1.0}


def test_sweep_compares_to_tests_only_at_the_test_size(tmp_path):
    res, folder, _ = _run(FromTests(), [1.0, 2.0, 3.0], tmp_path, test_params={"x": 2.0})
    assert ["diff" in r.outputs for r in res] == [False, True, False]
    assert [r.reference for r in res] == [None, 5.0, None]
    assert ["referanstan sapma" in r.flags for r in res] == [False, True, False]
    assert pd.read_csv(folder / "results.csv")["diff"].isna().tolist() == [True, False, True]


def test_hand_formula_reference_stays_for_every_size(tmp_path):
    t = FakeTemplate(ref=10.0)  # a hand formula, not the tests
    res, _, _ = _run(t, [1.0, 2.0], tmp_path, test_params={"x": 2.0})
    assert [r.reference for r in res] == [10.0, 10.0]


def test_refine_keeps_the_test_scope(tmp_path):
    class TestedLocal(Local):
        test_outputs = ("diff",)
        reference_from_tests = True

        def solve(self, mapdl, p, mesh_level):
            return {**super().solve(mapdl, p, mesh_level), "diff": 1.0}

        def reference(self, p):
            return 100.0
    t = TestedLocal({1.0: ([100, 101, 101.1], [0.10, 0.11, 0.111]), 2.0: ([100, 101, 101.1], [0.10, 0.11, 0.111])})
    cases = [{"x": 1.0}, {"x": 2.0}]
    res, folder, m = _run(t, [1.0, 2.0], tmp_path, test_params={"x": 2.0})
    res = refine_study(t, cases, res, folder, mapdl_factory=lambda: m)
    assert [r.mesh_level for r in res] == [2, 2]
    assert ["diff" in r.outputs for r in res] == [False, True] and [r.reference for r in res] == [None, 100.0]
