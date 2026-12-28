"""Server part of the Malzeme step: its routes under /api/mat."""
from __future__ import annotations

import logging
import os
import re
import shutil
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, FastAPI, File, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response

from materialfit.ansys_export import apdl_snippet, workbench_csv
from materialfit.io import guess_columns, guess_continuation, guess_mode, load_table, load_tables
from materialfit.notes import InputError

from . import store
from .analysis import AnalyzeIn, AverageIn, analyze_specimen, run_analysis, run_average
from .i18n import column, t, tr
from .serialize import analysis_json, average_json
from .summary import Specimen as SummarySpecimen
from .summary import Summary, summary_xlsx

log = logging.getLogger("uvicorn.error")  # ends up in server.log
REPO = Path(__file__).resolve().parents[2]
SAMPLE_PATH = REPO / "samples" / "ornek_celik.csv"
SAMPLE_DEFAULTS = {"A0": 78.5, "L0": 50}
PREFIX = "/api/mat"
router = APIRouter(prefix=PREFIX)


class SummaryIn(AnalyzeIn):
    title: str = ""
    lang: Literal["tr", "en"] = "tr"


class AverageSummaryIn(AverageIn):
    title: str = ""
    lang: Literal["tr", "en"] = "tr"


MODE_LABEL = {"stress_strain": "Gerilme–Gerinim", "force_extension": "Kuvvet–Uzama"}
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


ALPHA_FROM = {"varsayılan": "varsayılan", "kullanıcı": "elle", "Z": "Z'den"}


def _blend(ext: dict | None, body) -> list[tuple[str, object]]:
    """Z and the α that was really used, with where it came from."""
    w, rows = body.lang, []
    used = ext is not None and ext["alpha_source"] == "Z"
    if body.z_pct is not None:
        rows.append(("Z (%)" if used else "Z (%, kullanılmadı)", body.z_pct))
    if ext is not None:
        how = {"clipped": "Z'ye göre sınırlandı", "undetermined": "varsayılan"}.get(ext["alpha_status"]) if used else None
        rows += [("α (Swift payı)", ext["alpha"]), ("α kaynağı", t(w, how or ALPHA_FROM[ext["alpha_source"]]))]
    return rows


def _range_choice(source: str, manual: str, lang: str) -> str:
    return {"fixed": t(lang, "kullanılmadı (E sabit)"), "unload": t(lang, "kullanılmadı (E boşaltma eğimlerinden)")}.get(source, manual)


def _area(v):
    """A₀ calculated from the sizes comes with every digit; a typed one has fewer and stays."""
    return "—" if v is None else float(f"{v:.6g}") if isinstance(v, float) else v


def _settings(mode, x_col, y_col, x2_col, A0, L0, body, manual_range, data) -> list[tuple[str, object]]:
    """Setting names are translated when the workbook is written; the values here are already in body.lang."""
    w = body.lang
    rows = [("Veri türü", t(w, MODE_LABEL.get(mode, mode))), ("X sütunu", x_col), ("Y sütunu", y_col)]
    if x2_col:
        rows.append(("Devam sütunu", column(w, x2_col)))
    if mode != "stress_strain":
        rows += [("A₀ (mm²)", _area(A0)), ("L₀ (mm)", "—" if L0 is None else L0)]
    rows.append(("ν", body.nu))
    if body.E_fixed is not None:
        rows.append(("E sabit (GPa, elle girildi)", body.E_fixed / 1000))
    rows += _blend(data["charts"]["ext"], body)
    rows.append(("E hesap aralığı seçimi", _range_choice(data["results"]["E_source"], manual_range, w)))
    return rows


def _col(lang: str, file_id: str, name: str) -> str:
    """A column name as shown: the app's own sample file is translated, a user's file is not."""
    return tr(lang, name) if store.get(file_id).is_sample else column(lang, name)


def _measured(data: dict) -> list[tuple[str, object]]:
    m = data["results"].get("E_measured")
    return [] if m is None else [("Veriden ölçülen E (GPa)", round(m / 1000, 1))]


def _notes(data: dict) -> list[str]:
    return [n["text"] for n in data["notes"]]


