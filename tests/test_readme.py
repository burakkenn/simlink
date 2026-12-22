"""README.md (English) and README.tr.md (Turkish) must say the same thing: same sections, tables, numbers,
commands and pictures, and no dead local link. They describe one product with two steps. The wording itself is
not checked."""
import re
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EN, TR = ((ROOT / f).read_text(encoding="utf-8") for f in ("README.md", "README.tr.md"))
# the pages the READMEs lead to: their local links are checked too
PAGES = ["README.md", "README.tr.md", "validation/README.md", "validation/material/README.md",
         "validation/material/robust/README.md", "docs/veri/AP50/README.md"]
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


@pytest.mark.parametrize("page", PAGES)
def test_local_links_and_pictures_exist(page):
    text = (ROOT / page).read_text(encoding="utf-8")
    anchors = {slug(h) for h in re.findall(r"^#+ (.*)$", prose(text), re.M)}
    for t in re.findall(r"\]\(([^)]+)\)", prose(text)) + re.findall(r'src="([^"]+)"', text):
        if t.startswith("#"):
            assert t[1:] in anchors, t
        elif not t.startswith("http"):
            assert ((ROOT / page).parent / t).exists(), t


@pytest.mark.parametrize("text", [EN, TR], ids=["README.md", "README.tr.md"])
def test_contents_line_lists_every_section(text):
    line = re.search(r"^\*\*(?:Contents|İçindekiler):\*\*(.*?)\n\n", text, re.M | re.S)[1]
    assert re.findall(r"\(#([^)]+)\)", line) == [slug(h) for h in re.findall(r"^## (.*)$", prose(text), re.M)]


@pytest.mark.parametrize("text", [EN, TR], ids=["README.md", "README.tr.md"])
def test_headings_have_their_own_anchor(text):
    """The Material and the Simulation step have similar parts; GitHub numbers a repeated anchor."""
    slugs = [slug(h) for h in re.findall(r"^#+ (.*)$", prose(text), re.M)]
    assert len(slugs) == len(set(slugs))


@pytest.mark.parametrize("text", [EN, TR], ids=["README.md", "README.tr.md"])
def test_one_product(text):
    """The Material step was a separate app; its name is left only in the history note."""
    assert text.count("MaterialFit") == 1
    assert text.count("git clone") == 1
    assert not re.search(r"companion|sibling|kardeş proje|setup_env", text, re.I)


def test_material_validation_moved_in():
    """Comparison with the laboratory, datasets and weak spots of the Material step, with their own pictures."""
    for text, dot in ((EN, "."), (TR, ",")):
        for doi in ("6778336", "10820299", "11393042", "17486793", "21239964", "14609769"):
            assert f"zenodo.{doi}" in text
        assert "`B_01`, `B_02`" in text and f"0{dot}04" in text and f"2{dot}9" in text
        for f in ("validation/material/README.md", "validation/material/robust/README.md"):
            assert f"]({f})" in text
    assert "docs/img/material/screenshot.png" in EN and "docs/img/material/validation-errors.png" in EN
