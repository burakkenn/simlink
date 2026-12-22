import pytest

from simlink.session import MapdlUnavailable, start_mapdl


def _raises(exc):
    def launcher(**kw):
        raise exc
    return launcher


@pytest.fixture
def ansys_exe(tmp_path, monkeypatch):
    """An ANSYS program that is there, so the test also runs on a computer without ANSYS (GitHub)."""
    exe = tmp_path / "ANSYS261.exe"
    exe.write_bytes(b"")
    monkeypatch.setenv("SIMLINK_ANSYS_EXE", str(exe))


@pytest.mark.usefixtures("ansys_exe")
@pytest.mark.parametrize("exc", [RuntimeError("No license available (-5)"), TimeoutError("timed out")])
def test_start_failure_mentions_vpn(exc):
    with pytest.raises(MapdlUnavailable) as e:
        start_mapdl(timeout=1, launcher=_raises(exc))
    assert "VPN" in str(e.value)


@pytest.mark.usefixtures("ansys_exe")
def test_launcher_gets_timeout_and_cleanup():
    seen = {}

    def launcher(**kw):
        seen.update(kw)
        return "mapdl"

    assert start_mapdl(timeout=7, launcher=launcher) == "mapdl"
    assert seen["timeout"] == 7 and "start_timeout" not in seen and seen["cleanup_on_exit"] is True
    assert seen["exec_file"].endswith("ANSYS261.exe")


@pytest.mark.mapdl
def test_real_mapdl_roundtrip():
    mapdl = start_mapdl()
    try:
        mapdl.prep7()
        mapdl.et(1, "PLANE183")
        assert mapdl.version >= 26.1
    finally:
        mapdl.exit()


def _install(root, *versions):
    for v in versions:
        exe = root / f"v{v}" / "ANSYS" / "bin" / "winx64" / f"ANSYS{v}.exe"
        exe.parent.mkdir(parents=True)
        exe.write_bytes(b"")
    return root


def test_find_exec_takes_the_newest_installed_version(tmp_path):
    from simlink.session import find_exec
    root = _install(tmp_path, 251, 261, 242)
    assert find_exec(env={}, root=root) == str(root / "v261" / "ANSYS" / "bin" / "winx64" / "ANSYS261.exe")


def test_find_exec_env_wins(tmp_path):
    from simlink.session import find_exec
    exe = tmp_path / "baska" / "ANSYS999.exe"
    exe.parent.mkdir()
    exe.write_bytes(b"")
    assert find_exec(env={"SIMLINK_ANSYS_EXE": str(exe)}, root=_install(tmp_path / "r", 261)) == str(exe)


def test_find_exec_missing_gives_turkish_message(tmp_path):
    from simlink.session import find_exec
    with pytest.raises(MapdlUnavailable, match="ANSYS bulunamadı.*SIMLINK_ANSYS_EXE"):
        find_exec(env={}, root=tmp_path)
    with pytest.raises(MapdlUnavailable, match="SIMLINK_ANSYS_EXE"):
        find_exec(env={"SIMLINK_ANSYS_EXE": str(tmp_path / "yok.exe")}, root=_install(tmp_path / "r", 261))


def test_missing_ansys_fails_before_the_launcher(monkeypatch):
    import simlink.session as s
    monkeypatch.setattr(s, "find_exec", lambda: (_ for _ in ()).throw(MapdlUnavailable("ANSYS bulunamadı.")))
    called = []
    with pytest.raises(MapdlUnavailable, match="bulunamadı"):
        start_mapdl(timeout=1, launcher=lambda **kw: called.append(kw))
    assert called == []
