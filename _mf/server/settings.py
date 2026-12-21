"""Persistent user settings (theme, language) stored as JSON."""
from __future__ import annotations

import json
import os
from pathlib import Path

THEMES = ("light", "dark")
LANGS = ("tr", "en")
DEFAULT = {"theme": "light", "lang": "tr"}


def default_path() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "MaterialFit" / "settings.json"


def load(path: Path) -> dict:
    """Every setting on its own: a missing or odd one (e.g. a file from before `lang`) takes its default."""
    out = dict(DEFAULT)
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return out
    if isinstance(data, dict):
        for key, allowed in (("theme", THEMES), ("lang", LANGS)):
            if data.get(key) in allowed:
                out[key] = data[key]
    return out


def save(path: Path, settings: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings), encoding="utf-8")
