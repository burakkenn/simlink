"""Persistent user settings (theme, language, step) stored as JSON."""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path

THEMES = ("light", "dark")
LANGS = ("tr", "en")
BAYS = ("own", "ready")  # Simülasyon's first screen: Kendi parçan or Hazır numuneler
AI = ("on", "off")  # Yardımcı; off: nothing is sent anywhere
AI_WHO = ("chatgpt", "claude")  # which account answers
STEPS = ("mat", "sim")  # which step the app opens on: Malzeme or Simülasyon
DEFAULT = {"theme": "light", "lang": "tr", "step": "mat", "bay": "ready", "ai": "on", "ai_who": "chatgpt"}
_CHOICES = (("theme", THEMES), ("lang", LANGS), ("step", STEPS), ("bay", BAYS), ("ai", AI), ("ai_who", AI_WHO))
_FROM_MATERIALFIT = ("theme", "lang")
_LOCK = threading.RLock()  # the page may save two settings at the same moment


def _base() -> Path:
    return Path(os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local"))


def default_path() -> Path:
    return _base() / "SimLink" / "settings.json"


def materialfit_path() -> Path:
    """The settings file of the old stand-alone MaterialFit app (read only, never written)."""
    return _base() / "MaterialFit" / "settings.json"


def _read(path: Path) -> dict:
    try:
        with _LOCK:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def load(path: Path) -> dict:
    """Every setting on its own: a missing or odd one (e.g. a file from before `lang`) takes its default.

    theme and lang that SimLink's own file does not have are taken from the old MaterialFit file, if there
    is one. Once SimLink saves, its file has them and MaterialFit's is no longer looked at.
    """
    out = dict(DEFAULT)
    data = _read(path)
    old = None
    for key, allowed in _CHOICES:
        if data.get(key) in allowed:
            out[key] = data[key]
        elif key in _FROM_MATERIALFIT:
            old = _read(materialfit_path()) if old is None else old
            if old.get(key) in allowed:
                out[key] = old[key]
    return out


def save(path: Path, settings: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with _LOCK:
        path.write_text(json.dumps(settings), encoding="utf-8")


def change(path: Path, what: dict) -> dict:
    """Only these settings change; one that is saved at the same moment is kept."""
    with _LOCK:
        data = {**load(path), **what}
        save(path, data)
    return data
