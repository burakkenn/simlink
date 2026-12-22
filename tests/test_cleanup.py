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
