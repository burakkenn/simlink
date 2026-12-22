from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]


def load_launcher():
    loader = SourceFileLoader("simlink_launcher", str(ROOT / "launcher.pyw"))
    mod = module_from_spec(spec_from_loader(loader.name, loader))
    loader.exec_module(mod)
    return mod


def test_launcher_uses_uvicorn():
    cmd = load_launcher().server_cmd(Path("py.exe"), 8605)
    assert cmd == ["py.exe", "-m", "uvicorn", "webapi.main:app", "--host", "127.0.0.1", "--port", "8605"]


def test_no_streamlit_left():
    for p in [ROOT / "launcher.pyw", ROOT / "SimLink.bat", ROOT / "requirements.txt"]:
        assert "streamlit" not in p.read_text(encoding="utf-8").lower(), p
    assert not (ROOT / "app.py").exists()


def test_bat_opens_browser_only_after_health():
    bat = (Path(__file__).resolve().parent.parent / "SimLink.bat").read_text(encoding="utf-8")
    opener = next(line for line in bat.splitlines() if "127.0.0.1:8502" in line and "start" in line.lower())
    assert "/api/health" in opener  # waits for the server, not a blind open


def test_window_opens_maximized():
    args = load_launcher().edge_args(Path("msedge.exe"), "http://127.0.0.1:8502", Path("prof"))
    assert args[:2] == ["msedge.exe", "--app=http://127.0.0.1:8502"]
    assert "--start-maximized" in args and not any(a.startswith("--window-size") for a in args)
    assert f"--user-data-dir={Path('prof')}" in args


def test_wait_ready_returns_false_when_server_exited():
    class Dead:
        def poll(self):
            return 1

    assert load_launcher().wait_ready("http://127.0.0.1:1", Dead(), timeout=5.0) is False


class _Socket:
    """A socket that can bind anything: the real ports of this machine play no part in the test."""
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def bind(self, address):
        pass


def test_launcher_prefers_8502(monkeypatch):
    """8502 is the old MaterialFit port: its recent works are stored in the browser under that address."""
    mod = load_launcher()
    busy = set()
    monkeypatch.setattr(mod, "socket", SimpleNamespace(socket=_Socket))
    monkeypatch.setattr(mod, "_in_use", lambda port: port in busy)
    assert mod.free_port() == 8502
    busy.add(8502)
    assert mod.free_port() == 8503
    busy.update(range(8503, 8699))
    assert mod.free_port() == 8699
    busy.add(8699)
    with pytest.raises(RuntimeError):
        mod.free_port()


# ---- the old MaterialFit window's browser storage (its recent works) is copied to the new window once ----

STORAGE = Path("edge-profile-8502") / "Default" / "Local Storage"


def _tree(folder: Path) -> dict:
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


def _old_profile(base: Path) -> Path:
    """A made-up MaterialFit profile under a temp folder that stands for %LOCALAPPDATA%."""
    old = base / "MaterialFit" / STORAGE
    (old / "leveldb").mkdir(parents=True)
    (old / "leveldb" / "000003.log").write_bytes(b"recent works")
    (old / "leveldb" / "CURRENT").write_bytes(b"MANIFEST-000001")
    return old


def test_seeding_copies_the_old_storage_once_and_leaves_the_source(tmp_path):
    mod = load_launcher()
    old = _old_profile(tmp_path)
    before = _tree(tmp_path / "MaterialFit")
    mod.seed_profile(8502, tmp_path / "SimLink")
    assert _tree(tmp_path / "SimLink" / STORAGE) == _tree(old)
    assert _tree(tmp_path / "MaterialFit") == before
    assert [p.name for p in (tmp_path / "SimLink").iterdir()] == ["edge-profile-8502"]  # no temporary folder left


def test_seeding_never_overwrites_an_existing_profile(tmp_path):
    mod = load_launcher()
    _old_profile(tmp_path)
    own = tmp_path / "SimLink" / STORAGE / "leveldb"
    own.mkdir(parents=True)
    (own / "000003.log").write_bytes(b"newer works")
    mod.seed_profile(8502, tmp_path / "SimLink")
    assert _tree(tmp_path / "SimLink" / STORAGE) == {"leveldb/000003.log": b"newer works"}


def test_seeding_without_an_old_app_does_nothing(tmp_path):
    load_launcher().seed_profile(8502, tmp_path / "SimLink")
    assert not (tmp_path / "SimLink" / "edge-profile-8502").exists()
    assert not (tmp_path / "SimLink" / "launcher.log").exists()


def test_no_seeding_on_another_port(tmp_path):
    mod = load_launcher()
    _old_profile(tmp_path)
    mod.seed_profile(8503, tmp_path / "SimLink")
    assert not (tmp_path / "SimLink").exists()


