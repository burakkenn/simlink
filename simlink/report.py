"""Raporu kaydet: one document of a whole run, built from the run folder alone.

build() reads inputs.json, results.csv, the curve/mesh CSVs, the pictures and ters_cozum/, and returns a list of
blocks (heading, paragraph, table, image). The writers turn the same blocks into Word or PDF.
"""
from __future__ import annotations

import io
import json
import math
import re
import time
from dataclasses import dataclass, field, replace
from datetime import datetime
from functools import partial
from pathlib import Path

import numpy as np
import pandas as pd

from simlink import i18n, pictures
from simlink.calibrate import FIT_LIMIT_PCT
from simlink.meshstats import change_pct, richardson
from simlink import symbols
from simlink.outputs import OUTPUTS, unit, with_unit
from simlink.references import kt_net_heywood
from simlink.templates.notched import NotchedTemplate
from simlink.templates.plate import PlateTemplate
from simlink.templates.flat import TENSILE_KEYS, FlatTensileTemplate
from simlink.templates.tensile import TensileTemplate

TEMPLATES = {"plate": PlateTemplate, "tensile": TensileTemplate, "notched": NotchedTemplate,
             "flat": FlatTensileTemplate}
TEMPLATE_SLUG = {"plate": "plaka", "tensile": "cekme", "notched": "centikli", "flat": "yassi", "part": "parca"}
PICTURE_LABELS = {"vonmises": "von Mises gerilmesi", "plastic": "Eşdeğer plastik gerinim", "deform": "Yer değiştirme"}
# flags as a reader sees them; the stored name (results.csv, code) stays: "ağ yakınsamadı" there means that the
# solver did not converge on the finer mesh, not that the result still depends on the mesh ("ağ yetersiz")
FLAG_LABELS = {"ağ yakınsamadı": "sık ağ çözülemedi", "yerel değer oturmadı": "yerel değerler oturmadı"}
# cases with a curve that ends early: the solver gave up, or the specimen was not pulled far enough
PARTIAL = ("yakınsamadı", "hedefe ulaşılamadı")
MAX_PICTURE_CASES = 6
UNVERIFIED_NOTE = ("Not: Bu özellik henüz gerçek bir çekme testiyle doğrulanmadı. Kullanmadan önce grafiklere bakıp "
                   "sonucu kendin kontrol et.")
FLAT_TRIED_NOTE = ("Not: Gerçek Al6061 testiyle iki yassı numunede denendi. Boyun sonrası kısımda testle ortalama fark "
                   "birinde %0,9, ötekinde %3,9 çıktı; ikincisi %2 sınırımızı geçemedi. Grafiklere bakıp sonucu kendin "
                   "kontrol et.")
MONTHS = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım",
          "Aralık"]
META_COLS = {"durum", "referans", "referans_sapma_yuzde", "ag_degisim_yuzde", "ag_adimi", "uyarilar", "mesaj"}
ANSYS, TEST, OTHER = "#0f9d87", "#5f6b7a", "#4a5fc1"  # the app's light theme: series-1, muted, series-3
STAMP = re.compile(r"^(\d{8}-\d{6}(?:-\d+)?)_(\w+)$")


@dataclass
class Heading:
    text: str
    level: int = 1


@dataclass
class Para:
    text: str
    muted: bool = False


@dataclass
class Table:
    header: list[str]
    rows: list[list[str]]


@dataclass
class Image:
    png: bytes
    caption: str
    width_cm: float = 16.0


@dataclass
class Report:
    title: str
    subtitle: str
    blocks: list = field(default_factory=list)
    lang: str = "tr"


def fmt(v) -> str:
    """Same rule as the app: plain numbers, small ones with 4 significant digits; empty for missing."""
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return ""
    if isinstance(v, (bool, str)):
        return str(v)
    if isinstance(v, (np.integer, np.floating)):
        v = v.item()
    if float(v).is_integer() or 1000 <= abs(v) < 1e9:
        return f"{v:.0f}"
    return f"{float(f'{v:.4g}'):g}" if abs(v) >= 1e-4 or v == 0 else f"{v:.4g}"


def file_stem(folder: Path, lang: str = "tr") -> str:
    m = STAMP.match(Path(folder).name)
    stem = i18n.t(lang, "simlink_rapor")
    return f"{stem}_{i18n.t(lang, TEMPLATE_SLUG.get(m.group(2), m.group(2)))}_{m.group(1)}" if m else stem


