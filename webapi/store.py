"""Uploaded files of this server session: file_id -> saved path (recent ones only)."""
from __future__ import annotations

import uuid
from collections import OrderedDict
from pathlib import Path

MAX_ENTRIES = 20

_entries: "OrderedDict[str, Path]" = OrderedDict()


def put(path: Path) -> str:
    file_id = uuid.uuid4().hex
    _entries[file_id] = Path(path)
    while len(_entries) > MAX_ENTRIES:
        _entries.popitem(last=False)
    return file_id


def get(file_id: str) -> Path:
    try:
        return _entries[file_id]
    except KeyError:
        raise ValueError("Dosya bulunamadı, tekrar yükle.") from None
