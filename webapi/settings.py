"""Persistent user settings (theme) stored as JSON."""
from __future__ import annotations

import json
import os
from pathlib import Path

THEMES = ("light", "dark")
DEFAULT = {"theme": "light"}


def default_path() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "SimLink" / "settings.json"


def load(path: Path) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("theme") in THEMES:
            return {"theme": data["theme"]}
    except (OSError, ValueError):
        pass
    return dict(DEFAULT)


def save(path: Path, settings: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings), encoding="utf-8")