def _when(folder: Path, lang: str) -> str:
    m = STAMP.match(folder.name)
    if not m:
        return ""
    t = datetime.strptime(m.group(1)[:15], "%Y%m%d-%H%M%S")
    return f"{t.day} {i18n.t(lang, MONTHS[t.month - 1])} {t.year}, {t:%H:%M}"


def _chart(series: list[dict], xlabel: str, ylabel: str, logx: bool = False, lang: str = "tr", comma: bool = False) -> bytes:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(7.2, 3.6), dpi=200)
    for s in series:
        ax.plot(s["x"], s["y"], label=s["name"] if s.get("own") else i18n.tr(lang, s["name"]), color=s.get("color", ANSYS), lw=s.get("lw", 2),
                ls=s.get("ls", "-"), marker=s.get("marker"), ms=5)
    if logx:
        ax.set_xscale("log")
    ax.ticklabel_format(axis="y", useOffset=False, style="plain")  # 39720, never "+3.97e4" over the axis
    if comma:
        ax.yaxis.set_major_formatter(lambda v, _: f"{v:.10g}".replace(".", ","))
    ax.set_xlabel(symbols.mathtext(i18n.tr(lang, xlabel), lang), color="#333")
    ax.set_ylabel(symbols.mathtext(i18n.tr(lang, ylabel), lang), color="#333")
    ax.grid(alpha=0.3)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.legend(frameon=False, fontsize=9)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    return buf.getvalue()


def _mesh_steps(tpl, mh: pd.DataFrame, lang: str) -> list:
    """Per case: every mesh with the watched local values, and the Richardson estimate on 3+ meshes."""
    locals_ = [(k, i18n.t(lang, label), u) for k, label, u in getattr(tpl, "local_outputs", []) if k in mh.columns]
    if not locals_:
        return []  # plate, or a run folder from before the local values
    key = tpl.main_output
    out: list = []
    for case, g in mh.groupby("durum", sort=True):
        g = g.reset_index(drop=True)
        cols = ["deger"] + [k for k, _, _ in locals_]
        rows = []
        for i, r in g.iterrows():
            failed = pd.isna(r["eleman_sayisi"]) and pd.isna(r["deger"])
            row = [i18n.t(lang, "{n}. ağ", n=int(r["ag"])) + (" " + i18n.t(lang, "— çözülemedi") if failed else ""), _value(r["eleman_sayisi"])]
            for c in cols:
                prev = None if i == 0 else g.loc[i - 1, c]
                ch = None if prev is None or pd.isna(prev) or pd.isna(r[c]) else change_pct(float(prev), float(r[c]))
                row += [_value(r[c]), _value(ch)]
            rows.append(row)
        header = ["Ağ", "Eleman", with_unit(key), "Değişim %"]
        for _, label, u in locals_:
            header += [f"{label} [{u}]" if u else label, "Değişim %"]
        out.append(Para(f"Durum {int(case)}: ağ adımları"))
        out.append(Table(header, rows))
        ok = g.dropna(subset=["deger", "eleman_sayisi"])
        if len(ok) >= 3:
            n = ok["eleman_sayisi"].astype(float).tolist()
            dim = getattr(tpl, "mesh_dim", 2)
            parts = []
            for c, label, u in [("deger", key, unit(key))] + locals_:
                v = richardson([None if pd.isna(q) else float(q) for q in ok[c]], n, dim)
                parts.append(f"{label} {_value(v)}{' ' + u if u else ''}" if v is not None else f"{label} —")
            out.append(Para("Sonsuz ince ağda tahmini değer (Richardson): " + " · ".join(parts)))
    return out


def _local_unmeasured(tpl, g: pd.DataFrame) -> bool:
    """A watched local value has no change between the last two solved meshes of this case."""
    ok = g.dropna(subset=["deger", "eleman_sayisi"])
    keys = [k for k, _, _ in getattr(tpl, "local_outputs", []) if k in g.columns]
    if len(ok) < 2:
        return False
    last = [[None if pd.isna(v) else float(v) for v in ok[k].iloc[-2:]] for k in keys]
    return any(change_pct(a, b) is None for a, b in last)


def _value(v) -> str:
    return "" if v is None or (isinstance(v, float) and math.isnan(v)) else fmt(v)


def _translated(b, lang: str):
    """A block in the report's language; the text is written in Turkish and looked up in i18n/en.json."""
    def tr(s):
        return i18n.tr(lang, s)
    if isinstance(b, Table):
        return Table([tr(h) for h in b.header], [[tr(v) for v in r] for r in b.rows])
    if isinstance(b, Image):
        return Image(b.png, tr(b.caption), b.width_cm)
    return replace(b, text=tr(b.text))


