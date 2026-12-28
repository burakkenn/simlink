"""Store for uploaded tables: recent ones in memory, and (when configured) on disk.

The disk copy lets a saved work be reopened after a page reload or a server restart.
"""
from __future__ import annotations

import pickle
import re
import threading
import uuid
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from materialfit.notes import InputError

MAX_ENTRIES = 60  # in memory: two full sets of 30 specimens
MAX_DISK = 300    # on disk: older files are deleted
_ID = re.compile(r"^[0-9a-f]{32}$")
# the file is there (locked, damaged): its own field, because the page drops a work whose file is missing ("file")
READ_FIELD = "read"
READ_FAILED = "Dosya okunamadı: başka bir program kullanıyor olabilir. Yeniden dene; olmazsa dosyayı tekrar yükle."


@dataclass
class Entry:
    df: pd.DataFrame
    name: str
    is_sample: bool


_entries: "OrderedDict[str, Entry]" = OrderedDict()
_lock = threading.RLock()  # requests run side by side
_dir: Path | None = None


def configure(directory) -> None:
    """Folder for the disk copies; None keeps tables in memory only."""
    global _dir
    _dir = Path(directory) if directory is not None else None


def _remember(file_id: str, entry: Entry) -> None:
    with _lock:
        _entries[file_id] = entry
        while len(_entries) > MAX_ENTRIES:
            _entries.popitem(last=False)


def _save(file_id: str, entry: Entry) -> None:
    if _dir is None or entry.df is None:
        return
    try:
        _dir.mkdir(parents=True, exist_ok=True)
        with open(_dir / f"{file_id}.pkl", "wb") as f:
            pickle.dump({"df": entry.df, "name": entry.name, "is_sample": entry.is_sample}, f)
        files = sorted(_dir.glob("*.pkl"), key=lambda q: q.stat().st_mtime)
        for old in files[:-MAX_DISK]:
            old.unlink(missing_ok=True)
    except OSError:
        pass  # the disk copy is a convenience; the upload itself still works


def put(df: pd.DataFrame, name: str, is_sample: bool) -> str:
    file_id = uuid.uuid4().hex
    entry = Entry(df, name, is_sample)
    _remember(file_id, entry)
    _save(file_id, entry)
    return file_id


def get(file_id: str) -> Entry:
    with _lock:
        if file_id in _entries:
            _entries.move_to_end(file_id)  # in use: evict others first
            return _entries[file_id]
    if _dir is not None and _ID.match(file_id):
        try:
            with open(_dir / f"{file_id}.pkl", "rb") as f:
                d = pickle.load(f)  # only files this server wrote itself, named by their own id
            entry = Entry(d["df"], d["name"], d["is_sample"])
            _remember(file_id, entry)
            return entry
        except FileNotFoundError:
            pass
        except Exception as exc:  # noqa: BLE001 — a damaged pickle can raise anything
            raise InputError(READ_FAILED, READ_FIELD) from exc
    raise InputError("Dosya bulunamadı, tekrar yükle.", "file")
