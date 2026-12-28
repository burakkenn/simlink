"""Runs a list of cases through one MAPDL session, checks mesh and reference, writes a run folder."""
from __future__ import annotations

import json
import logging
import math
import shutil
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pandas as pd

from simlink import meshstats, scene3d
from simlink.session import close_mapdl, start_mapdl
from simlink.templates.base import CaseError, ConvergenceError, TargetNotReached

MESH_LIMIT_PCT = 2.0
MAX_LEVEL = 3  # four meshes; each halves the element size
MAX_REFINE_LEVEL = 5  # "Ağı bir adım daha sıklaştır" goes up to six meshes
SHORT = "hedefe ulaşılamadı"  # the solver converged, the specimen was not pulled far enough
LOCAL_FLAG = "yerel değer oturmadı"
REFINE_STOPPED_MSG = "Ağ sıklaştırma yarıda kesildi; bu durum önceki ağda kaldı."
REFINE_DIED_MSG = "Ağ sıklaştırma yarıda kesildi: ANSYS kapandı; bu durum önceki ağda kaldı."
DIED_MSG = "ANSYS beklenmedik şekilde kapandı"
STOPPED_MSG = "Çalışma yarıda kesildi; bu durum çözülmedi."


@dataclass
class CaseResult:
    params: dict
    status: str  # "tamam" | "geçersiz" | "hata" | "yakınsamadı" | "hedefe ulaşılamadı"
    outputs: dict = field(default_factory=dict)
    reference: float | None = None
    ref_error_pct: float | None = None
    mesh_change_pct: float | None = None
    flags: list[str] = field(default_factory=list)
    message: str = ""
    pictures: dict = field(default_factory=dict)  # kind -> PNG file name in the run folder
    # every mesh solved: {"level", "n_elem", "value", "local": {key: value}, "seconds"} (+ "failed": True)
    mesh: list = field(default_factory=list)
    mesh_level: int | None = None  # the mesh the outputs come from
    pictures_ok: bool = True  # False when the model in memory is not the mesh the outputs come from
    unsettled: list[str] = field(default_factory=list)  # watched values (main or local) still moving > 2 %
    richardson: dict = field(default_factory=dict)  # key -> value on an infinitely fine mesh (3+ meshes)
    next_seconds: float | None = None  # rough time of one more mesh
    can_refine: bool = False  # "Ağı bir adım daha sıklaştır" may solve one more mesh
    refine_failed: bool = False  # a refine's finer mesh did not solve: no more refining
    mesh_blocked: bool = False  # the next finer mesh was tried and is too big or cannot be made
    compared: bool = True  # False: a swept size the uploaded tests are not of — no test comparison
    scene: str | None = None  # 3D data file in the run folder (scene3d); None: only the pictures


def default_out_root() -> Path:
    return Path.home() / "Documents" / "SimLink" / "runs"


def _pct(a: float, b: float) -> float:
    return abs(a - b) / abs(b) * 100.0


def _died(exc: BaseException) -> bool:
    return "MapdlExitedError" in type(exc).__name__


def _locals(template) -> list[str]:
    return [k for k, _, _ in getattr(template, "local_outputs", [])]


def _record(template, out: dict, level: int, seconds: float) -> dict:
    """One mesh-history row; takes n_elem out of the outputs."""
    return {"level": level, "n_elem": out.pop("n_elem", None), "value": out.get(template.main_output),
            "local": {k: out.get(k) for k in _locals(template)}, "seconds": seconds}


def _timed_solve(template, mapdl, p: dict, level: int) -> tuple[dict, float]:
    t0 = time.monotonic()
    out = dict(template.solve(mapdl, p, level))
    return out, time.monotonic() - t0


def _moved(template, before: float, now: float) -> float:
    """% by which the main output changed from the last mesh to this one; a template may know better what has to stand still."""
    own = template.moved_pct() if hasattr(template, "moved_pct") else None
    return _pct(now, before) if own is None else own


def _matches_test(p: dict, test_params: dict | None) -> bool:
    """A swept case is compared to the uploaded tests only at the tests' own size (the values before the sweep)."""
    return not test_params or all(math.isclose(float(p[k]), float(v), rel_tol=1e-9, abs_tol=1e-12)
                                  for k, v in test_params.items())


def _scope_outputs(template, res: CaseResult) -> None:
    if not res.compared:
        for k in getattr(template, "test_outputs", ()):
            res.outputs.pop(k, None)


def _judge_reference(template, p: dict, res: CaseResult) -> None:
    res.reference = res.ref_error_pct = None
    res.flags = [f for f in res.flags if f != "referanstan sapma"]
    if not res.compared and getattr(template, "reference_from_tests", False):
        return
    ref = template.reference(p)
    rkey = getattr(template, "reference_output", template.main_output)
    if ref is not None and ref != 0 and res.outputs.get(rkey) is not None:
        res.reference = ref
        res.ref_error_pct = _pct(res.outputs[rkey], ref)
        if res.ref_error_pct > template.tolerance * 100.0:
            res.flags.append("referanstan sapma")