def _flags(text, lang: str, sep: str = "; ") -> str:
    return sep.join(i18n.tr(lang, FLAG_LABELS.get(f, f)) for f in str(text).split("; "))


def build(folder: Path, lang: str = "tr") -> Report:
    folder = Path(folder)
    inp = json.loads((folder / "inputs.json").read_text(encoding="utf-8"))
    key = inp["template"]
    if key == "part":
        from simlink.part import report as part_report
        return part_report.build(folder, lang)
    tpl = TEMPLATES[key]
    res = pd.read_csv(folder / "results.csv", encoding="utf-8-sig")
    rep = Report(i18n.t(lang, "SimLink raporu — {şablon}", şablon=i18n.t(lang, tpl.title)),
                 " · ".join(x for x in (_when(folder, lang), i18n.t(lang, "klasör: {ad}", ad=folder.name)) if x), lang=lang)
    n = 0

    def head(text):
        nonlocal n
        n += 1
        rep.blocks.append(Heading(f"{n}. {i18n.t(lang, text)}"))

    cases = inp.get("cases") or []
    specs = {p.name: p for p in tpl.params}
    varying = [k for k in specs if len({json.dumps(c.get(k)) for c in cases}) > 1]

    head("Numune ve girdiler")
    rows = []
    for k, p in specs.items():
        vals = [c.get(k) for c in cases if c.get(k) is not None]
        if not vals:
            continue
        v = f"değişken: {fmt(min(vals))} … {fmt(max(vals))}" if k in varying else fmt(vals[0])
        rows.append([p.label, v, p.unit])
    rep.blocks.append(Table(["Girdi", "Değer", "Birim"], rows))
    if varying:
        done = int((res["durum"] == "tamam").sum())
        rep.blocks.append(Para(
            f"{done} durum çözüldü; değişen girdilerin her durumdaki değeri sonuç tablosunda." if done == len(cases) else
            f"{len(cases)} durumun {done} tanesi tam çözüldü; değişen girdilerin her durumdaki değeri sonuç tablosunda.",
            muted=True))

    mat = inp.get("material")
    if mat:
        head("Malzeme")
        table = np.asarray(mat["table"], float)
        source = mat.get("source", "").removeprefix("MaterialFit: ")  # runs saved before the two apps were merged
        rep.blocks.append(Table(["Özellik", "Değer"], [
            ["Kaynak", source], ["E", f"{fmt(mat['E'])} MPa"], ["ν", fmt(mat["nu"])],
            ["Akma gerilmesi", f"{fmt(table[0, 1])} MPa"]]))
        rep.blocks.append(Image(_chart([{"x": table[:, 0], "y": table[:, 1], "name": "Malzeme eğrisi (ANSYS'e giden)"}],
                                       "Plastik gerinim [-]", "Gerçek gerilme [MPa]", lang=lang), "Malzeme eğrisi"))

    mesh_csv = folder / "ag_gecmisi.csv"
    if mesh_csv.exists():
        head("Ağ yakınsaması")
        mh = pd.read_csv(mesh_csv, encoding="utf-8-sig")
        mrows = []
        for i, r in res.iterrows():
            if pd.isna(r.get("ag_adimi")):
                continue
            flags = [f for f in str(r.get("uyarilar") or "").split("; ")
                     if f.startswith("ağ") or f == "yerel değer oturmadı"] if not pd.isna(
                r.get("uyarilar")) else []
            verdict = _flags("; ".join(flags), lang, ", ") if flags else i18n.t(
                lang, "değişim ölçülemedi" if pd.isna(r.get("ag_degisim_yuzde")) else "oturdu")
            if _local_unmeasured(tpl, mh[mh["durum"] == i + 1]):
                verdict += ", " + i18n.t(lang, "yerel değerlerin değişimi ölçülemedi")
            mrows.append([str(i + 1), f"{int(r['ag_adimi'])}. ağ", _value(r.get("ag_degisim_yuzde")), verdict])
        rep.blocks.append(Table(["Durum", "Seçilen ağ", "Son değişim %", "Sonuç"], mrows))
        rep.blocks.append(Para(f"Son değişim, {tpl.main_output} değerinin son iki ağ arasındaki değişimidir (sınır %2).",
                               muted=True))
        first = mh[mh["durum"] == mh["durum"].min()]
        if len(first) > 1:
            rep.blocks.append(Image(_chart([{"x": first["eleman_sayisi"], "y": first["deger"], "name": tpl.main_output,
                                             "marker": "o"}], "Eleman sayısı", with_unit(tpl.main_output), logx=True, lang=lang),
                                    f"Durum {int(first['durum'].iloc[0])}: ağ inceldikçe {tpl.main_output}"))
        rep.blocks += _mesh_steps(tpl, mh, lang)

    head("Sonuçlar")
    outs = [c for c in res.columns if c not in specs and c not in META_COLS]
    header = ["No", "durum"] + varying + outs + ["referans", "ref. sapma %", "uyarılar"]
    trows = []
    for i, r in res.iterrows():
        trows.append([str(i + 1), str(r["durum"])] + [_value(r.get(k)) for k in varying + outs]
                     + [_value(r.get("referans")), _value(r.get("referans_sapma_yuzde")),
                        "" if pd.isna(r.get("uyarilar")) else _flags(r.get("uyarilar"), lang)])
    rep.blocks.append(Table(header, trows))
    rep.blocks.append(Para(f"Referans: {i18n.t(lang, tpl.reference_label)}. "
                           f"{getattr(tpl, 'reference_output', tpl.main_output)} bununla karşılaştırılır; "
                           f"fark %{tpl.tolerance * 100:g} sınırını aşarsa uyarı çıkar.", muted=True))
    for i, r in res.iterrows():
        if not pd.isna(r.get("mesaj")) and str(r.get("mesaj")):
            rep.blocks.append(Para(f"Durum {i + 1}: {r['mesaj']}", muted=True))
    chart = _main_chart(key, folder, inp, res, cases, lang)
    if chart:
        rep.blocks.append(chart)

    known = [k for k in outs if k in OUTPUTS]
    if known:
        rep.blocks.append(Para("Tablodaki kısaltmalar"))
        rep.blocks.append(Table(["Kısaltma", "Anlamı", "Birim"], [[k, *OUTPUTS[k]] for k in known]))

    lines = _comparison(key, res, bool(inp.get("test_curves" if key == "notched" else "test_curve")))
    if lines:
        head("Testle karşılaştırma")
        rep.blocks += [Para(t) for t in lines]

    lines = _crack_lines(inp.get("fracture"), res, key, cases, lang)
    if lines:
        head("Çatlak başlangıcı")
        rep.blocks += [Para(t) for t in lines]

    pics = []
    ok = [i for i, r in res.iterrows() if r["durum"] == "tamam"]
    for i in ok[:MAX_PICTURE_CASES]:
        for kind, label in PICTURE_LABELS.items():
            f = folder / f"case_{i + 1:03d}_{kind}.png"
            if f.exists():
                pics.append(Image(pictures.in_language(f, lang).read_bytes(), f"Durum {i + 1} · {label}", 7.5))
    if pics:
        head("Görüntüler")
        rep.blocks += pics
        if len(ok) > MAX_PICTURE_CASES:
            rep.blocks.append(Para("Diğer durumların görüntüleri çalışma klasöründe.", muted=True))

    inv = folder / "ters_cozum"
    if (inv / "denemeler.csv").exists() and (inv / "egri.csv").exists():
        head("Ters çözüm")
        rep.blocks += _inverse(inv, mat, key, lang)
    rep.blocks = [_translated(b, lang) for b in rep.blocks]
    return rep


