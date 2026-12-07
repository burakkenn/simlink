"""Raporu kaydet: one document of a whole run, built from the run folder alone.

build() reads inputs.json, results.csv, the curve/mesh CSVs, the pictures and ters_cozum/, and returns a list of
blocks (heading, paragraph, table, image). The writers turn the same blocks into Word or PDF.
"""
from __future__ import annotations

import io
import json
import math
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from simlink.references import kt_net_heywood
from simlink.templates.notched import NotchedTemplate
from simlink.templates.plate import PlateTemplate
from simlink.templates.tensile import TensileTemplate

TEMPLATES = {"plate": PlateTemplate, "tensile": TensileTemplate, "notched": NotchedTemplate}
TEMPLATE_SLUG = {"plate": "plaka", "tensile": "cekme", "notched": "centikli"}
PICTURE_LABELS = {"vonmises": "von Mises gerilmesi", "plastic": "Plastik şekil değiştirme", "deform": "Yer değiştirme"}
MAX_PICTURE_CASES = 6
UNVERIFIED_NOTE = ("Not: Bu özellik henüz gerçek bir çekme testiyle doğrulanmadı. Kullanmadan önce grafiklere bakıp "
                   "sonucu kendin kontrol et.")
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


def file_stem(folder: Path) -> str:
    m = STAMP.match(Path(folder).name)
    if not m:
        return "simlink_rapor"
    return f"simlink_rapor_{TEMPLATE_SLUG.get(m.group(2), m.group(2))}_{m.group(1)}"


def _when(folder: Path) -> str:
    m = STAMP.match(folder.name)
    if not m:
        return ""
    t = datetime.strptime(m.group(1)[:15], "%Y%m%d-%H%M%S")
    return f"{t.day} {MONTHS[t.month - 1]} {t.year}, {t:%H:%M}"


def _chart(series: list[dict], xlabel: str, ylabel: str, logx: bool = False) -> bytes:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(7.2, 3.6), dpi=150)
    for s in series:
        ax.plot(s["x"], s["y"], label=s["name"], color=s.get("color", ANSYS), lw=s.get("lw", 2),
                ls=s.get("ls", "-"), marker=s.get("marker"), ms=5)
    if logx:
        ax.set_xscale("log")
    ax.set_xlabel(xlabel, color="#333")
    ax.set_ylabel(ylabel, color="#333")
    ax.grid(alpha=0.3)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.legend(frameon=False, fontsize=9)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    return buf.getvalue()


def _value(v) -> str:
    return "" if v is None or (isinstance(v, float) and math.isnan(v)) else fmt(v)


