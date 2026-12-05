from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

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
    opener = next(line for line in bat.splitlines() if "127.0.0.1:8602" in line and "start" in line.lower())
    assert "/api/health" in opener  # waits for the server, not a blind open


def test_window_opens_maximized():
    args = load_launcher().edge_args(Path("msedge.exe"), "http://127.0.0.1:8602", Path("prof"))
    assert args[:2] == ["msedge.exe", "--app=http://127.0.0.1:8602"]
    assert "--start-maximized" in args and not any(a.startswith("--window-size") for a in args)
    assert f"--user-data-dir={Path('prof')}" in args
