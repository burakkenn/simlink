"""English texts of the app. Turkish is the source and the key; i18n/en.json is shared with the web UI."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "i18n" / "en.json"
LANGS = ("tr", "en")
HOLE = re.compile(r"\{([*@#~]?)([^{}]+)\}")
CONTEXT = re.compile(r" @@.*$")


@lru_cache(maxsize=1)
def entries() -> dict[str, str]:
    return {k: v for section in json.loads(PATH.read_text(encoding="utf-8")).values() for k, v in section.items()}


@lru_cache(maxsize=1)
def _patterns() -> list:
    out = []
    for key, en in entries().items():
        if "{" not in key or CONTEXT.search(key):
            continue
        source, last, holes = "", 0, []
        for m in HOLE.finditer(key):
            source += re.escape(key[last:m.start()]) + (r"(\d\S*?)" if m[1] == "#" else "(.+?)")
            holes.append((m[1], m[2]))
            last = m.end()
        out.append((len(HOLE.sub("", key)), re.compile(source + re.escape(key[last:]), re.S), holes, en))
    # a sentence that carries another one is opened first; then the most specific wins
    return sorted(out, key=lambda p: (not any(kind == "*" for kind, _ in p[2]), -p[0]))


def fill(text: str, params: dict) -> str:
    """{name} is replaced by its value; {name|one|many} picks the English word for that count (the Malzeme step's texts)."""
    def value(m):
        name, *forms = m[2].split("|")
        if name not in params:
            return m[0]
        return str(params[name]) if not forms else forms[0] if str(params[name]) == "1" else forms[1]
    return HOLE.sub(value, text)


def t(lang: str, key: str, **params) -> str:
    """The app's own text; params fill the {holes}."""
    plain = CONTEXT.sub("", key)
    return fill(entries().get(key, plain) if lang == "en" else plain, params)


@lru_cache(maxsize=4096)
def tr(lang: str, text: str) -> str:
    """A finished Turkish sentence (note, error): exact text first, then sentence pattern."""
    text = str(text)
    if lang != "en" or not text:
        return text
    if text in entries():
        return entries()[text]
    for _, rx, holes, en in _patterns():
        m = rx.fullmatch(text)
        if m:
            how = {"*": tr, "@": column, "~": decimal}
            return fill(en, {name: how[kind](lang, v) if kind in how else v
                             for (kind, name), v in zip(holes, m.groups())})
    return text


def column(lang: str, name: str) -> str:
    """Column names belong to the user's file; only the automatic "Sütun 3" is translated."""
    return tr(lang, name) if re.match(r"Sütun \d", str(name)) else name


def decimal(lang: str, number: str) -> str:
    """The Malzeme step's messages carry Turkish decimal commas."""
    return number.replace(",", ".") if lang == "en" else number
