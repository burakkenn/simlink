import threading
from pathlib import Path
import time

import pytest

from simlink.runner import STOPPED_MSG
from simlink.session import MapdlUnavailable
from test_runner import FakeMapdl, FakeTemplate
from webapi.jobs import Job


class SlowTemplate(FakeTemplate):
    """Each case waits until the test releases it."""

    def __init__(self):
        super().__init__()
        self.gate = threading.Semaphore(0)

    def solve(self, mapdl, p, mesh_level):
        if mesh_level == 0:
            assert self.gate.acquire(timeout=5)
        return super().solve(mapdl, p, mesh_level)


def wait_for(cond, timeout=5.0):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return
        time.sleep(0.01)
    raise AssertionError("koşul gerçekleşmedi")


def cases(*xs):
    return [{"x": x} for x in xs]


def test_job_runs_to_bitti(tmp_path):
    job = Job()
    job.start(FakeTemplate(), cases(1.0, 2.0), lambda: FakeMapdl(), tmp_path)
    job.wait(5)
    s = job.status()
    assert s["state"] == "bitti" and s["i"] == 2 and s["n"] == 2
    assert [r["status"] for r in s["rows"]] == ["tamam", "tamam"] and s["folder"]


def test_job_progress_states(tmp_path):
    job, t = Job(), SlowTemplate()
    opened = threading.Event()

    def factory():
        assert opened.wait(5)
        return FakeMapdl()

    job.start(t, cases(1.0, 2.0), factory, tmp_path)
    assert job.status()["state"] == "ANSYS açılıyor"
    opened.set()
    wait_for(lambda: job.status()["state"] == "çözülüyor")
    assert job.status()["i"] == 0
    t.gate.release()
    wait_for(lambda: job.status()["i"] == 1)
    t.gate.release()
    job.wait(5)
    assert job.status()["state"] == "bitti"


def test_stop_between_cases_gives_durduruldu(tmp_path):
    job, t = Job(), SlowTemplate()
    job.start(t, cases(1.0, 2.0, 3.0), lambda: FakeMapdl(), tmp_path)
    wait_for(lambda: job.status()["state"] == "çözülüyor")
    job.stop()
    assert job.status()["stopping"]
    t.gate.release()  # case 1 finishes, then the stop applies
    job.wait(5)
    s = job.status()
    assert s["state"] == "durduruldu" and s["folder"]
    assert [r["status"] for r in s["rows"]] == ["tamam", "hata", "hata"]
    assert s["rows"][1]["message"] == STOPPED_MSG


def test_stop_during_start(tmp_path):
    job, t, m = Job(), FakeTemplate(), FakeMapdl()
    opened = threading.Event()

    def factory():
        assert opened.wait(5)
        return m

    job.start(t, cases(1.0, 2.0), factory, tmp_path)
    job.stop()
    opened.set()
    job.wait(5)
    s = job.status()
    assert s["state"] == "durduruldu" and t.calls == [] and m.exited
    assert [r["message"] for r in s["rows"]] == [STOPPED_MSG, STOPPED_MSG]


def test_unavailable_gives_hata_and_allows_restart(tmp_path):
    def factory():
        raise MapdlUnavailable("ANSYS başlatılamadı. İTÜ VPN açık mı?")

    job = Job()
    job.start(FakeTemplate(), cases(1.0), factory, tmp_path)
    job.wait(5)
    s = job.status()
    assert s["state"] == "hata" and "VPN" in s["error"] and s["folder"] is None
    job.start(FakeTemplate(), cases(1.0), lambda: FakeMapdl(), tmp_path)
    job.wait(5)
    assert job.status()["state"] == "bitti"


def test_second_start_while_running_raises(tmp_path):
    job, t = Job(), SlowTemplate()
    job.start(t, cases(1.0), lambda: FakeMapdl(), tmp_path)
    with pytest.raises(RuntimeError, match="Zaten bir çözüm sürüyor"):
        job.start(FakeTemplate(), cases(1.0), lambda: FakeMapdl(), tmp_path)
    t.gate.release()
    job.wait(5)


def test_unexpected_error_mid_run_marks_the_rest_like_the_csv(tmp_path, monkeypatch):
    from simlink import runner
    real_write, calls = runner._write, []

    def flaky_write(folder, template, cases_, results, meta=None):
        calls.append(1)
        if len(calls) == 2:
            raise OSError("disk dolu")
        real_write(folder, template, cases_, results, meta)

    monkeypatch.setattr(runner, "_write", flaky_write)
    job = Job()
    job.start(FakeTemplate(), cases(1.0, 2.0, 3.0), lambda: FakeMapdl(), tmp_path)
    job.wait(5)
    s = job.status()
    assert s["state"] == "hata" and "disk dolu" in s["error"]
    import csv
    with open(Path(s["folder"]) / "results.csv", encoding="utf-8-sig") as f:
        written = [r["durum"] for r in csv.DictReader(f)]
    assert [r["status"] for r in s["rows"]] == written and len(written) == 3
    assert s["rows"][-1]["message"] == STOPPED_MSG