# how fracture.py picks the point where a test broke: an estimate, not a measured event
FRACTURE_POINT = {
    "notched": "Testteki kopma noktası tahminidir: kuvvetin hâlâ tepe değerinin en az %90'ı olduğu son nokta.",
    "smooth": "Testteki kopma noktası tahminidir: kuvvetteki ilk ani düşüşten önceki son nokta; düşüş yoksa kaydın sonu.",
}


def _crack_lines(frac: dict | None, res, key, cases, lang: str) -> list[str]:
    t = partial(i18n.t, lang)
    if not frac:
        return []
    out = []
    for i, r in res.iterrows():
        pre = t("Durum {n}", n=i + 1) + ": " if len(res) > 1 else ""
        dl, f = _value(r.get("crack_dl")), r.get("crack_F")
        if dl:
            place = r.get("crack_place")
            kn = fmt(float(f) / 1000)
            at = t("uzama {u} mm, kuvvet {F} kN, yer: {yer}", u=dl, F=kn, yer=i18n.tr(lang, place)) \
                if isinstance(place, str) else t("uzama {u} mm, kuvvet {F} kN", u=dl, F=kn)
            if frac["mode"] == "test":
                rng = [_value(r.get(k)) for k in ("eps_f_min", "eps_f_max")]
                spread = " " + t("(testlere göre {a}–{b})", a=rng[0], b=rng[1]) if all(rng) else ""
                out.append(pre + t("Testteki tahmini kopma noktasından bulunan kritik eşdeğer plastik gerinim ε_f = {e}{aralık}. Okunduğu an: {an}.",
                                   e=_value(r.get("eps_f")), aralık=spread, an=at))
            else:
                diff = _value(r.get("crack_diff_pct"))
                out.append(pre + t("ε_f = {e} ile çatlak başlangıcı: {an}.", e=fmt(frac["eps_f"]), an=at)
                           + (" " + t("Uzamanın, testlerdeki ortalama tahmini kopma uzamasından farkı %{v}.", v=diff) if diff else ""))
        elif r["durum"] not in ("tamam", *PARTIAL):
            continue
        elif r.get("eps_max") == 0:
            out.append(pre + t("eşdeğer plastik gerinim okunamadı; çatlak başlangıcı değerlendirilemedi."))
        elif frac["mode"] == "test":
            out.append(pre + t("çözüm testteki tahmini kopma uzamasına ulaşamadı; sınır bulunamadı."))
        elif not pd.isna(r.get("eps_max")):
            out.append(pre + t("çatlak sınırına (ε_f = {e}) ulaşılamadı; ulaşılan en büyük eşdeğer plastik gerinim {m}.",
                               e=fmt(frac["eps_f"]), m=_value(r.get("eps_max"))))
    if out:
        if frac.get("tests"):
            out.append(FRACTURE_POINT["notched" if key == "notched" else "smooth"])
        out.append("Sınır her yerde aynı tek sayıdır; testten çok farklı bir çentikte tahmin kabadır.")
        if key == "notched":
            out.append("Yer, eşdeğer plastik gerinimin en büyük olduğu noktadır; gerçek çatlak çentikli numunede çoğu zaman "
                       "içeride başlar.")
    return out


