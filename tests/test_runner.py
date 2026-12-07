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
    assert r.mesh == [{"level": 0, "n_elem": 100, "value": 10.0}, {"level": 1, "n_elem": 400, "value": 9.0},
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