def build(folder: Path) -> Report:
    folder = Path(folder)
    inp = json.loads((folder / "inputs.json").read_text(encoding="utf-8"))
    key = inp["template"]
    tpl = TEMPLATES[key]
    res = pd.read_csv(folder / "results.csv", encoding="utf-8-sig")
    rep = Report(f"SimLink raporu — {tpl.title}", " · ".join(x for x in (_when(folder), f"klasör: {folder.name}") if x))
    n = 0

    def head(text):
        nonlocal n
        n += 1
        rep.blocks.append(Heading(f"{n}. {text}"))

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
        rep.blocks.append(Para(f"{len(cases)} durum çözüldü; değişen girdilerin her durumdaki değeri sonuç tablosunda.",
                               muted=True))

    mat = inp.get("material")
    if mat:
        head("Malzeme")
        table = np.asarray(mat["table"], float)
        rep.blocks.append(Table(["Özellik", "Değer"], [
            ["Kaynak", mat.get("source", "")], ["E", f"{fmt(mat['E'])} MPa"], ["ν", fmt(mat["nu"])],
            ["Akma gerilmesi", f"{fmt(table[0, 1])} MPa"]]))
        rep.blocks.append(Image(_chart([{"x": table[:, 0], "y": table[:, 1], "name": "Malzeme eğrisi (ANSYS'e giden)"}],
                                       "Plastik gerinim [-]", "Gerçek gerilme [MPa]"), "Malzeme eğrisi"))

    mesh_csv = folder / "ag_gecmisi.csv"
    if mesh_csv.exists():
        head("Ağ yakınsaması")
        mrows = []
        for i, r in res.iterrows():
            if pd.isna(r.get("ag_adimi")):
                continue
            flags = [f for f in str(r.get("uyarilar") or "").split("; ") if f.startswith("ağ")] if not pd.isna(
                r.get("uyarilar")) else []
            mrows.append([str(i + 1), f"{int(r['ag_adimi'])}. ağ", _value(r.get("ag_degisim_yuzde")),
                          ", ".join(flags) or "oturdu"])
        rep.blocks.append(Table(["Durum", "Seçilen ağ", "Son değişim %", "Sonuç"], mrows))
        mh = pd.read_csv(mesh_csv, encoding="utf-8-sig")
        first = mh[mh["durum"] == mh["durum"].min()]
        if len(first) > 1:
            rep.blocks.append(Image(_chart([{"x": first["eleman_sayisi"], "y": first["deger"], "name": tpl.main_output,
                                             "marker": "o"}], "Eleman sayısı", tpl.main_output, logx=True),
                                    f"Durum {int(first['durum'].iloc[0])}: ağ inceldikçe {tpl.main_output}"))

    head("Sonuçlar")
    outs = [c for c in res.columns if c not in specs and c not in META_COLS]
    header = ["Durum", "durum"] + varying + outs + ["referans", "ref. sapma %", "uyarılar"]
    trows = []
    for i, r in res.iterrows():
        trows.append([str(i + 1), str(r["durum"])] + [_value(r.get(k)) for k in varying + outs]
                     + [_value(r.get("referans")), _value(r.get("referans_sapma_yuzde")),
                        "" if pd.isna(r.get("uyarilar")) else str(r.get("uyarilar"))])
    rep.blocks.append(Table(header, trows))
    for i, r in res.iterrows():
        if not pd.isna(r.get("mesaj")) and str(r.get("mesaj")):
            rep.blocks.append(Para(f"Durum {i + 1}: {r['mesaj']}", muted=True))
    chart = _main_chart(key, folder, inp, res, cases)
    if chart:
        rep.blocks.append(chart)

    lines = _comparison(key, res)
    if lines:
        head("Testle karşılaştırma")
        rep.blocks += [Para(t) for t in lines]

    pics = []
    ok = [i for i, r in res.iterrows() if r["durum"] == "tamam"]
    for i in ok[:MAX_PICTURE_CASES]:
        for kind, label in PICTURE_LABELS.items():
            f = folder / f"case_{i + 1:03d}_{kind}.png"
            if f.exists():
                pics.append(Image(f.read_bytes(), f"Durum {i + 1} · {label}", 7.5))
    if pics:
        head("Resimler")
        rep.blocks += pics
        if len(ok) > MAX_PICTURE_CASES:
            rep.blocks.append(Para("Diğer durumların resimleri klasörde.", muted=True))

    inv = folder / "ters_cozum"
    if (inv / "denemeler.csv").exists() and (inv / "egri.csv").exists():
        head("Ters çözüm")
        rep.blocks += _inverse(inv, mat)
    return rep


def _curve(folder: Path, i: int) -> np.ndarray | None:
    f = folder / f"case_{i:03d}_curve.csv"
    return pd.read_csv(f).to_numpy(float) if f.exists() else None