def _curve(folder: Path, i: int) -> np.ndarray | None:
    f = folder / f"case_{i:03d}_curve.csv"
    return pd.read_csv(f).to_numpy(float) if f.exists() else None


SWEEP_COLORS = ["#11a08a", "#2f6fd0", "#8e5bd0", "#d08a2f", "#c0392b", "#5a6b7d"]


def _case_label(cases: list[dict], i: int) -> str:
    """'d=5.35': only the parameters that differ between the cases (a sweep), '' for a single case."""
    if len(cases) < 2:
        return ""
    keys = [k for k in cases[0] if len({round(float(c.get(k, 0)), 9) for c in cases}) > 1]
    return " ".join(f"{k}={fmt(cases[i][k])}" for k in keys)


def _main_series(key, folder, inp, res, cases):
    """Curves of every solved case (a sweep draws one per case) with the tests: (series, xlabel, ylabel, title)."""
    ok = [i for i, r in res.iterrows() if r["durum"] in ("tamam", *PARTIAL)]
    series: list[dict] = []
    if key in TENSILE_KEYS:
        for t in inp.get("specimen_curves") or []:  # the other specimens of an average, grey
            pts = np.asarray(t["points"], float)
            series.append({"x": pts[:, 0], "y": pts[:, 1], "name": re.sub(r"\.[^.]+$", "", t["name"]), "own": True,
                           "color": "#b5bcc6", "ls": "--", "lw": 1.0})
        tc = inp.get("test_curve")
        if tc:
            t = np.asarray(tc, float)
            series.append({"x": t[:, 0], "y": t[:, 1], "name": "Test", "color": TEST, "ls": "--", "lw": 1.6})
    else:
        for j, t in enumerate(inp.get("test_curves") or []):
            pts = np.asarray(t["points"], float)
            series.append({"x": pts[:, 0], "y": pts[:, 1] / 1000, "name": re.sub(r"\.[^.]+$", "", t["name"]), "own": True,
                           "color": ["#c8741f", OTHER][j % 2], "ls": "--", "lw": 1.6})
    for n, i in enumerate(ok):
        c = _curve(folder, i + 1)
        if c is None:
            continue
        p, label = cases[i], _case_label(cases, i)
        name = f"ANSYS {label}" if label else "ANSYS (SimLink)"
        if res.loc[i, "durum"] in PARTIAL:
            name += " — yarım eğri"
        style = {"color": SWEEP_COLORS[n % len(SWEEP_COLORS)]} if label else {}
        if key in TENSILE_KEYS:
            series.append({"x": c[:, 0] / p["L0"], "y": c[:, 1] / TEMPLATES[key].area(p), "name": name, **style})
        else:
            series.append({"x": c[:, 0], "y": c[:, 1] / 1000, "name": name, "lw": 2.6, **style})
    if key in TENSILE_KEYS:
        return series, "Mühendislik gerinimi [-]", "Mühendislik gerilmesi [MPa]", "Gerilme–gerinim (mühendislik)"
    return series, "Uzama (ekstensometre boyu) [mm]", "Kuvvet [kN]", "Kuvvet–uzama"


