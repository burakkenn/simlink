"""Remember which ANSYS processes and temp folders SimLink started, so leftovers can be closed and removed.

Kept free of heavy imports: the launcher calls this while closing.
"""
from __future__ import annotations

import csv
import os
import re
import shutil
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path

# the launcher gives each app window its own file (SIMLINK_PID_FILE), so closing one window
# never touches another window's ANSYS
PID_FILE = Path(os.environ.get("SIMLINK_PID_FILE") or
                Path(os.environ.get("LOCALAPPDATA", Path.home())) / "SimLink" / "mapdl.pids")
NO_WINDOW = 0x08000000
# one small file per temp folder: the process that uses the folder, when the folder was made, the folder. Kept
# outside the folders, so a folder that could only be removed in part is still known
RECORDS = Path(tempfile.gettempdir()) / "simlink-folders"
WORK = "simlink-work-"
OLD = "-old"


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


def _ansys_name(name: str) -> bool:
    """ANSYS261.exe or another version's, or the program SIMLINK_ANSYS_EXE names."""
    own = os.environ.get("SIMLINK_ANSYS_EXE")
    return bool(re.fullmatch(r"ansys\d+\.exe", name, re.I)) or bool(own) and Path(own).name.lower() == name.lower()


def kill_ansys_children() -> None:
    """Kill ANSYS processes this Python process spawned (PyMAPDL leaves them on a failed connect)."""
    import psutil
    for child in psutil.Process().children(recursive=True):
        try:
            if _ansys_name(child.name()):
                child.kill()
        except psutil.Error:
            pass


def _is_ansys(pid: int) -> bool:
    """True only if this PID still belongs to ANSYS (a PID can be reused by another program)."""
    out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
                         capture_output=True, text=True, errors="replace",
                         creationflags=NO_WINDOW).stdout
    return any(row and _ansys_name(row[0]) for row in csv.reader(out.splitlines()))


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


def _ours(folder: Path) -> bool:
    """Only folders right in the temp folder, with PyMAPDL's name or ours, may ever be removed."""
    def same(p):
        return os.path.normcase(os.path.abspath(p))
    return same(folder.parent) == same(tempfile.gettempdir()) and folder.name.startswith(("ansys_", WORK))


def _made(folder: Path) -> int | None:
    """When the folder was made (a rename keeps it): tells it from a later one with the same name. None: no folder."""
    try:
        st = folder.stat()
    except OSError:
        return None
    return getattr(st, "st_birthtime_ns", st.st_ctime_ns)


def remember_folder(folder: Path, pid: int) -> None:
    """This process works in this temp folder: sweep() removes the folder once the process is gone."""
    folder = Path(folder)
    made = _made(folder)
    if made is None or not _ours(folder):
        return
    RECORDS.mkdir(parents=True, exist_ok=True)
    (RECORDS / folder.name).write_text(f"{int(pid)}\n{made}\n{folder}\n", encoding="utf-8")


def running_pids() -> set[int] | None:
    """Every process running now; None if the list cannot be trusted."""
    try:
        out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, errors="replace",
                             creationflags=NO_WINDOW).stdout
    except OSError:
        return None
    pids = {int(row[1]) for row in csv.reader(out.splitlines()) if len(row) > 1 and row[1].isdigit()}
    return pids if os.getpid() in pids else None


def _remove(folder: Path, made: int | None) -> bool:
    """Remove the folder made at that moment unless something still uses it. True once nothing is left of it."""
    old = folder.with_name(folder.name + OLD)
    if _made(folder) == made is not None:
        try:
            folder.rename(old)  # Windows refuses this while any file in it is open: then it stays whole
        except OSError:
            return False
    if _made(old) == made is not None:
        shutil.rmtree(old, ignore_errors=True)
        return _made(old) != made
    return True


def sweep(alive=None) -> int:
    """Remove the temp folders of runs that ended without doing it (killed, crashed, a file still locked).

    An ANSYS folder can hold many GB. Only recorded folders are looked at, and only when their process is gone."""
    known = []
    for record in RECORDS.iterdir() if RECORDS.is_dir() else []:
        try:
            pid, made, folder = record.read_text(encoding="utf-8").splitlines()[:3]
            known.append((record, int(pid), int(made), Path(folder)))
        except (OSError, ValueError):
            continue  # one bad record must not keep the others
    pids = (alive or running_pids)() if known else None  # after reading: a run that starts now is never taken for dead
    if pids is None:
        return 0
    n = 0
    for record, pid, made, folder in known:
        if pid in pids or not _ours(folder):
            continue
        there = made in (_made(folder), _made(folder.with_name(folder.name + OLD)))
        if _remove(folder, made):
            try:
                record.unlink(missing_ok=True)
            except OSError:
                pass
            n += there
    return n


@contextmanager
def work_dir():
    """A temp folder for a long run. Unlike TemporaryDirectory, it is also removed (later) if the run is killed."""
    folder = Path(tempfile.mkdtemp(prefix=WORK))
    remember_folder(folder, os.getpid())
    try:
        yield folder
    finally:
        if _remove(folder, _made(folder)):
            (RECORDS / folder.name).unlink(missing_ok=True)
