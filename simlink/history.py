"""Geçmiş çalışmalar: list the run folders and rebuild a finished run from its folder.

A run folder holds everything a run showed: inputs.json, results.csv, case_XXX_curve.csv, ag_gecmisi.csv and
the pictures. Opening an old run rebuilds the same rows the live run had, without ANSYS (so it cannot be refined)."""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from simlink import runner, scene3d
from simlink.report import PARTIAL, PICTURE_LABELS, TEMPLATES, _case_label
from simlink.part.template import PartTemplate
from simlink.templates.flat import TENSILE_KEYS

RUN_NAME = re.compile(r"^(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})(\d{2})(?:-(\d+))?_([a-z]+)$")
MONTHS = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]
MAX_RUNS = 300
KNOWN = {**TEMPLATES, PartTemplate.key: PartTemplate}  # Kendi parçan has no report and no curves
# results.csv columns that are not outputs
_META = {"durum", "referans", "referans_sapma_yuzde", "ag_degisim_yuzde", "ag_adimi", "uyarilar", "mesaj"}


def run_label(name: str) -> str:
    """'20261210-150646_notched' -> '10 Ara 15:06'."""
    m = RUN_NAME.match(name)
    if not m:
        return name
    y, mo, d, h, mi = m.group(1, 2, 3, 4, 5)
    return f"{int(d)} {MONTHS[int(mo) - 1]} {h}:{mi}"


def _order(path: Path):
    m = RUN_NAME.match(path.name)
    return (m.group(1, 2, 3, 4, 5, 6), int(m.group(7) or 1)) if m else (("",), 0)


def _num(v):
    return None if v is None or (isinstance(v, float) and np.isnan(v)) else (v.item() if hasattr(v, "item") else v)


def _range(vals: list[float], scale: float = 1.0) -> str:
    vals = [v / scale for v in vals if v is not None and np.isfinite(v)]
    if not vals:
        return ""
    lo, hi = min(vals), max(vals)
    return f"{lo:.3g}" if np.isclose(lo, hi) else f"{lo:.3g}–{hi:.3g}"


def _swept(cases: list[dict]) -> list[str]:
    if len(cases) < 2:
        return []
    return [k for k in cases[0] if len({round(float(c.get(k, 0)), 9) for c in cases}) > 1]


