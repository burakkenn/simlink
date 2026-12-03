"""Starting MAPDL with a clear Turkish error when the license (İTÜ VPN) is missing."""
from __future__ import annotations

from ansys.mapdl.core import launch_mapdl

from simlink import cleanup

EXEC_FILE = r"C:\Program Files\ANSYS Inc\v261\ANSYS\bin\winx64\ANSYS261.exe"


class MapdlUnavailable(RuntimeError):
    """MAPDL could not be started; the message is meant for the user."""


def start_mapdl(timeout: float = 120.0, launcher=launch_mapdl, kill_children=cleanup.kill_ansys_children):
    """Launch a local MAPDL over gRPC. Any failure becomes MapdlUnavailable."""
    try:
        m = launcher(exec_file=EXEC_FILE, additional_switches="-smp", timeout=timeout,
                     cleanup_on_exit=True, loglevel="ERROR")
    except Exception as exc:  # noqa: BLE001 — PyMAPDL raises many types for license/start problems
        try:
            kill_children()  # PyMAPDL leaves a half-started ANSYS running (e.g. no license)
        except Exception:  # noqa: BLE001
            pass
        raise MapdlUnavailable(
            "ANSYS başlatılamadı. İTÜ VPN açık mı? VPN açıksa lisans sunucusuna ulaşılamıyor "
            f"olabilir. Ayrıntı: {type(exc).__name__}: {exc}") from exc
    proc = getattr(m, "_mapdl_process", None)
    if getattr(proc, "pid", None):
        cleanup.record_pid(proc.pid, cleanup.PID_FILE)  # launcher closes it if the app is killed
    return m


def mapdl_available(timeout: float = 120.0) -> tuple[bool, str]:
    """Quick check before a study: start and close MAPDL once."""
    try:
        m = start_mapdl(timeout)
    except MapdlUnavailable as exc:
        return False, str(exc)
    try:
        return True, f"ANSYS {m.version} hazır."
    finally:
        m.exit()
