"""MaterialFit'i kendi penceresinde açar (konsol penceresi yok).

1. FastAPI/uvicorn sunucusunu arka planda, görünmez başlatır.
2. Hazır olunca Edge'i "uygulama modu"nda açar (sekme ve adres çubuğu yok).
3. Pencere kapanınca sunucuyu da kapatır.
"""
import os
import socket
import subprocess
import sys
import time
import traceback
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get("LOCALAPPDATA", ROOT)) / "MaterialFit"
LOG = DATA / "launcher.log"
NO_WINDOW = 0x08000000  # CREATE_NO_WINDOW
EDGE_PATHS = [
    Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe",
    Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Microsoft/Edge/Application/msedge.exe",
]


def _in_use(port: int) -> bool:
    """True if anything (e.g. an older MaterialFit window) already answers on this port."""
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", port)) == 0


def free_port(preferred: int = 8502) -> int:
    for port in [preferred] + list(range(8503, 8600)):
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
    """Command that starts the FastAPI server; 127.0.0.1 = only this PC, not the local network."""
    return [str(python), "-m", "uvicorn", "server.main:app", "--host", "127.0.0.1", "--port", str(port)]


def window_args(edge: Path, url: str, profile: Path) -> list[str]:
    """Edge app window, maximized (title bar and taskbar stay visible).

    Own profile per port: Edge would otherwise hand a 2nd window to the running copy and exit at once.
    """
    return [str(edge), f"--app={url}", f"--user-data-dir={profile}", "--start-maximized",
            "--no-first-run", "--no-default-browser-check"]


def message(text: str) -> None:
    """A small window; in the language the user chose in the app."""
    import ctypes
    try:
        sys.path.insert(0, str(ROOT))
        from server import i18n, settings
        text = i18n.tr(settings.load(DATA / "settings.json")["lang"], text)
    except Exception:  # noqa: BLE001 — the message itself matters more than its language
        pass
    ctypes.windll.user32.MessageBoxW(None, text, "MaterialFit", 0x10)


def main() -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    port = free_port()
    url = f"http://127.0.0.1:{port}"
    python = ROOT / ".venv" / "Scripts" / "python.exe"
    server = subprocess.Popen(
        server_cmd(python, port),
        cwd=ROOT, creationflags=NO_WINDOW,
        stdout=open(DATA / "server.log", "w", encoding="utf-8"), stderr=subprocess.STDOUT,
    )
    try:
        if not wait_ready(url, server):
            message("MaterialFit başlatılamadı. Ayrıntı: " + str(DATA / "server.log"))
            return
        edge = next((p for p in EDGE_PATHS if p.exists()), None)
        if edge is None:
            import webbrowser
            webbrowser.open(url)
            server.wait()
            return
        window = subprocess.Popen(window_args(edge, url, DATA / f"edge-profile-{port}"))
        window.wait()  # returns when the MaterialFit window is closed
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001 — no console, so log and show
        DATA.mkdir(parents=True, exist_ok=True)
        LOG.write_text(traceback.format_exc(), encoding="utf-8")
        message("MaterialFit açılırken hata oluştu. Ayrıntı: " + str(LOG))
        sys.exit(1)