def _settle(template, res: CaseResult) -> None:
    """Which watched values still move between the last two meshes, Richardson, and whether to offer a refine."""
    ok = [m for m in res.mesh if not m.get("failed")]
    key, keys = template.main_output, _locals(template)
    res.unsettled = []
    if len(ok) >= 2:
        c = res.mesh_change_pct
        if c is not None and c > MESH_LIMIT_PCT:
            res.unsettled.append(key)
        for k in keys:
            c = meshstats.change_pct(ok[-2]["local"].get(k), ok[-1]["local"].get(k))
            if c is not None and c > MESH_LIMIT_PCT:
                res.unsettled.append(k)
    res.flags = [f for f in res.flags if f != LOCAL_FLAG]
    if any(k in keys for k in res.unsettled):
        res.flags.append(LOCAL_FLAG)
    res.richardson = {}
    if len(ok) >= 3:
        n = [m["n_elem"] for m in ok]
        dim = getattr(template, "mesh_dim", 2)
        res.richardson[key] = meshstats.richardson([m["value"] for m in ok], n, dim)
        for k in keys:
            res.richardson[k] = meshstats.richardson([m["local"].get(k) for m in ok], n, dim)
    res.next_seconds = meshstats.next_seconds(ok)
    room = getattr(template, "room_for_more", None)
    res.can_refine = (bool(keys) and res.status == "tamam" and not res.refine_failed and not res.mesh_blocked and "ağ yakınsamadı" not in res.flags
                      and res.mesh_level is not None and res.mesh_level < MAX_REFINE_LEVEL and bool(res.unsettled)
                      and (room is None or room(ok)))


def _solve_case(template, mapdl, p: dict, compared: bool = True) -> CaseResult:
    key = template.main_output
    solved: list[dict] = []
    history: list[dict] = []
    flag, blocked = None, False
    can_mesh = getattr(template, "can_mesh", None)
    for level in range(MAX_LEVEL + 1):
        if level and can_mesh is not None and not can_mesh(level):
            flag, blocked = "ağ yetersiz", True
            break
        try:
            out, seconds = _timed_solve(template, mapdl, p, level)
        except ConvergenceError as exc:
            if not solved:
                outputs = dict(exc.outputs)
                outputs.pop("n_elem", None)
                status = SHORT if isinstance(exc, TargetNotReached) else "yakınsamadı"
                res = CaseResult(p, status, outputs=outputs, message=str(exc), compared=compared)
                _scope_outputs(template, res)
                return res
            flag = "ağ yakınsamadı"
            break
        history.append(_record(template, out, level, seconds))
        solved.append(out)
        if level == 0:
            continue
        before, now = solved[-2].get(key), out.get(key)
        if before in (None, 0) or now is None:
            break  # nothing to measure the change on: two meshes, as before
        if _moved(template, before, now) <= MESH_LIMIT_PCT:
            break
        if level == MAX_LEVEL:
            flag = "ağ yetersiz"
    fine = solved[-1]
    res = CaseResult(p, "tamam", outputs=fine, mesh=history, mesh_level=history[-1]["level"], mesh_blocked=blocked)
    if len(solved) > 1 and solved[-2].get(key) not in (None, 0) and fine.get(key) is not None:
        res.mesh_change_pct = _moved(template, solved[-2][key], fine[key])
    if flag:
        res.flags.append(flag)
    if flag == "ağ yakınsamadı" and res.mesh_change_pct is not None and res.mesh_change_pct > MESH_LIMIT_PCT:
        res.flags.append("ağ yetersiz")  # the last change measured was still too big: not settled either
    if flag == "ağ yakınsamadı":
        try:  # pictures must show the chosen mesh, not the failed one
            template.solve(mapdl, p, res.mesh_level)
        except ConvergenceError:
            res.pictures_ok = False  # results stand; the model in memory is not the chosen mesh
    res.compared = compared
    _scope_outputs(template, res)
    _judge_reference(template, p, res)
    _settle(template, res)
    return res


