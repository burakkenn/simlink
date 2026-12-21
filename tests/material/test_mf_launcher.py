import importlib.machinery
import importlib.util
from pathlib import Path

import pytest

pytest.skip("merged in Task 8", allow_module_level=True)

LAUNCHER = Path(__file__).resolve().parent.parent / "launcher.pyw"
_loader = importlib.machinery.SourceFileLoader("launcher", str(LAUNCHER))
_spec = importlib.util.spec_from_loader("launcher", _loader)
launcher = importlib.util.module_from_spec(_spec)
_loader.exec_module(launcher)


def test_server_cmd_exact():
    python = Path("py") / "python.exe"
    assert launcher.server_cmd(python, 8502) == [
        str(python), "-m", "uvicorn", "webapi.material.main:app",
        "--host", "127.0.0.1", "--port", "8502",
    ]


def test_wait_ready_returns_false_when_server_exited():
    class Dead:
        def poll(self):
            return 1

    assert launcher.wait_ready("http://127.0.0.1:1", Dead(), timeout=5.0) is False


def test_window_opens_maximized():
    args = launcher.window_args(Path("msedge.exe"), "http://127.0.0.1:8502", Path("p"))
    assert "--start-maximized" in args and "--app=http://127.0.0.1:8502" in args
    assert not any(a.startswith("--window-size") for a in args)
