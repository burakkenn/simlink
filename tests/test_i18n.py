"""Both languages are complete: a new Turkish text without its English fails here, by name."""
import ast
import importlib.util
import json
import re
from pathlib import Path

import pytest

from simlink import i18n, pictures, report
from simlink.history import run_label
from simlink.templates.flat import FlatTensileTemplate
from simlink.templates.notched import NotchedTemplate
from simlink.templates.tensile import TensileTemplate
from test_api import _flat_run, _notched_run, _tensile_run, fake_client, wait_done  # noqa: F401 — fixture

ROOT = Path(__file__).resolve().parent.parent
MATERIALFIT = Path(importlib.util.find_spec("materialfit").origin).parent
TURKISH = re.compile(r"[çğıöşüÇĞİÖŞÜ]")
SAMPLE = "7"  # stands for any value inside a message
# never on the screen: markers inside the code, and errors that only a programming mistake can raise
INTERNAL = {"7 düğüm için 7 değer verildi", "ağdaki bazı düğümlerin sonucu yok; renkler yanlış düğüme düşerdi",
            "bilinmeyen görüntü türü: 7", "ağ"}
# these states have their own line on the screen (web/src/lib/view.ts)
STATES = {"boşta", "ANSYS açılıyor", "çözülüyor"}


def rendered(node) -> str | None:
    """The text of a literal, f-string or sum of them, with SAMPLE in place of every value."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(v.value if isinstance(v, ast.Constant) else SAMPLE for v in node.values)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        a, b = rendered(node.left), rendered(node.right)
        return None if a is None and b is None else (a or SAMPLE) + (b or SAMPLE)
    return None


def texts_in(path: Path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    skip = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant):
            skip.add(id(n.value))  # docstring
        if isinstance(n, (ast.JoinedStr, ast.BinOp)) and rendered(n) is not None:
            skip |= {id(c) for c in ast.walk(n) if c is not n}
    for n in ast.walk(tree):
        text = rendered(n) if id(n) not in skip else None
        if text and TURKISH.search(text):
            yield f"{path.name}:{n.lineno}", text


def paragraphs(md: str) -> list[str]:
    """Paragraphs and list items, each on one line: the unit web/src/lib/markdown.ts translates."""
    out: list[str] = []
    fresh = True
    for raw in md.splitlines():
        line = raw.strip()
        if not line:
            fresh = True
        elif line.startswith("- "):
            out.append(line[2:])
            fresh = False
        elif fresh or (out and not raw.startswith("  ") and fresh):
            out.append(line)
            fresh = False
        else:
            out[-1] += " " + line
    return out


def is_translated(text: str) -> bool:
    if "**" in text and "\n" in text:
        return all(i18n.tr("en", p) != p for p in paragraphs(text))
    text = text.strip()
    if text in i18n.entries():
        return True
    text = text.removeprefix(SAMPLE)  # {pre}: "Durum 2 (tarama öncesi ölçüler): "
    variants = [text, f"{SAMPLE} {text}", f"MaterialFit: x.csv {text}", f"boyun {text}", f"10 {text} 15:06"]
    if text.startswith("Testten bulmak için kopmaya kadar giden"):  # its end depends on the template
        variants = [text.replace(SAMPLE, "Test karşılaştırması satırından yükle.")]
    return any(i18n.tr("en", v) != v for v in variants)


def test_every_turkish_text_in_the_code_has_english():
    files = [*ROOT.glob("simlink/*.py"), *ROOT.glob("simlink/templates/*.py"), *ROOT.glob("simlink/part/*.py"), *ROOT.glob("webapi/*.py"), ROOT / "launcher.pyw"]
    missing = sorted({f"{where}  {text!r}" for f in files if f.name != "i18n.py" for where, text in texts_in(f)
                      if text.strip() not in INTERNAL | STATES and not is_translated(text)})
    assert not missing, "i18n/en.json is missing:\n" + "\n".join(missing)


def test_materialfit_errors_shown_in_simlink_have_english():
    """SimLink reads the material through MaterialFit, so MaterialFit's error texts appear here too."""
    missing = []
    for f in MATERIALFIT.glob("*.py"):
        if f.name == "hardening.py":
            continue  # MaterialFit turns these into notes, which SimLink does not show
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Raise) and isinstance(n.exc, ast.Call) and n.exc.args:
                text = rendered(n.exc.args[0])
                if text and getattr(n.exc.func, "id", "") == "_wrong_column":
                    text = f"Seçilen {text}; bu dosya için 'Dosya ve numune bilgisi' satırında '{rendered(n.exc.args[1])}' seç."
                if text and TURKISH.search(text) and i18n.tr("en", text) == text:
                    missing.append(f"{f.name}:{n.lineno}  {text!r}")
    assert not missing, "i18n/en.json is missing (copy from MaterialFit's):\n" + "\n".join(missing)