def _refine_case(template, mapdl, p: dict, res: CaseResult, folder: Path, index: int) -> None:
    """Solve the next finer mesh of a finished case; on failure the previous results stay."""
    level = res.mesh_level + 1
    t0 = time.monotonic()
    try:
        out, seconds = _timed_solve(template, mapdl, p, level)
    except ConvergenceError:
        res.mesh.append({"level": level, "n_elem": None, "value": None, "local": {}, "failed": True,
                         "seconds": time.monotonic() - t0})
        res.refine_failed = True
        res.message = ""  # nor does it here: this one ran to its end
        _settle(template, res)
        return
    before = res.outputs.get(template.main_output)
    out = {**{k: res.outputs[k] for k in getattr(template, "kept_outputs", ()) if k in res.outputs}, **out}
    res.message = ""  # an earlier "yarıda kesildi" no longer holds: the results are from the new mesh
    res.mesh.append(_record(template, out, level, seconds))
    res.outputs, res.mesh_level = out, level
    _scope_outputs(template, res)
    res.mesh_change_pct = None if before in (None, 0) or out.get(template.main_output) is None \
        else _moved(template, before, out[template.main_output])
    res.flags = [f for f in res.flags if f not in ("ağ yetersiz", "ağ yakınsamadı")]
    if res.mesh_change_pct is not None and res.mesh_change_pct > MESH_LIMIT_PCT:
        res.flags.append("ağ yetersiz")
    res.pictures_ok = True
    _judge_reference(template, p, res)
    res.pictures = _pictures(template, mapdl, p, folder, index)  # the old mesh's pictures would mislead
    if not res.pictures and getattr(template, "save_pictures", None) is not None:
        res.pictures_ok = False
    res.scene = _scene(template, mapdl, p, folder, index)
    _settle(template, res)


def _pictures(template, mapdl, p: dict, folder: Path, index: int) -> dict:
    """Contour PNGs of the case just solved; never costs the results. An older mesh's pictures never stay."""
    save = getattr(template, "save_pictures", None)
    if save is None:
        return {}
    try:
        for old in Path(folder).glob(f"case_{index:03d}_*.png"):
            old.unlink(missing_ok=True)
        return dict(save(mapdl, p, folder, index))
    except Exception:  # noqa: BLE001
        return {}


def _scene(template, mapdl, p: dict, folder: Path, index: int) -> str | None:
    """3D data of the case just solved; never costs the results. An older mesh's file never stays."""
    save = getattr(template, "save_scene", None)
    if save is None:
        return None
    try:
        (folder / scene3d.scene_name(index)).unlink(missing_ok=True)
        return save(mapdl, p, folder, index)
    except Exception:  # noqa: BLE001
        logging.exception("3D export of case %d failed", index)
        return None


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
    keys = _locals(template)
    mesh = [{"durum": i, "ag": m["level"] + 1, "eleman_sayisi": m["n_elem"], "deger": m["value"],
             **{k: m.get("local", {}).get(k) for k in keys}}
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
    close_mapdl(mapdl)


def run_study(template, cases: list[dict], mapdl_factory=start_mapdl,
              progress=lambda i, n: None, out_root: Path | None = None,
              on_update=lambda results, folder: None, meta: dict | None = None, test_params: dict | None = None):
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
                    res = _solve_case(template, mapdl, p, _matches_test(p, test_params))
                    if res.status == "tamam" and res.pictures_ok:
                        res.pictures = _pictures(template, mapdl, p, folder, i)
                        res.scene = _scene(template, mapdl, p, folder, i)
                    results.append(res)
                except Exception as exc:  # one bad case must not stop the study
                    if _died(exc):
                        dead = True
                        results.append(CaseResult(p, "hata", message=DIED_MSG))
                    else:
                        words = str(exc) if isinstance(exc, CaseError) else f"{type(exc).__name__}: {exc}"
                        results.append(CaseResult(p, "hata", message=words))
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


def refine_study(template, cases: list[dict], results: list[CaseResult], folder: Path, mapdl_factory=start_mapdl,
                 meta: dict | None = None, on_update=lambda results, folder: None) -> list[CaseResult]:
    """One more mesh for every case that offers it (can_refine), each one step finer.

    Results that were already good are never lost: a stop (on_update raising) or an ANSYS death leaves the
    cases not refined yet on their previous mesh with REFINE_STOPPED_MSG; the folder is rewritten each time."""
    pending = [i for i, r in enumerate(results) if r.can_refine]
    if not pending:
        return results
    folder = Path(folder)
    mapdl = mapdl_factory()

    def halt(msg=REFINE_STOPPED_MSG):
        for j in pending:
            results[j].message = msg
        _write(folder, template, cases, results, meta)

    try:
        while pending:
            i = pending[0]
            try:
                _refine_case(template, mapdl, cases[i], results[i], folder, i + 1)
            except Exception as exc:  # noqa: BLE001
                if _died(exc):
                    halt(REFINE_DIED_MSG)
                    pending = []
                    break
                results[i].message = f"Ağ sıklaştırma hatası: {type(exc).__name__}: {exc}"
                results[i].refine_failed = True
                _settle(template, results[i])
            pending.pop(0)
            _write(folder, template, cases, results, meta)
            on_update(results, folder)
    except BaseException:
        halt()  # stopped from outside: the rest keep their previous mesh
        raise
    finally:
        _save_log(mapdl, folder)
        _close(mapdl)
    return results