def single_summary(body: SummaryIn) -> Summary:
    a, auto = run_analysis(body)
    data = analysis_json(a, auto)
    return Summary(
        title=body.title.strip(), files=[store.get(body.file_id).name], results=data["results"],
        settings=_settings(body.mode, _col(body.lang, body.file_id, body.x_col),
                           _col(body.lang, body.file_id, body.y_col), body.x2_col, body.A0, body.L0, body,
                           t(body.lang, "elle" if body.range else "otomatik"), data) + _measured(data),
        notes=_notes(data), e_range=tuple(a.elastic.stress_range), r2=a.elastic.r2, lang=body.lang,
        placed=a.e_source != "fit")


def average_summary(body: AverageSummaryIn) -> Summary:
    avg, included, members = run_average(body)
    data = average_json(avg, included, members)
    first = body.specimens[0]
    specimens, names = [], []
    for n, (s, m) in enumerate(zip(body.specimens, members), 1):
        try:
            name = store.get(s.file_id).name
            names.append(re.sub(r" #\d+$", "", name))  # describe_all's number, not one of the file's own
        except InputError:  # its file is gone: run_average went on without it
            name = t(body.lang, "{n}. numune", n=n)
        if m["error"]:
            specimens.append(SummarySpecimen(name, s.included, None, error=m["error"]))
            continue
        a = analyze_specimen(s.file_id, s.mode, s.x_col, s.y_col, s.A0, s.L0, s.range, s.x2_col, body.E_fixed)
        specimens.append(SummarySpecimen(
            name, s.included, analysis_json(a, a.elastic.stress_range)["results"],
            e_range=tuple(a.elastic.stress_range), A0=_area(s.A0) if s.mode == "force_extension" and s.A0 is not None else None,
            L0=s.L0 if s.mode == "force_extension" else None, mode=MODE_LABEL[s.mode]))
    files = list(dict.fromkeys(names))
    same = lambda k: len({getattr(s, k) for s in body.specimens}) == 1  # noqa: E731
    varies = t(body.lang, "numuneye göre")
    manual = sum(s.range is not None for s in body.specimens)
    return Summary(
        title=body.title.strip(), files=files, results=data["results"], sd=data["stats"]["sd"],
        settings=_settings(first.mode if same("mode") else "numuneye göre", column(body.lang, first.x_col) if same("x_col") else varies,
                           column(body.lang, first.y_col) if same("y_col") else varies, first.x2_col if same("x2_col") else varies,
                           first.A0 if same("A0") else t(body.lang, "numuneye göre (Numuneler sayfası)"),
                           first.L0 if same("L0") else varies, body,
                           t(body.lang, "otomatik") if not manual else t(body.lang, "{n} numunede elle", n=manual), data) + _measured(data),
        notes=_notes(data), specimens=specimens, lang=body.lang, placed=all(a.e_source != "fit" for a in included))


def xlsx_response(s: Summary) -> Response:
    return Response(summary_xlsx(s), media_type=XLSX,
                    headers={"Content-Disposition": 'attachment; filename="simlink_ozet.xlsx"'})


def error_response(status: int, message: str, field: str) -> JSONResponse:
    return JSONResponse({"error": {"message": message, "field": field}}, status_code=status)


def describe_all(dfs, name: str) -> dict:
    """The first specimen of the file, with the file's other specimens (if any) under "more"."""
    if len(dfs) == 1:
        return describe(dfs[0], name, False)
    infos = [describe(df, f"{name} #{k + 1}", False) for k, df in enumerate(dfs)]
    infos[0]["more"] = infos[1:]
    return infos[0]


def describe(df, name: str, is_sample: bool) -> dict:
    cols = [str(c) for c in df.columns]
    xi, yi = guess_columns(cols)
    x2 = guess_continuation(cols, (xi, yi))
    return {
        "file_id": store.put(df, name, is_sample),
        "name": name,
        "rows": int(len(df)),
        "columns": cols,
        "guess": [xi, yi],
        "guess_x2": x2,
        "mode_guess": guess_mode(cols, yi),
        "is_sample": is_sample,
        "defaults": dict(SAMPLE_DEFAULTS) if is_sample else {"A0": df.attrs.get("A0"), "L0": df.attrs.get("L0")},
        # A0/L0 read from the file itself (shown as "dosyadan" next to the boxes)
        "defaults_from_file": not is_sample and ("A0" in df.attrs or "L0" in df.attrs),
        "more": [],
    }


