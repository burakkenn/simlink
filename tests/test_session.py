import pytest

from simlink.session import MapdlUnavailable, start_mapdl


def _raises(exc):
    def launcher(**kw):
        raise exc
    return launcher


@pytest.mark.parametrize("exc", [RuntimeError("No license available (-5)"), TimeoutError("timed out")])
def test_start_failure_mentions_vpn(exc):
    with pytest.raises(MapdlUnavailable) as e:
        start_mapdl(timeout=1, launcher=_raises(exc))
    assert "VPN" in str(e.value)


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