def list_runs(root: Path) -> list[dict]:
    """Every finished-enough run folder (it has results.csv), newest first."""
    root = Path(root)
    if not root.is_dir():
        return []
    out = []
    for f in sorted((p for p in root.iterdir() if p.is_dir() and RUN_NAME.match(p.name)), key=_order, reverse=True):
        if len(out) >= MAX_RUNS:
            break
        try:
            res = pd.read_csv(f / "results.csv", encoding="utf-8-sig")
            inp = json.loads((f / "inputs.json").read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001 — an interrupted or foreign folder is simply not listed
            continue
        key = inp.get("template") or RUN_NAME.match(f.name).group(8)
        if key not in KNOWN:
            continue
        ok = res[res["durum"] == "tamam"] if "durum" in res else res.iloc[0:0]
        if key == "plate":
            r = _range(ok["kt_net"].tolist()) if "kt_net" in ok else ""
            summary = f"Kt {r}" if r else ""
        elif key == "part":
            r = _range(ok["s_watch"].tolist()) if "s_watch" in ok else ""
            rough = "uyarilar" in ok and any(w in str(q) for q in ok["uyarilar"] for w in ("ağ yetersiz", "ağ yakınsamadı"))
            summary = f"{'≈ ' if rough else ''}{r} MPa" if r else ""
        else:
            r = _range(ok["F_max"].tolist(), 1000.0) if "F_max" in ok else ""
            summary = f"F_max {r} kN" if r else ""
        notes = [inp["part_name"]] if inp.get("part_name") else []
        swept = _swept(inp.get("cases") or [])
        if swept and key != "part":  # a part's size has no name here; its cases are counted anyway
            notes.append(f"{', '.join(swept)} taraması")
        if (f / "ters_cozum" / "egri.csv").exists():
            notes.append("ters çözüm var")
        out.append({"folder": str(f), "name": f.name, "label": run_label(f.name), "template": key,
                    "n": int(len(res)), "n_ok": int(len(ok)), "summary": summary, "note": " · ".join(notes)})
    return out


def load_run(folder: Path) -> dict:
    """A /api/run-like status of a finished run, rebuilt from its folder."""
    from webapi.serialize import case_json  # the same rows the live run sent

    folder = Path(folder)
    inp = json.loads((folder / "inputs.json").read_text(encoding="utf-8"))
    key = inp["template"]
    tpl = KNOWN[key]
    cases = inp.get("cases") or []
    res = pd.read_csv(folder / "results.csv", encoding="utf-8-sig")
    mh_path = folder / "ag_gecmisi.csv"
    mh = pd.read_csv(mh_path, encoding="utf-8-sig") if mh_path.exists() else None
    locals_ = [k for k, _, _ in getattr(tpl, "local_outputs", [])]
    rows = []
    for i, r in res.iterrows():
        p = dict(cases[i]) if i < len(cases) else {}
        outputs = {c: _num(r[c]) for c in res.columns
                   if c not in _META and c not in p and _num(r[c]) is not None}
        cf = folder / f"case_{i + 1:03d}_curve.csv"
        if cf.exists():
            c = pd.read_csv(cf).to_numpy(float)
            outputs["curve"] = [tuple(map(float, row)) for row in c]
            if key in TENSILE_KEYS and p:
                a0 = tpl.area(p)
                outputs["eng_curve"] = [(dl / p["L0"], f / a0) for dl, f in outputs["curve"]]
        flags = [x for x in str(_num(r.get("uyarilar")) or "").split("; ") if x]
        level = _num(r.get("ag_adimi"))
        res_i = runner.CaseResult(p, str(r["durum"]), outputs=outputs, reference=_num(r.get("referans")),
                                  ref_error_pct=_num(r.get("referans_sapma_yuzde")), flags=flags,
                                  message=str(_num(r.get("mesaj")) or ""),
                                  mesh_change_pct=_num(r.get("ag_degisim_yuzde")),
                                  mesh_level=None if level is None else int(level) - 1)
        res_i.pictures = {k: f"case_{i + 1:03d}_{k}.png" for k in PICTURE_LABELS
                          if (folder / f"case_{i + 1:03d}_{k}.png").exists()}
        scene = scene3d.scene_name(i + 1)
        res_i.scene = scene if (folder / scene).exists() else None
        if mh is not None:
            for _, m in mh[mh["durum"] == i + 1].iterrows():
                n, v = _num(m["eleman_sayisi"]), _num(m["deger"])
                step = {"level": int(m["ag"]) - 1, "n_elem": None if n is None else int(n), "value": v,
                        "local": {k: _num(m[k]) for k in locals_ if k in mh.columns}}
                if n is None and v is None:
                    step["failed"] = True
                res_i.mesh.append(step)
        if res_i.status == "tamam":
            runner._settle(tpl, res_i)
        res_i.can_refine = False  # the ANSYS model of this run is gone
        rows.append(case_json(res_i))
    status = {"state": "bitti", "i": len(rows), "n": len(rows), "rows": rows, "folder": str(folder), "error": None,
              "template": key, "stopping": False, "mode": "solve", "test_curve": inp.get("test_curve")}
    for k in ("test_curves", "specimen_curves"):
        if k in inp:
            status[k] = inp[k]
    if inp.get("asked"):  # kept since 2026-12-22
        status["inputs"] = inp["asked"]
    if inp.get("fracture"):
        status["fracture"] = inp["fracture"]
    return status


def run_curves(folder: Path) -> dict:
    """The curves of a run for the Karşılaştır overlay: engineering stress–strain (round/flat) or force–extension."""
    st = load_run(folder)
    key = st["template"]
    if key == "part":
        return {"template": key, "label": run_label(Path(folder).name), "curves": []}
    inp = json.loads((Path(folder) / "inputs.json").read_text(encoding="utf-8"))
    cases = inp.get("cases") or []
    curves = []
    if key == "plate":  # one Kt_net – d/W line, as the live chart draws it
        pts = sorted([r["params"]["d"] / r["params"]["W"], r["outputs"]["kt_net"]] for r in st["rows"]
                     if r["status"] == "tamam" and r["outputs"].get("kt_net") is not None)
        if pts:
            curves.append({"name": "Kt_net", "points": pts})
    for i, r in enumerate([] if key == "plate" else st["rows"]):
        pts = r["outputs"].get("eng_curve" if key in TENSILE_KEYS else "curve")
        if r["status"] in ("tamam", *PARTIAL) and pts:
            curves.append({"name": _case_label(cases, i), "points": [list(p) for p in pts]})
    return {"template": key, "label": run_label(Path(folder).name), "curves": curves}
