"""SimLink'i kendi penceresinde açar (konsol penceresi yok).

1. SimLink sunucusunu (FastAPI) arka planda, görünmez başlatır.
2. Hazır olunca Edge'i "uygulama modu"nda açar (sekme ve adres çubuğu yok).
3. Pencere kapanınca sunucuyu ve bu pencerenin açtığı ANSYS'i de kapatır.
"""
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get("LOCALAPPDATA", ROOT)) / "SimLink"
LOG = DATA / "launcher.log"
NO_WINDOW = 0x08000000  # CREATE_NO_WINDOW
EDGE_PATHS = [
    Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe",
    Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Microsoft/Edge/Application/msedge.exe",
]


def _in_use(port: int) -> bool:
    """True if anything (e.g. an older SimLink window) already answers on this port."""
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", port)) == 0


def free_port(preferred: int = 8502) -> int:
    """8502 was MaterialFit's port: the browser keeps its recent works under that address."""
    for port in [preferred] + list(range(8503, 8700)):
        if _in_use(port):
            continue
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError("Boş port bulunamadı.")


def wait_ready(url: str, server: subprocess.Popen, timeout: float = 60.0) -> bool:
    """Wait for OUR server; give up at once if it exited (so we never show someone else's)."""
    end = time.time() + timeout
    while time.time() < end:
        if server.poll() is not None:
            return False
        try:
            with urllib.request.urlopen(url + "/api/health", timeout=2) as r:
                if r.status == 200:
                    return True
        except OSError:
            time.sleep(0.4)
    return False


def server_cmd(python: Path, port: int) -> list[str]:
    """FastAPI server; 127.0.0.1 only, never the local network."""
    return [str(python), "-m", "uvicorn", "webapi.main:app", "--host", "127.0.0.1", "--port", str(port)]


def edge_args(edge: Path, url: str, profile: Path) -> list[str]:
    """The SimLink window: an Edge app window, always opened maximized (not F11 full screen)."""
    return [str(edge), f"--app={url}", f"--user-data-dir={profile}", "--start-maximized",
            "--no-first-run", "--no-default-browser-check"]


def seed_profile(port: int, data: Path) -> bool:
    """Once: give the new window the browser storage of the old MaterialFit window (its recent works).

    Storage belongs to the port and the Edge profile folder together, so only for 8502 and only while SimLink
    has no profile for it yet. Copy only: the old folder is never changed. A failure never stops the app.

    False only when the copy still fails after three tries. The caller then opens this one session on a
    fallback profile (…-retry), so the real one stays absent and the next start copies again. Works made
    during such a session stay in the fallback profile; that is accepted.
    """
    name = "edge-profile-8502"
    storage = Path("Default") / "Local Storage"
    old = data.parent / "MaterialFit" / name / storage
    new = data / name
    if port != 8502 or new.exists() or not old.is_dir():
        return True
    for attempt in range(3):
        if attempt:
            time.sleep(0.5)  # an antivirus or a closing Edge may hold a file for a moment
        half = None
        try:
            data.mkdir(parents=True, exist_ok=True)
            # copied beside the target and renamed, so a half copy never counts as done
            half = Path(tempfile.mkdtemp(prefix=name + ".tmp-", dir=data))
            shutil.copytree(old, half / storage)
            os.rename(half, new)
            return True
        except Exception:  # noqa: BLE001 — the window must open even without the old works
            if half is not None:
                shutil.rmtree(half, ignore_errors=True)
            if new.exists():  # another start got there first
                return True
            error = traceback.format_exc()
    try:
        with open(data / LOG.name, "a", encoding="utf-8") as log:
            log.write(f"Could not copy the old MaterialFit storage from {old}\n{error}")
    except OSError:
        pass
    return False


def message(text: str) -> None:
    """A small window; in the language the user chose in the app."""
    import ctypes
    try:
        sys.path.insert(0, str(ROOT))
        from simlink import i18n
        from webapi import settings
        text = i18n.tr(settings.load(DATA / "settings.json")["lang"], text)
    except Exception:  # noqa: BLE001 — the message itself matters more than its language
        pass
    ctypes.windll.user32.MessageBoxW(None, text, "SimLink", 0x10)


def main() -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    port = free_port()
    url = f"http://127.0.0.1:{port}"
    python = ROOT / ".venv" / "Scripts" / "python.exe"
    pid_file = DATA / f"mapdl-{port}.pids"  # ANSYS processes started by this window's server
    env = dict(os.environ, SIMLINK_PID_FILE=str(pid_file))
    server = subprocess.Popen(
        server_cmd(python, port),
        cwd=ROOT, creationflags=NO_WINDOW, env=env,
        stdout=open(DATA / "server.log", "w", encoding="utf-8"), stderr=subprocess.STDOUT,
    )
    try:
        if not wait_ready(url, server):
            message("SimLink başlatılamadı. Ayrıntı: " + str(DATA / "server.log"))
            return
        edge = next((p for p in EDGE_PATHS if p.exists()), None)
        if edge is None:
            import webbrowser
            webbrowser.open(url)
            server.wait()
            return
        # own profile per port: Edge would otherwise hand a 2nd window to the running copy and exit at once
        profile = f"edge-profile-{port}" if seed_profile(port, DATA) else f"edge-profile-{port}-retry"
        window = subprocess.Popen(edge_args(edge, url, DATA / profile))
        window.wait()  # returns when the SimLink window is closed
    finally:
        # kill the server with its whole process tree: an ANSYS still starting up (not yet
        # recorded) is a child of the server and goes with it
        subprocess.run(["taskkill", "/PID", str(server.pid), "/T", "/F"],
                       capture_output=True, creationflags=NO_WINDOW)
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()
        # a solve cut short by closing the window leaves ANSYS running: close it too
        sys.path.insert(0, str(ROOT))
        from simlink.cleanup import kill_recorded, sweep
        kill_recorded(pid_file)
        sweep()  # and the temp folder that ANSYS could not remove itself


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001 — no console, so log and show
        DATA.mkdir(parents=True, exist_ok=True)
        LOG.write_text(traceback.format_exc(), encoding="utf-8")
        message("SimLink açılırken hata oluştu. Ayrıntı: " + str(LOG))
        sys.exit(1)
