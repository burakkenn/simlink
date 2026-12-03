"""Remember which ANSYS processes SimLink started, so the launcher can close leftovers.

Kept free of heavy imports: the launcher calls this while closing.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

# the launcher gives each app window its own file (SIMLINK_PID_FILE), so closing one window
# never touches another window's ANSYS
PID_FILE = Path(os.environ.get("SIMLINK_PID_FILE") or
                Path(os.environ.get("LOCALAPPDATA", Path.home())) / "SimLink" / "mapdl.pids")
IMAGE = "ANSYS261.exe"
NO_WINDOW = 0x08000000


def record_pid(pid: int, path: Path | None = None) -> None:
    path = Path(path or PID_FILE)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(f"{int(pid)}\n")


def forget_pid(pid: int, path: Path | None = None) -> None:
    """ANSYS closed normally: drop its PID so a later reuse of the number is never killed."""
    path = Path(path or PID_FILE)
    if not path.exists():
        return
    keep = [s for s in path.read_text(encoding="utf-8").split() if s.isdigit() and int(s) != int(pid)]
    path.write_text("".join(f"{s}\n" for s in keep), encoding="utf-8")


def kill_ansys_children() -> None:
    """Kill ANSYS processes this Python process spawned (PyMAPDL leaves them on a failed connect)."""
    import psutil
    for child in psutil.Process().children(recursive=True):
        try:
            if child.name().lower() == IMAGE.lower():
                child.kill()
        except psutil.Error:
            pass


def _is_ansys(pid: int) -> bool:
    """True only if this PID still belongs to ANSYS (a PID can be reused by another program)."""
    out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FI", f"IMAGENAME eq {IMAGE}", "/NH"],
                         capture_output=True, text=True, errors="replace",
                         creationflags=NO_WINDOW).stdout
    return IMAGE.lower() in out.lower()


def _kill(pid: int) -> None:
    subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, creationflags=NO_WINDOW)


def kill_recorded(path: Path | None = None, is_ansys=_is_ansys, kill=_kill) -> int:
    """Kill recorded PIDs that are still ANSYS; forget the list. Returns how many were killed."""
    path = Path(path or PID_FILE)
    if not path.exists():
        return 0
    pids = [int(s) for s in path.read_text(encoding="utf-8").split() if s.isdigit()]
    n = 0
    for pid in pids:
        if is_ansys(pid):
            kill(pid)
            n += 1
    path.unlink(missing_ok=True)
    return n