def _main_chart(key, folder, inp, res, cases, lang: str) -> Image | None:
    ok = [i for i, r in res.iterrows() if r["durum"] in ("tamam", *PARTIAL)]
    if key == "plate":
        pts = sorted((cases[i]["d"] / cases[i]["W"], res.loc[i, "kt_net"]) for i in ok
                     if not pd.isna(res.loc[i].get("kt_net")))
        if not pts:
            return None
        dw = np.linspace(0.02, 0.9, 100)
        return Image(_chart([{"x": dw, "y": [kt_net_heywood(x, 1.0) for x in dw], "name": "Heywood (el hesabı)",
                              "color": TEST, "ls": "--", "lw": 1.6},
                             {"x": [p[0] for p in pts], "y": [p[1] for p in pts], "name": "ANSYS (SimLink)",
                              "marker": "o"}], "d/W", "Kt_net", lang=lang), "Kt_net – d/W")
    series, xl, yl, title = _main_series(key, folder, inp, res, cases)
    if not any(s["name"].startswith("ANSYS") for s in series):
        return None
    return Image(_chart(series, xl, yl, lang=lang), title)


def _comparison(key, res, tested: bool = False) -> list[str]:
    """The test comparison of one case (a sweep compares only the sizes from before the sweep)."""
    ok = res[res["durum"].isin(["tamam", *PARTIAL])]
    col = "max_diff_pct" if key in TENSILE_KEYS else "peak_diff_pct" if key == "notched" else None
    if ok.empty or col is None:
        return []
    hit = ok.dropna(subset=[col]) if col in ok.columns else ok[:0]  # no case was compared: no such column
    if hit.empty:
        return ["Testle karşılaştırma yapılmadı: tarama öncesi ölçülere sahip, çözülmüş bir durum yok."] if tested and len(res) > 1 else []
    r = hit.iloc[0]
    part = ["Bu eğri yarım kaldı; karşılaştırma yalnızca çözülen kısım içindir."] if r["durum"] in PARTIAL else []
    pre = f"Durum {int(r.name) + 1} (tarama öncesi ölçüler): " if len(res) > 1 else ""
    if key in TENSILE_KEYS:
        if pd.isna(r.get("uts_diff_pct")):
            return [f"{pre}Test eğrisinden en büyük fark (akma ile UTS arasında, iki eğrinin ortak bölümünde): "
                    f"%{fmt(r['max_diff_pct'])}, UTS karşılaştırılmadı: çözüm tepe kuvvetine ulaşmadı"] + part
        return [f"{pre}Test eğrisinden en büyük fark (akma ile UTS arasında, iki eğrinin ortak bölümünde): "
                f"%{fmt(r['max_diff_pct'])}, UTS farkı: %{fmt(r['uts_diff_pct'])}"] + part
    return [f"{pre}ANSYS tepe kuvveti {fmt(r['F_max'] / 1000)} kN, test ortalamasından %{fmt(r['peak_diff_pct'])} "
            f"farklı (testler: {fmt(r['test_peak_min'] / 1000)}–{fmt(r['test_peak_max'] / 1000)} kN)"] + part


def _verdict(inv: Path, best: float, lang: str) -> str:
    """Within the limit or not, and how the estimate the search started from did (older runs did not save it)."""
    out = i18n.t(lang, "Bu fark %2 kabul sınırının içinde." if best <= FIT_LIMIT_PCT else
                 "Bu fark %2 kabul sınırının üstünde: yeterli uyum sağlanamadı.")
    try:
        old = json.loads((inv / "ozet.json").read_text(encoding="utf-8"))["eski_fark_yuzde"]
    except (OSError, ValueError, KeyError):
        return out
    if old is None:
        return out
    out += " " + i18n.t(lang, "Eski tahminle fark %{v}.", v=fmt(float(old)))
    if best >= old:
        out += " " + i18n.t(lang, "Bulunan eğri eski tahminden iyi değil; eski tahmin kalıyor.")
    return out


