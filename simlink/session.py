"""Starting MAPDL with a clear Turkish error when the license (İTÜ VPN) is missing."""
from __future__ import annotations

import os
import re
from pathlib import Path

from ansys.mapdl.core import launch_mapdl

from simlink import cleanup

ANSYS_ROOT = Path(r"C:\Program Files\ANSYS Inc")
ENV_EXE = "SIMLINK_ANSYS_EXE"  # set this to use another ANSYS than the newest one installed


class MapdlUnavailable(RuntimeError):
    """MAPDL could not be started; the message is meant for the user."""


def find_exec(env=os.environ, root: Path = ANSYS_ROOT) -> str:
    """The MAPDL program: SIMLINK_ANSYS_EXE if set, else the newest vNNN under the ANSYS folder."""
    if env.get(ENV_EXE):
        exe = Path(env[ENV_EXE])
        if not exe.is_file():
            raise MapdlUnavailable(f"{ENV_EXE} ile verilen ANSYS programı bulunamadı: {exe}")
        return str(exe)
    found = []
    for d in root.glob("v*") if root.is_dir() else []:
        if re.fullmatch(r"v\d+", d.name):
            exe = d / "ANSYS" / "bin" / "winx64" / f"ANSYS{d.name[1:]}.exe"
            if exe.is_file():
                found.append((int(d.name[1:]), exe))
    if not found:
        raise MapdlUnavailable(f"ANSYS bulunamadı ({root} altında). Başka bir yere kuruluysa {ENV_EXE} "
                               "ortam değişkenine ANSYSnnn.exe dosyasının tam yolunu yaz.")
    return str(max(found)[1])


def start_mapdl(timeout: float = 120.0, launcher=launch_mapdl, kill_children=cleanup.kill_ansys_children):
    """Launch a local MAPDL over gRPC. Any failure becomes MapdlUnavailable."""
    exe = find_exec()  # a missing ANSYS is not a VPN problem: say so before trying
    try:
        cleanup.sweep()  # what killed runs left in the temp folder, before this one needs the space
    except Exception:  # noqa: BLE001 — tidying up must never cost a run
        pass
    try:
        m = launcher(exec_file=exe, additional_switches="-smp", timeout=timeout,
                     cleanup_on_exit=True, remove_temp_dir_on_exit=True, loglevel="ERROR")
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
        try:
            cleanup.remember_folder(m.directory, proc.pid)
        except Exception:  # noqa: BLE001 — then its folder is only removed when it closes normally
            pass
    return m


def close_mapdl(mapdl) -> None:
    try:
        mapdl.exit()
    except Exception:  # noqa: BLE001
        pass
    pid = getattr(getattr(mapdl, "_mapdl_process", None), "pid", None)
    if pid:
        cleanup.forget_pid(pid, cleanup.PID_FILE)  # closed cleanly: never kill this PID later


def mapdl_available(timeout: float = 120.0) -> tuple[bool, str]:
    """Quick check before a study: start and close MAPDL once."""
    try:
        m = start_mapdl(timeout)
    except MapdlUnavailable as exc:
        return False, str(exc)
    try:
        return True, f"ANSYS {m.version} hazır."
    finally:
        close_mapdl(m)