def _main_chart(key, folder, inp, res, cases) -> Image | None:
    ok = [i for i, r in res.iterrows() if r["durum"] in ("tamam", "yakınsamadı")]
    if key == "plate":
        pts = sorted((cases[i]["d"] / cases[i]["W"], res.loc[i, "kt_net"]) for i in ok
                     if not pd.isna(res.loc[i].get("kt_net")))
        if not pts:
            return None
        dw = np.linspace(0.02, 0.9, 100)
        return Image(_chart([{"x": dw, "y": [kt_net_heywood(x, 1.0) for x in dw], "name": "Heywood (el hesabı)",
                              "color": TEST, "ls": "--", "lw": 1.6},
                             {"x": [p[0] for p in pts], "y": [p[1] for p in pts], "name": "ANSYS (SimLink)",
                              "marker": "o"}], "d/W", "Kt_net"), "Kt_net – d/W")
    if not ok:
        return None
    c = _curve(folder, ok[0] + 1)
    if c is None:
        return None
    p = cases[ok[0]]
    if key == "tensile":
        a0 = math.pi * p["D"] ** 2 / 4
        series = []
        tc = inp.get("test_curve")
        if tc:
            t = np.asarray(tc, float)
            series.append({"x": t[:, 0], "y": t[:, 1], "name": "Test", "color": TEST, "ls": "--", "lw": 1.6})
        series.append({"x": c[:, 0] / p["L0"], "y": c[:, 1] / a0, "name": "ANSYS (SimLink)"})
        return Image(_chart(series, "Mühendislik gerinimi [-]", "Mühendislik gerilmesi [MPa]"),
                     "Gerilme–gerinim (mühendislik)")
    series = []
    for j, t in enumerate(inp.get("test_curves") or []):
        pts = np.asarray(t["points"], float)
        series.append({"x": pts[:, 0], "y": pts[:, 1] / 1000, "name": re.sub(r"\.[^.]+$", "", t["name"]),
                       "color": ["#c8741f", OTHER][j % 2], "ls": "--", "lw": 1.6})
    series.append({"x": c[:, 0], "y": c[:, 1] / 1000, "name": "ANSYS (SimLink)", "lw": 2.6})
    return Image(_chart(series, "Uzama (ölçüm boyu) [mm]", "Kuvvet [kN]"), "Kuvvet–uzama")


def _comparison(key, res) -> list[str]:
    ok = res[res["durum"].isin(["tamam", "yakınsamadı"])]
    if ok.empty:
        return []
    r = ok.iloc[0]
    if key == "tensile" and not pd.isna(r.get("max_diff_pct", np.nan)):
        return [f"Test eğrisinden en büyük fark (UTS'ye kadar): %{fmt(r['max_diff_pct'])}, "
                f"UTS farkı: %{fmt(r['uts_diff_pct'])}"]
    if key == "notched" and not pd.isna(r.get("peak_diff_pct", np.nan)):
        return [f"ANSYS tepe kuvveti {fmt(r['F_max'] / 1000)} kN, test ortalamasından %{fmt(r['peak_diff_pct'])} "
                f"farklı (testler: {fmt(r['test_peak_min'] / 1000)}–{fmt(r['test_peak_max'] / 1000)} kN)"]
    return []


def _inverse(inv: Path, mat: dict | None) -> list:
    tr = pd.read_csv(inv / "denemeler.csv", encoding="utf-8-sig")
    good = tr.dropna(subset=["fark_yuzde"])
    out: list = []
    if not good.empty:
        best = good.loc[good["fark_yuzde"].idxmin()]
        out.append(Para(f"{len(tr)} deneme yapıldı. En iyi ayar w = {fmt(best['w'])}: tepeden sonra testle ortalama "
                        f"fark %{fmt(best['fark_yuzde'])}."))
    out.append(Table(["Deneme", "w", "Testle fark %"],
                     [[str(int(r["deneme"])), fmt(r["w"]), "çözülemedi" if pd.isna(r["fark_yuzde"]) else
                       fmt(r["fark_yuzde"])] for _, r in tr.iterrows()]))
    found = pd.read_csv(inv / "egri.csv").to_numpy(float)
    series = []
    if mat:
        old = np.asarray(mat["table"], float)
        series.append({"x": old[:, 0], "y": old[:, 1], "name": "Eski tahmin", "color": TEST, "ls": "--", "lw": 1.6})
    series.append({"x": found[:, 0], "y": found[:, 1], "name": "Bulunan", "color": OTHER})
    out.append(Image(_chart(series, "Plastik gerinim [-]", "Gerçek gerilme [MPa]"), "Malzeme eğrisi: eski ve bulunan"))
    out.append(Para(UNVERIFIED_NOTE, muted=True))
    return out