def csv_response(a) -> Response:
    if len(a.table) == 0:
        return error_response(
            409, "Plastisite tablosu yok: Rp0,2 ya da pekleşme eğrisi belirlenemedi. ANSYS'te yalnızca E ve ν gir.", "genel")
    return Response(workbench_csv(a.table), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="simlink_malzeme.csv"'})


@router.post("/load")
async def load(file: UploadFile = File(...)):
    name = file.filename or "dosya"
    return describe_all(load_tables(await file.read(), name), name)


@router.post("/analyze")
def analyze_endpoint(body: AnalyzeIn):
    a, auto = run_analysis(body)
    return analysis_json(a, auto)


@router.post("/export/csv")
def export_csv(body: AnalyzeIn):
    return csv_response(run_analysis(body)[0])


@router.post("/export/apdl")
def export_apdl(body: AnalyzeIn):
    a, _ = run_analysis(body)
    return {"text": apdl_snippet(a.elastic.E, a.nu, a.table)}


@router.post("/export/summary")
def export_summary(body: SummaryIn):
    return xlsx_response(single_summary(body))


@router.post("/average/summary")
def average_summary_endpoint(body: AverageSummaryIn):
    return xlsx_response(average_summary(body))


@router.post("/average")
def average_endpoint(body: AverageIn):
    return average_json(*run_average(body))


@router.post("/average/csv")
def average_csv(body: AverageIn):
    return csv_response(run_average(body)[0].analysis)


@router.post("/average/apdl")
def average_apdl(body: AverageIn):
    a = run_average(body)[0].analysis
    return {"text": apdl_snippet(a.elastic.E, a.nu, a.table)}


@router.post("/sample")
def sample():
    df = load_table(str(SAMPLE_PATH), SAMPLE_PATH.name)
    return describe(df, SAMPLE_PATH.name, True)


def owns(request: Request) -> bool:
    """True for requests to the Malzeme routes: they have their own error JSON."""
    return request.url.path == PREFIX or request.url.path.startswith(PREFIX + "/")


def validation_response(exc: RequestValidationError) -> JSONResponse:
    loc = exc.errors()[0].get("loc", ())
    return error_response(422, "Geçersiz istek.", str(loc[-1]) if loc else "genel")


def unexpected_response(exc: Exception) -> JSONResponse:
    log.error("unexpected error", exc_info=exc)
    return error_response(500, "Beklenmeyen hata.", "genel")


def copy_old_files(dest: Path) -> None:
    """Uploads of the old MaterialFit app stay usable (recent works point at them): copy, never move."""
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    old = Path(base) / "MaterialFit" / "files"
    try:
        if not old.is_dir() or old.resolve() == dest.resolve():
            return
        dest.mkdir(parents=True, exist_ok=True)
        names = [f for f in old.iterdir() if f.is_file()]
    except OSError:
        log.warning("old MaterialFit files could not be listed", exc_info=True)
        return
    for f in names:
        try:
            if not (dest / f.name).exists():
                part = dest / f"{f.name}.tmp"  # a copy cut short never stands under the real name
                shutil.copy2(f, part)
                os.replace(part, dest / f.name)
        except OSError:  # a locked file must not stop the others, or the server from starting
            log.warning("could not copy old MaterialFit file %s", f.name, exc_info=True)


def register(app: FastAPI, spath: Path) -> None:
    """Serve the Malzeme routes under /api/mat; its uploads live next to SimLink's settings file."""
    files = Path(spath).parent / "files"
    store.configure(files)
    copy_old_files(files)

    @app.exception_handler(InputError)
    async def _input_error(_: Request, exc: InputError):
        return error_response(422, str(exc), exc.field)

    app.include_router(router)
