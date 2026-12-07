"""Runs a list of cases through one MAPDL session, checks mesh and reference, writes a run folder."""
from __future__ import annotations

import json
import shutil
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pandas as pd

from simlink import cleanup
from simlink.session import start_mapdl
from simlink.templates.base import ConvergenceError

MESH_LIMIT_PCT = 2.0
MAX_LEVEL = 3  # four meshes; each halves the element size
DIED_MSG = "ANSYS beklenmedik şekilde kapandı"
STOPPED_MSG = "Çalışma yarıda kesildi; bu durum çözülmedi."


@dataclass
class CaseResult:
    params: dict
    status: str  # "tamam" | "geçersiz" | "hata" | "yakınsamadı"
    outputs: dict = field(default_factory=dict)
    reference: float | None = None
    ref_error_pct: float | None = None
    mesh_change_pct: float | None = None
    flags: list[str] = field(default_factory=list)
    message: str = ""
    pictures: dict = field(default_factory=dict)  # kind -> PNG file name in the run folder
    mesh: list = field(default_factory=list)  # every mesh solved: {"level", "n_elem", "value"}
    mesh_level: int | None = None  # the mesh the outputs come from
    pictures_ok: bool = True  # False when the model in memory is not the mesh the outputs come from


def default_out_root() -> Path:
    return Path.home() / "Documents" / "SimLink" / "runs"


def _pct(a: float, b: float) -> float:
    return abs(a - b) / abs(b) * 100.0


def _died(exc: BaseException) -> bool:
    return "MapdlExitedError" in type(exc).__name__


def _solve_case(template, mapdl, p: dict) -> CaseResult:
    key = template.main_output
    solved: list[dict] = []
    history: list[dict] = []
    flag = None
    for level in range(MAX_LEVEL + 1):
        try:
            out = dict(template.solve(mapdl, p, level))
        except ConvergenceError as exc:
            if not solved:
                outputs = dict(exc.outputs)
                outputs.pop("n_elem", None)
                return CaseResult(p, "yakınsamadı", outputs=outputs, message=str(exc))
            flag = "ağ yakınsamadı"
            break
        n_elem = out.pop("n_elem", None)
        solved.append(out)
        history.append({"level": level, "n_elem": n_elem, "value": out.get(key)})
        if level == 0:
            continue
        before, now = solved[-2].get(key), out.get(key)
        if before in (None, 0) or now is None:
            break  # nothing to measure the change on: two meshes, as before
        if _pct(now, before) <= MESH_LIMIT_PCT:
            break
        if level == MAX_LEVEL:
            flag = "ağ yetersiz"
    fine = solved[-1]
    res = CaseResult(p, "tamam", outputs=fine, mesh=history, mesh_level=history[-1]["level"])
    if len(solved) > 1 and solved[-2].get(key) not in (None, 0) and fine.get(key) is not None:
        res.mesh_change_pct = _pct(fine[key], solved[-2][key])
    if flag:
        res.flags.append(flag)
    if flag == "ağ yakınsamadı" and res.mesh_change_pct is not None and res.mesh_change_pct > MESH_LIMIT_PCT:
        res.flags.append("ağ yetersiz")  # the last change measured was still too big: not settled either
    if flag == "ağ yakınsamadı":
        try:  # pictures must show the chosen mesh, not the failed one
            template.solve(mapdl, p, res.mesh_level)
        except ConvergenceError:
            res.pictures_ok = False  # results stand; the model in memory is not the chosen mesh
    ref = template.reference(p)
    rkey = getattr(template, "reference_output", key)
    if ref is not None and ref != 0 and fine.get(rkey) is not None:
        res.reference = ref
        res.ref_error_pct = _pct(fine[rkey], ref)
        if res.ref_error_pct > template.tolerance * 100.0:
            res.flags.append("referanstan sapma")
    return res


def _pictures(template, mapdl, p: dict, folder: Path, index: int) -> dict:
    """Contour PNGs of the case just solved; never costs the results."""
    save = getattr(template, "save_pictures", None)
    if save is None:
        return {}
    try:
        return dict(save(mapdl, p, folder, index))
    except Exception:  # noqa: BLE001
        return {}


def _make_folder(root: Path, key: str) -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    folder = root / f"{stamp}_{key}"
    n = 2
    while folder.exists():
        folder = root / f"{stamp}-{n}_{key}"
        n += 1
    folder.mkdir(parents=True)
    return folder