@pytest.mark.parametrize("step", ["copy", "rename"])
def test_failed_seeding_is_logged_and_leaves_no_half_profile(tmp_path, monkeypatch, step):
    mod = load_launcher()
    old = _old_profile(tmp_path)
    before = _tree(old)

    def half_copy(source, target, **kw):
        Path(target).mkdir(parents=True)
        (Path(target) / "half").write_bytes(b"x")
        raise PermissionError("file in use")

    def no_rename(source, target):
        raise PermissionError("file in use")

    if step == "copy":
        monkeypatch.setattr(mod.shutil, "copytree", half_copy)
    else:
        monkeypatch.setattr(mod.os, "rename", no_rename)
    pauses = []
    monkeypatch.setattr(mod.time, "sleep", pauses.append)
    assert mod.seed_profile(8502, tmp_path / "SimLink") is False  # does not raise: the app must still open
    assert pauses == [0.5, 0.5]  # three tries, a short pause between them
    assert [p.name for p in (tmp_path / "SimLink").iterdir()] == ["launcher.log"]
    assert "file in use" in (tmp_path / "SimLink" / "launcher.log").read_text(encoding="utf-8")
    assert _tree(old) == before


def _run_main(mod, tmp_path, monkeypatch) -> list:
    """main() with no real server or window: for each window opened, its profile folder and whether it was seeded."""
    data = tmp_path / "SimLink"
    edge = tmp_path / "msedge.exe"
    edge.write_bytes(b"")
    opened = []

    class Process:
        pid = 0

        def __init__(self, cmd, **kw):
            if cmd[0] == str(edge):
                profile = Path(next(a for a in cmd if a.startswith("--user-data-dir=")).split("=", 1)[1])
                opened.append((profile.name, (profile / "Default" / "Local Storage").exists()))
                profile.mkdir(parents=True, exist_ok=True)  # Edge creates the folder it is given

        def wait(self, timeout=None):
            return 0

    monkeypatch.setattr(mod, "DATA", data)
    monkeypatch.setattr(mod, "EDGE_PATHS", [edge])
    monkeypatch.setattr(mod, "free_port", lambda: 8502)
    monkeypatch.setattr(mod, "wait_ready", lambda url, server: True)
    monkeypatch.setattr(mod, "subprocess", SimpleNamespace(
        Popen=Process, run=lambda *a, **kw: None, STDOUT=-2, TimeoutExpired=TimeoutError))
    mod.main()
    return opened


def test_profile_is_seeded_before_the_window_opens(tmp_path, monkeypatch):
    _old_profile(tmp_path)
    assert _run_main(load_launcher(), tmp_path, monkeypatch) == [("edge-profile-8502", True)]


def test_after_a_failed_copy_the_window_uses_a_fallback_profile_and_the_next_start_tries_again(tmp_path, monkeypatch):
    mod = load_launcher()
    _old_profile(tmp_path)

    def locked(source, target, **kw):
        raise PermissionError("file in use")

    with monkeypatch.context() as broken:
        broken.setattr(mod.shutil, "copytree", locked)
        broken.setattr(mod.time, "sleep", lambda s: None)
        assert _run_main(mod, tmp_path, monkeypatch) == [("edge-profile-8502-retry", False)]
    assert not (tmp_path / "SimLink" / "edge-profile-8502").exists()
    assert _run_main(mod, tmp_path, monkeypatch) == [("edge-profile-8502", True)]


def test_a_copy_that_fails_for_a_moment_succeeds_on_a_later_try(tmp_path, monkeypatch):
    mod = load_launcher()
    old = _old_profile(tmp_path)
    real, tries = mod.shutil.copytree, []

    def locked_twice(source, target, *args, **kw):
        if source == old:  # copytree calls itself for the sub-folders
            tries.append(1)
            if len(tries) < 3:
                raise PermissionError("file in use")
        return real(source, target, *args, **kw)

    monkeypatch.setattr(mod.shutil, "copytree", locked_twice)
    monkeypatch.setattr(mod.time, "sleep", lambda s: None)
    assert mod.seed_profile(8502, tmp_path / "SimLink") is True
    assert len(tries) == 3 and _tree(tmp_path / "SimLink" / STORAGE) == _tree(old)
    assert [p.name for p in (tmp_path / "SimLink").iterdir()] == ["edge-profile-8502"]


def test_the_start_that_loses_the_rename_counts_as_success(tmp_path, monkeypatch):
    mod = load_launcher()
    _old_profile(tmp_path)

    def other_start_was_first(source, target):
        (Path(target) / "Default").mkdir(parents=True)
        raise FileExistsError(str(target))

    monkeypatch.setattr(mod.os, "rename", other_start_was_first)
    monkeypatch.setattr(mod.time, "sleep", lambda s: None)
    assert mod.seed_profile(8502, tmp_path / "SimLink") is True
    assert [p.name for p in (tmp_path / "SimLink").iterdir()] == ["edge-profile-8502"]  # no leftover, nothing logged


@pytest.mark.parametrize("case", ["no old app", "profile there", "other port"])
def test_nothing_to_copy_is_not_a_failure(tmp_path, case):
    mod = load_launcher()
    if case != "no old app":
        _old_profile(tmp_path)
    if case == "profile there":
        (tmp_path / "SimLink" / "edge-profile-8502").mkdir(parents=True)
    assert mod.seed_profile(8503 if case == "other port" else 8502, tmp_path / "SimLink") is True
