import os

import pytest

from simlink import cleanup
from test_session import ansys_exe  # noqa: F401 — fixture


def test_record_and_kill_only_ansys(tmp_path):
    f = tmp_path / "mapdl.pids"
    cleanup.record_pid(111, f)
    cleanup.record_pid(222, f)
    killed = []
    n = cleanup.kill_recorded(f, is_ansys=lambda pid: pid == 111, kill=killed.append)
    assert killed == [111] and n == 1 and not f.exists()


def test_kill_recorded_without_file(tmp_path):
    assert cleanup.kill_recorded(tmp_path / "none.pids", is_ansys=lambda p: True, kill=lambda p: None) == 0


def test_garbage_lines_ignored(tmp_path):
    f = tmp_path / "mapdl.pids"
    f.write_text("abc\n\n333\n", encoding="utf-8")
    killed = []
    cleanup.kill_recorded(f, is_ansys=lambda p: True, kill=killed.append)
    assert killed == [333]


@pytest.mark.usefixtures("ansys_exe")
def test_start_mapdl_records_pid(tmp_path, monkeypatch):
    from simlink import session

    class P:
        pid = 4242

    class M:
        _mapdl_process = P()

    monkeypatch.setattr(cleanup, "PID_FILE", tmp_path / "mapdl.pids")
    session.start_mapdl(launcher=lambda **kw: M())
    assert (tmp_path / "mapdl.pids").read_text().split() == ["4242"]


def test_forget_pid(tmp_path):
    f = tmp_path / "p"
    cleanup.record_pid(1, f)
    cleanup.record_pid(2, f)
    cleanup.forget_pid(1, f)
    assert f.read_text().split() == ["2"]
    cleanup.forget_pid(5, tmp_path / "missing")  # no error


@pytest.mark.usefixtures("ansys_exe")
def test_failed_start_kills_spawned_ansys():
    from simlink import session
    killed = []

    def bad(**kw):
        raise RuntimeError("license")

    with pytest.raises(session.MapdlUnavailable):
        session.start_mapdl(launcher=bad, kill_children=lambda: killed.append(1))
    assert killed == [1]


def _folder(root, name, size=10):
    d = root / name
    d.mkdir()
    (d / "file.rst").write_bytes(b"x" * size)
    return d


@pytest.fixture
def temp(tmp_path, monkeypatch):
    """A stand-in for the user's temp folder."""
    monkeypatch.setattr(cleanup.tempfile, "gettempdir", lambda: str(tmp_path))
    return tmp_path


def test_sweep_removes_only_folders_of_finished_programs(temp):
    done, running, stranger = (_folder(temp, n) for n in ("ansys_done", "ansys_running", "ansys_stranger"))
    cleanup.remember_folder(done, 111)
    cleanup.remember_folder(running, 222)
    assert cleanup.sweep(alive=lambda: {222}) == 1
    assert not done.exists() and running.exists() and stranger.exists()  # a folder SimLink did not make stays
    assert cleanup.sweep(alive=lambda: set()) == 1 and not running.exists()
    assert not list(cleanup.RECORDS.iterdir())


def test_sweep_does_nothing_when_the_programs_cannot_be_listed(temp):
    d = _folder(temp, "ansys_a")
    cleanup.remember_folder(d, 111)
    assert cleanup.sweep(alive=lambda: None) == 0 and d.exists()


@pytest.mark.skipif(os.name != "nt", reason="an open file locks its folder on Windows only")
def test_sweep_leaves_a_folder_in_use_whole_and_takes_it_later(temp):
    d = _folder(temp, "ansys_a")
    (d / "other.txt").write_text("x")
    cleanup.remember_folder(d, 111)
    with (d / "file.rst").open("rb"):
        assert cleanup.sweep(alive=lambda: set()) == 0
        assert sorted(f.name for f in d.iterdir()) == ["file.rst", "other.txt"]
    assert cleanup.sweep(alive=lambda: set()) == 1 and not d.exists()