def test_english_texts_are_english_and_keep_every_value():
    for key, en in i18n.entries().items():
        assert en.strip(), key
        left = i18n.HOLE.sub("", en).replace("İTÜ VPN", "")
        assert not TURKISH.search(left), f"Turkish left in: {en}"
        assert sorted(m[2] for m in i18n.HOLE.finditer(key)) == sorted(m[2] for m in i18n.HOLE.finditer(en) if "|" not in m[2]), key  # {n|one|many} is a plural


def test_the_old_app_name_is_not_on_the_screen():
    """MaterialFit is now SimLink's Malzeme step; no text of the app may still call it by the old name."""
    texts = [x for section, pairs in json.loads(i18n.PATH.read_text(encoding="utf-8")).items()
             for x in (section, *pairs, *pairs.values())]
    texts += [t.explanation_md for t in report.TEMPLATES.values()]
    assert [x for x in texts if "materialfit" in x.lower()] == []


@pytest.mark.parametrize("make", [TensileTemplate, FlatTensileTemplate, NotchedTemplate])
def test_every_crack_place_has_english(make):
    p = {s.name: s.default for s in make.params}
    t = make.__new__(make)
    r, half_t = p.get("D", p.get("W")) / 2, p.get("t", 0) / 2
    if make is NotchedTemplate:
        r = p["d"] / 2
    for y in (0.0, 9.0):
        for fx in (0.0, 0.5, 1.0):
            for fz in (0.0, 0.5, 1.0):
                place = t._place(p, (fx * r, y, fz * half_t))
                en = i18n.tr("en", place)
                assert en != place and not TURKISH.search(en), place


@pytest.mark.parametrize("tr, en", [
    ("boyun kesitinin merkezi (içeride)", "center of the neck section (inside)"),
    ("çentik ortasından 2.4 mm uzaktaki kesitin içi (merkezden 1.2 mm)",
     "inside the section 2.4 mm from the notch center (1.2 mm from the center)"),
    (run_label("20261210-150646_notched"), "10 Dec 15:06"),
    ("Durum 2: Çözüm yakınsamadı; eğrinin çözülebilen kısmı kaydedildi.",
     "Case 2: The solution did not converge; the part of the curve that was solved has been saved."),
    ("Durum 2 (tarama öncesi ölçüler): Test eğrisinden en büyük fark (akma ile UTS arasında, iki eğrinin ortak bölümünde): %1.2, UTS farkı: %0.4",
     "Case 2 (dimensions before the sweep): Maximum difference from the test curve (between yield and UTS, where both curves have data): 1.2%, UTS difference: 0.4%"),
    ("Test eğrisinden en büyük fark (akma ile UTS arasında, iki eğrinin ortak bölümünde): %1.2, UTS karşılaştırılmadı: çözüm tepe kuvvetine ulaşmadı",
     "Maximum difference from the test curve (between yield and UTS, where both curves have data): 1.2%, UTS not compared: the solution did not reach the peak force"),
    ("CSV: x.csv + ters çözüm (w=0.40) + ters çözüm (w=0.38)", "CSV: x.csv + inverse analysis (w=0.40) + inverse analysis (w=0.38)"),
    ("t.csv: 'Sütun 2' sütunu yok. Bütün test dosyaları aynı sütun düzeninde olmalı.",
     "t.csv: the column 'Column 2' is missing. All test files must have the same column layout."),
    ("E 0,5 GPa olamaz: 1 ile 1000 GPa arasında olmalı. Değeri GPa olarak yaz, MPa olarak değil.",
     "E cannot be 0.5 GPa: it must be between 1 and 1000 GPa. Enter the value in GPa, not in MPa."),
    ("Numune bilgisi: genişlik sıfırdan büyük olmalı.", "Specimen details: width must be greater than zero."),
    ("ANSYS d=5 — yarım eğri", "ANSYS d=5 — partial curve"),
    ("MaterialFit: çelik.csv + ters çözüm (w=0.42)", "MaterialFit: çelik.csv + inverse analysis (w=0.42)"),
    ("my own text", "my own text"),
])
def test_finished_sentences(tr, en):
    assert i18n.tr("en", tr) == en
    assert i18n.tr("tr", tr) == tr