def _inverse(inv: Path, mat: dict | None, key: str, lang: str) -> list:
    tr = pd.read_csv(inv / "denemeler.csv", encoding="utf-8-sig")
    good = tr.dropna(subset=["fark_yuzde"])
    out: list = []
    if not good.empty:
        best = good.loc[good["fark_yuzde"].idxmin()]
        out.append(Para(f"{len(tr)} deneme yapıldı. En iyi ayar w = {fmt(best['w'])}: tepeden sonra testle ortalama "
                        f"fark %{fmt(best['fark_yuzde'])}."))
        out.append(Para(_verdict(inv, float(best["fark_yuzde"]), lang)))
        out.append(Para("Fark: tepeden sonra, aynı gerinimlerde mühendislik gerilmesi farklarının mutlak yüzde ortalaması.",
                        muted=True))
    out.append(Table(["Deneme", "w", "Testle ortalama fark %"],
                     [[str(int(r["deneme"])), fmt(r["w"]), "karşılaştırılamadı" if pd.isna(r["fark_yuzde"]) else
                       fmt(r["fark_yuzde"])] for _, r in tr.iterrows()]))
    if good.empty:
        return out  # a curve in the folder is of an earlier search
    found = pd.read_csv(inv / "egri.csv").to_numpy(float)
    series = []
    if mat:
        old = np.asarray(mat["table"], float)
        series.append({"x": old[:, 0], "y": old[:, 1], "name": "Eski tahmin", "color": TEST, "ls": "--", "lw": 1.6})
    series.append({"x": found[:, 0], "y": found[:, 1], "name": "Bulunan", "color": OTHER})
    out.append(Image(_chart(series, "Plastik gerinim [-]", "Gerçek gerilme [MPa]", lang=lang),
                     "Malzeme eğrisi: eski ve bulunan"))
    out.append(Para(FLAT_TRIED_NOTE if key == "flat" else UNVERIFIED_NOTE, muted=True))
    return out


# ---------------------------------------------------------------- writers

class EdgeMissing(RuntimeError):
    pass


EDGE_MISSING = "PDF için Microsoft Edge bulunamadı; Word olarak kaydet."