def _write(folder: Path, template, cases: list[dict], results: list[CaseResult], meta: dict | None = None) -> None:
    """Rewritten after every case, so an interrupted study keeps what it finished."""
    inputs = {"template": template.key, "cases": cases}
    if hasattr(template, "extra_inputs"):
        inputs.update(template.extra_inputs())
    inputs.update(meta or {})
    (folder / "inputs.json").write_text(json.dumps(inputs, ensure_ascii=False, indent=2), encoding="utf-8")
    rows = []
    for i, r in enumerate(results, start=1):
        row = dict(r.params)
        row.update({k: v for k, v in r.outputs.items() if not isinstance(v, (list, tuple))})
        row.update(durum=r.status, referans=r.reference, referans_sapma_yuzde=r.ref_error_pct,
                   ag_degisim_yuzde=r.mesh_change_pct,
                   ag_adimi=None if r.mesh_level is None else r.mesh_level + 1, uyarilar="; ".join(r.flags), mesaj=r.message)
        rows.append(row)
        curve = r.outputs.get("curve")
        if curve:
            pd.DataFrame(list(curve), columns=["x", "y"]).to_csv(
                folder / f"case_{i:03d}_curve.csv", index=False)
    pd.DataFrame(rows).to_csv(folder / "results.csv", index=False, encoding="utf-8-sig")
    mesh = [{"durum": i, "ag": m["level"] + 1, "eleman_sayisi": m["n_elem"], "deger": m["value"]}
            for i, r in enumerate(results, start=1) for m in r.mesh]
    if mesh:  # every mesh solved, so a finished run folder can redraw the convergence chart
        pd.DataFrame(mesh).to_csv(folder / "ag_gecmisi.csv", index=False, encoding="utf-8-sig")


def _save_log(mapdl, folder: Path) -> None:
    """Keep ANSYS's own warnings/errors (file.err) next to the results."""
    try:
        src = Path(mapdl.directory) / "file.err"
        if src.exists():
            shutil.copyfile(src, folder / "mapdl.log")
    except Exception:  # noqa: BLE001 — a missing log must never cost the results
        pass


def _close(mapdl) -> None:
    try:
        mapdl.exit()
    except Exception:  # noqa: BLE001
        pass
    pid = getattr(getattr(mapdl, "_mapdl_process", None), "pid", None)
    if pid:
        cleanup.forget_pid(pid, cleanup.PID_FILE)  # closed cleanly: never kill this PID later


def run_study(template, cases: list[dict], mapdl_factory=start_mapdl,
              progress=lambda i, n: None, out_root: Path | None = None,
              on_update=lambda results, folder: None, meta: dict | None = None):
    """on_update(results, folder): called once the folder exists and after every case; anything
    it raises interrupts the study like a stop (finished cases kept, the rest marked).
    meta: extra keys for inputs.json (e.g. param_sources: where each box's value came from)."""
    n = len(cases)
    reasons = [template.validate(p) for p in cases]
    # Start ANSYS only if something needs solving; a start failure propagates before any file is written.
    mapdl = mapdl_factory() if any(r is None for r in reasons) else None
    results: list[CaseResult] = []
    try:
        folder = _make_folder(Path(out_root) if out_root else default_out_root(), template.key)
        on_update(results, folder)
        dead = False
        for i, (p, reason) in enumerate(zip(cases, reasons), start=1):
            if reason is not None:
                results.append(CaseResult(p, "geçersiz", message=reason))
            elif dead:
                results.append(CaseResult(p, "hata", message=DIED_MSG))
            else:
                try:
                    res = _solve_case(template, mapdl, p)
                    if res.status == "tamam" and res.pictures_ok:
                        res.pictures = _pictures(template, mapdl, p, folder, i)
                    results.append(res)
                except Exception as exc:  # one bad case must not stop the study
                    if _died(exc):
                        dead = True
                        results.append(CaseResult(p, "hata", message=DIED_MSG))
                    else:
                        results.append(CaseResult(p, "hata", message=f"{type(exc).__name__}: {exc}"))
            _write(folder, template, cases, results, meta)
            progress(i, n)
            on_update(results, folder)
    except BaseException:
        # stopped from outside (Stop button via on_update, Ctrl+C): keep finished cases, mark the rest
        if "folder" in locals():
            results += [CaseResult(p, "hata", message=STOPPED_MSG) for p in cases[len(results):]]
            _write(folder, template, cases, results, meta)
            try:  # let the caller see exactly the rows that were written
                on_update(results, folder)
            except BaseException:  # noqa: BLE001 — the original error is the one to raise
                pass
        raise
    finally:
        if mapdl is not None:
            if "folder" in locals():
                _save_log(mapdl, folder)
            _close(mapdl)
    return results, folder