def test_sweep_finishes_a_folder_that_was_half_removed(temp, monkeypatch):
    d = _folder(temp, "ansys_a")
    cleanup.remember_folder(d, 111)
    with monkeypatch.context() as m:
        m.setattr(cleanup.shutil, "rmtree", lambda *a, **k: None)
        assert cleanup.sweep(alive=lambda: set()) == 0
    assert cleanup.sweep(alive=lambda: set()) == 1
    assert [f.name for f in temp.iterdir() if f.name.startswith("ansys_")] == []


def test_only_temp_folders_with_our_names_are_ever_removed(temp, tmp_path_factory):
    outside = _folder(tmp_path_factory.mktemp("documents"), "ansys_mine")
    other = _folder(temp, "holiday")
    for d in (outside, other):
        cleanup.remember_folder(d, 111)
    assert not cleanup.RECORDS.exists() or not list(cleanup.RECORDS.iterdir())
    cleanup.RECORDS.mkdir(parents=True, exist_ok=True)  # not even when a record says so
    (cleanup.RECORDS / "a").write_text(f"111\n{cleanup._made(outside)}\n{outside}\n", encoding="utf-8")
    (cleanup.RECORDS / "b").write_text(f"111\n{cleanup._made(other)}\n{other}\n", encoding="utf-8")
    (cleanup.RECORDS / "c").write_text("rubbish", encoding="utf-8")
    assert cleanup.sweep(alive=lambda: set()) == 0
    assert outside.exists() and other.exists()


def test_a_later_folder_with_the_same_name_stays(temp):
    d = _folder(temp, "ansys_a")
    cleanup.remember_folder(d, 111)
    (d / "file.rst").unlink()
    d.rename(temp / "gone")  # ANSYS removed its folder; later others made these two
    d, beside = _folder(temp, "ansys_a"), _folder(temp, "ansys_a-old")
    assert cleanup.sweep(alive=lambda: set()) == 0
    assert d.exists() and beside.exists() and not list(cleanup.RECORDS.iterdir())


def test_records_are_read_before_the_programs_are_listed(temp):
    d = _folder(temp, "ansys_a")
    cleanup.remember_folder(d, 111)
    late = _folder(temp, "ansys_b")
    assert cleanup.sweep(alive=lambda: (cleanup.remember_folder(late, 222), set())[1]) == 1
    assert late.exists() and not d.exists()


def test_programs_running_now_include_this_one():
    if os.name == "nt":
        assert os.getpid() in cleanup.running_pids()


def test_work_dir_goes_away_and_a_killed_one_is_swept(temp):
    with cleanup.work_dir() as d:
        (d / "model.cdb").write_text("x")
        assert cleanup.sweep(alive=lambda: {os.getpid()}) == 0 and d.exists()
    assert not d.exists() and not list(cleanup.RECORDS.iterdir())
    left = cleanup.work_dir()
    d = left.__enter__()  # the program is killed here: nothing after it runs
    assert cleanup.sweep(alive=lambda: set()) == 1 and not d.exists()


@pytest.mark.usefixtures("ansys_exe")
def test_start_mapdl_sweeps_first_and_remembers_its_folder(temp, monkeypatch):
    from simlink import session
    monkeypatch.setattr(cleanup, "PID_FILE", temp / "mapdl.pids")
    monkeypatch.setattr(cleanup, "running_pids", lambda: {4242})
    old, new = _folder(temp, "ansys_old"), temp / "ansys_new"
    cleanup.remember_folder(old, 111)

    class M:
        _mapdl_process = type("P", (), {"pid": 4242})()
        directory = str(new)

    def launcher(**kw):
        assert not old.exists() and kw["remove_temp_dir_on_exit"] is True
        new.mkdir()
        return M()

    session.start_mapdl(launcher=launcher)
    assert cleanup.sweep() == 0 and new.exists()
    assert cleanup.sweep(alive=lambda: set()) == 1 and not new.exists()


@pytest.mark.usefixtures("ansys_exe")
def test_a_failing_sweep_never_stops_ansys_from_starting(monkeypatch):
    from simlink import session

    def bad():
        raise OSError("disk")

    monkeypatch.setattr(cleanup, "sweep", bad)
    assert session.start_mapdl(launcher=lambda **kw: "mapdl") == "mapdl"
