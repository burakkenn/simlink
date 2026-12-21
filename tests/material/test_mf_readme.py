"""README.md (English) and README.tr.md (Turkish) must say the same thing: same sections, tables, numbers,
commands and pictures, and no dead local link. The wording itself is not checked."""
import re
from collections import Counter
from pathlib import Path

import pytest

pytest.skip("merged in Task 9", allow_module_level=True)

import pytest

ROOT = Path(__file__).resolve().parents[1]
EN, TR = ((ROOT / f).read_text(encoding="utf-8") for f in ("README.md", "README.tr.md"))
BLOCK = re.compile(r"^```(\w*)\n(.*?)^```", re.M | re.S)


def prose(text):
    return BLOCK.sub("", text)


def structure(text):
    """Headings (level), table rows (number of cells) and list items, in order."""
    out = []
    for line in prose(text).splitlines():
        if m := re.match(r"(#+) ", line):
            out.append(m[1])
        elif line.startswith("|"):
            out.append("row " + str(len(re.findall(r"(?<!\\)\|", line))))
        elif re.match(r"\s*(-|\d+\.) ", line):
            out.append("item")
    return out


def numbers(text):
    """The numbers of every section; a decimal comma counts as a point."""
    parts = re.split(r"^#+ .*$", prose(text), flags=re.M)
    return [Counter(n.replace(",", ".") for n in re.findall(r"\d+(?:[.,]\d+)?", p)) for p in parts]


def slug(heading):
    """GitHub's anchor of a heading."""
    return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")


def test_language_switch_is_on_top():
    assert EN.startswith("**English** | [Türkçe](README.tr.md)\n")
    assert TR.startswith("[English](README.md) | **Türkçe**\n")


def test_same_structure():
    assert structure(TR) == structure(EN)


def test_same_numbers():
    for i, (en, tr) in enumerate(zip(numbers(EN), numbers(TR), strict=True)):
        assert tr == en, f"section {i}: only in English {dict(en - tr)}, only in Turkish {dict(tr - en)}"


def test_same_commands():
    en, tr = ([b for b in BLOCK.findall(t) if b[0]] for t in (EN, TR))
    assert en and tr == en


def test_same_pictures_in_the_right_language():
    en, tr = (re.findall(r"!\[[^]]+\]\(([^)]+)\)", t) for t in (EN, TR))
    assert en and tr == [p.replace(".png", ".tr.png") for p in en]


@pytest.mark.parametrize("text", [EN, TR], ids=["README.md", "README.tr.md"])
def test_local_links_and_pictures_exist(text):
    anchors = {slug(h) for h in re.findall(r"^#+ (.*)$", prose(text), re.M)}
    for t in re.findall(r"\]\(([^)]+)\)", prose(text)) + re.findall(r'src="([^"]+)"', text):
        if t.startswith("#"):
            assert t[1:] in anchors, t
        elif not t.startswith("http"):
            assert (ROOT / t).exists(), t