def _narrow_margins(table) -> None:
    """Cell side margins 0.05 cm in place of Word's 0.19: with 16 columns Word split the numbers (240|38)."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    mar = OxmlElement("w:tblCellMar")
    for side in ("left", "right"):
        e = OxmlElement(f"w:{side}")
        e.set(qn("w:w"), "28")  # twips
        e.set(qn("w:type"), "dxa")
        mar.append(e)
    pr = table._tbl.tblPr
    look = pr.find(qn("w:tblLook"))  # the schema wants tblCellMar before tblLook
    pr.append(mar) if look is None else look.addprevious(mar)


def to_docx(rep: Report) -> bytes:
    import docx
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Cm, Pt, RGBColor

    d = docx.Document()
    sec = d.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(sec, side, Cm(2))
    d.styles["Normal"].font.name = "Segoe UI"
    d.styles["Normal"].font.size = Pt(10)
    def put(par, text):
        """Writes text into a paragraph; result names get their small letters below the line."""
        for s, small in symbols.segments(text, rep.lang):
            par.add_run(s).font.subscript = small or None
        return par

    d.add_heading(rep.title, level=0)
    sub = d.add_paragraph(rep.subtitle)
    sub.runs[0].font.color.rgb = RGBColor(0x5F, 0x6B, 0x7A)
    for b in rep.blocks:
        if isinstance(b, Heading):
            put(d.add_heading(level=b.level), b.text)
        elif isinstance(b, Para):
            p = put(d.add_paragraph(), b.text)
            if b.muted:
                for r in p.runs:
                    r.font.color.rgb = RGBColor(0x5F, 0x6B, 0x7A)
        elif isinstance(b, Table):
            t = d.add_table(rows=1, cols=len(b.header))
            t.style = "Light Grid Accent 1"
            for c, h in zip(t.rows[0].cells, b.header):
                put(c.paragraphs[0], h)
            for row in b.rows:
                for c, v in zip(t.add_row().cells, row):
                    put(c.paragraphs[0], v)
            if len(b.header) > 6:
                _narrow_margins(t)
                for row in t.rows:
                    for c in row.cells:
                        for p in c.paragraphs:
                            for r in p.runs:
                                r.font.size = Pt(7.5 if len(b.header) <= 12 else 7)
            d.add_paragraph()
        elif isinstance(b, Image):
            d.add_picture(io.BytesIO(b.png), width=Cm(b.width_cm))
            d.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            cap = put(d.add_paragraph(), b.caption)
            cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for r in cap.runs:
                r.font.size = Pt(8.5)
                r.font.color.rgb = RGBColor(0x5F, 0x6B, 0x7A)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


CSS = """
@page { size: A4; margin: 16mm 15mm; }
body { font-family: "Segoe UI", sans-serif; font-size: 10pt; color: #222; }
h1 { font-size: 18pt; margin: 0 0 2pt; } .sub { color: #5f6b7a; margin: 0 0 10pt; }
h2 { font-size: 12.5pt; color: #0b7d6b; border-bottom: 1px solid #ddd; padding-bottom: 2pt; margin: 14pt 0 6pt;
     break-after: avoid; }
table { border-collapse: collapse; width: 100%; margin: 4pt 0 8pt; font-size: 9pt; break-inside: auto; }
th { text-align: left; background: #eef4f3; font-weight: 600; } th, td { border-bottom: 1px solid #e3e3e3; padding: 2pt 5pt; }
table.wide { font-size: 7.5pt; } table.wide th, table.wide td { padding: 2pt 3pt; } .muted { color: #5f6b7a; }
figure { margin: 6pt 0 10pt; text-align: center; break-inside: avoid; display: inline-block; vertical-align: top; }
figcaption { font-size: 8.5pt; color: #5f6b7a; }
"""


def to_html(rep: Report) -> str:
    import base64
    from html import escape

    def sym(text: str) -> str:
        return symbols.html(text, rep.lang)

    parts = [f"<!doctype html><html lang='{rep.lang}'><head><meta charset='utf-8'><title>{escape(rep.title)}</title>"
             f"<style>{CSS}</style></head><body><h1>{escape(rep.title)}</h1><p class='sub'>{escape(rep.subtitle)}</p>"]
    for b in rep.blocks:
        if isinstance(b, Heading):
            parts.append(f"<h2>{sym(b.text)}</h2>")
        elif isinstance(b, Para):
            parts.append(f"<p{' class=muted' if b.muted else ''}>{sym(b.text)}</p>")
        elif isinstance(b, Table):
            head = "".join(f"<th>{sym(h).replace('_', '_<wbr>')}</th>" for h in b.header)
            body = "".join("<tr>" + "".join(f"<td>{sym(v)}</td>" for v in r) + "</tr>" for r in b.rows)
            cls = " class='wide'" if len(b.header) > 6 else ""
            parts.append(f"<table{cls}><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>")
        elif isinstance(b, Image):
            src = base64.b64encode(b.png).decode()
            width = f"{b.width_cm / 18 * 100:.0f}%"
            parts.append(f"<figure style='width:{width}'><img style='width:100%' src=\"data:image/png;base64,{src}\">"
                         f"<figcaption>{sym(b.caption)}</figcaption></figure>")
    parts.append("</body></html>")
    return "".join(parts)


def find_edge() -> Path | None:
    import os
    import shutil
    for root in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles")):
        if root:
            p = Path(root) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
            if p.exists():
                return p
    w = shutil.which("msedge")
    return Path(w) if w else None


PDF_TIMEOUT = 90  # s
PDF_SLOW = "PDF 90 saniyede oluşturulamadı; Word olarak kaydetmeyi dene."


def to_pdf(rep: Report, edge: Path | None = None) -> bytes:
    import subprocess
    import tempfile
    edge = edge if edge is not None else find_edge()
    if edge is None or not Path(edge).exists():
        raise EdgeMissing(EDGE_MISSING)
    # Edge's helper processes may still hold the temp profile: a cleanup error must not cost the PDF
    with tempfile.TemporaryDirectory(prefix="simlink_rapor_", ignore_cleanup_errors=True) as tmp:
        html, pdf = Path(tmp) / "rapor.html", Path(tmp) / "rapor.pdf"
        html.write_text(to_html(rep), encoding="utf-8")
        deadline = time.monotonic() + PDF_TIMEOUT
        try:
            subprocess.run([str(edge), "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                            f"--user-data-dir={Path(tmp) / 'profile'}", f"--print-to-pdf={pdf}", html.as_uri()],
                           capture_output=True, timeout=PDF_TIMEOUT, check=False)
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(PDF_SLOW) from exc
        # newer Edge may return before its helper process has written the file: wait for it to settle
        last = -1
        while time.monotonic() < deadline:
            size = pdf.stat().st_size if pdf.exists() else -1
            if size > 0 and size == last:
                data = pdf.read_bytes()
                if data.rstrip().endswith(b"%%EOF"):  # a PDF ends with %%EOF: a paused write is not done
                    return data
            last = size
            time.sleep(0.5)
        raise RuntimeError(PDF_SLOW if pdf.exists() else "PDF oluşturulamadı.")
