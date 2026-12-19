"""How result and size names are shown to people: kt_net -> K with "t,net" set small below.

The list lives in i18n/symbols.json, shared with the web UI. results.csv keeps the short names.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from html import escape
from pathlib import Path

from simlink import i18n

PATH = Path(__file__).resolve().parent.parent / "i18n" / "symbols.json"


@lru_cache(maxsize=1)
def table() -> dict[str, tuple[str, str, str]]:
    raw = json.loads(PATH.read_text(encoding="utf-8"))
    return {k: tuple(v) for k, v in raw.items() if k != "_"}


@lru_cache(maxsize=1)
def _pattern() -> re.Pattern:
    keys = sorted(table(), key=len, reverse=True)
    return re.compile(r"(?<![\w])(" + "|".join(re.escape(k) for k in keys) + r")(?![\w])")


def _word(lang: str, s: str) -> str:
    if not s.strip():
        return s
    lead = s[: len(s) - len(s.lstrip())]
    return lead + i18n.t(lang, s.strip())


def segments(text: str, lang: str = "tr") -> list[tuple[str, bool]]:
    """The text in pieces; True marks a piece set small below the line."""
    out: list[tuple[str, bool]] = []
    last = 0
    for m in _pattern().finditer(text):
        if m.start() > last:
            out.append((text[last:m.start()], False))
        base, sub, after = table()[m[1]]
        out.append((_word(lang, base), False))
        if sub:
            out.append((_word(lang, sub), True))
        if after:
            out.append((_word(lang, after), False))
        last = m.end()
    if last < len(text):
        out.append((text[last:], False))
    return [(s, b) for s, b in out if s]


def html(text: str, lang: str = "tr") -> str:
    return "".join(f"<sub>{escape(s)}</sub>" if small else escape(s) for s, small in segments(text, lang))


def mathtext(text: str, lang: str = "tr") -> str:
    """For matplotlib labels: the small pieces as mathtext subscripts."""
    def sub(s: str) -> str:
        return "$_{\\mathregular{" + s.replace("\\", "").replace("$", "").replace(",", "{,}").replace(" ", "\\ ") + "}}$"
    return "".join(sub(s) if small else s.replace("$", r"\$") for s, small in segments(text, lang))