@pytest.mark.renders
def test_pictures_come_in_both_languages(tmp_path):
    grid = pictures.synthetic_grid()
    f = tmp_path / "case_001_vonmises.png"
    pictures.render(grid, grid.points[:, 0], f, pictures.LABELS["vonmises"])
    en = pictures.in_language(f, "en")
    assert en.name == "case_001_vonmises_en.png" and en.read_bytes() != f.read_bytes()
    assert pictures.in_language(f, "tr") == f
    en.unlink()
    assert pictures.in_language(f, "en") == f  # a run from before the language option


def _texts(rep) -> list[str]:
    out = [rep.title, rep.subtitle]
    for b in rep.blocks:
        out += [b.caption] if isinstance(b, report.Image) else \
            [*b.header, *(v for r in b.rows for v in r)] if isinstance(b, report.Table) else [b.text]
    return out


NUMBER = re.compile(r"\d+(?:\.\d+)?")


@pytest.mark.parametrize("run", [_tensile_run, _flat_run, _notched_run])
def test_english_report_has_the_same_numbers_and_no_turkish(fake_client, monkeypatch, run):
    st = run(fake_client)
    real = i18n.tr
    chart_texts: list[str] = []

    def spy(lang, text):
        out = real(lang, text)
        if lang == "en":
            chart_texts.append(out)
        return out

    tr = report.build(Path(st["folder"]))
    monkeypatch.setattr(i18n, "tr", spy)
    en = report.build(Path(st["folder"]), "en")
    a, b = _texts(tr), _texts(en)
    assert len(a) == len(b) and a != b
    # word order may differ between the languages, the numbers may not (the month is a word)
    def seen(x):  # a decimal comma in a Turkish label is the point of the English one
        return sorted(NUMBER.findall(re.sub(r"(?<=\d),(?=\d)", ".", x)))

    assert [seen(x) for x in a] == [seen(x) for x in b]
    own = {Path(st["folder"]).name}
    assert [x for x in b + chart_texts if TURKISH.search(x) and x not in own and ".csv" not in x] == []
    assert "lang='en'" in report.to_html(en) and "lang='tr'" in report.to_html(tr)


def test_report_endpoint_speaks_the_asked_language(fake_client):
    _tensile_run(fake_client)
    r = fake_client.get("/api/run/report", params={"fmt": "docx", "lang": "en"})
    assert r.status_code == 200 and "simlink_report_tensile_" in r.headers["content-disposition"]
    r = fake_client.get("/api/run/report", params={"fmt": "docx"})
    assert "simlink_rapor_cekme_" in r.headers["content-disposition"]
    assert fake_client.get("/api/run/report", params={"fmt": "docx", "lang": "de"}).status_code == 422
