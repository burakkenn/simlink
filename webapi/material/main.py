"""FastAPI app for the MaterialFit UI."""
from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

from materialfit.ansys_export import apdl_snippet, workbench_csv
from materialfit.average import average
from materialfit.elastic import auto_elastic_range, fixed_modulus
from materialfit.io import (guess_columns, guess_continuation, guess_mode, load_table, load_tables,
                           to_engineering)
from materialfit.notes import InputError, Note
from materialfit.pipeline import analyze, check_E_fixed, check_points

from . import settings as settings_mod
from . import store
from .i18n import column, t, tr
from .serialize import analysis_json, average_json, member_json
from .summary import Specimen as SummarySpecimen
from .summary import Summary, summary_xlsx

log = logging.getLogger("uvicorn.error")  # ends up in server.log
REPO = Path(__file__).resolve().parent.parent
SAMPLE_PATH = REPO / "samples" / "ornek_celik.csv"
SAMPLE_DEFAULTS = {"A0": 78.5, "L0": 50}


class SettingsBody(BaseModel):
    """Only what is sent changes; the other setting stays as it was."""
    theme: Literal["light", "dark"] | None = None
    lang: Literal["tr", "en"] | None = None


class AnalyzeIn(BaseModel):
    file_id: str
    mode: Literal["stress_strain", "force_extension"]
    x_col: str
    y_col: str
    A0: float | None = None
    L0: float | None = None
    nu: float = 0.3
    z_pct: float | None = None
    alpha: float | None = None
    range: tuple[float, float] | None = None
    x2_col: str | None = None
    E_fixed: float | None = None  # MPa; typed in by the user, replaces the measured E


class SpecimenIn(BaseModel):
    file_id: str
    mode: Literal["stress_strain", "force_extension"]
    x_col: str
    y_col: str
    A0: float | None = None
    L0: float | None = None
    range: tuple[float, float] | None = None
    included: bool = True
    x2_col: str | None = None


class AverageIn(BaseModel):
    specimens: list[SpecimenIn]
    E_fixed: float | None = None  # MPa; the same for every specimen
    nu: float = 0.3
    z_pct: float | None = None
    alpha: float | None = None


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


def _settings(mode, x_col, y_col, x2_col, A0, L0, body, manual_range, data) -> list[tuple[str, object]]:
    """Setting names are translated when the workbook is written; the values here are already in body.lang."""
    w = body.lang
    rows = [("Veri türü", t(w, MODE_LABEL.get(mode, mode))), ("X sütunu", x_col), ("Y sütunu", y_col)]
    if x2_col:
        rows.append(("Devam sütunu", column(w, x2_col)))
    if mode != "stress_strain":
        rows += [("A₀ (mm²)", "—" if A0 is None else A0), ("L₀ (mm)", "—" if L0 is None else L0)]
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
    specimens = []
    for s, m in zip(body.specimens, members):
        name = store.get(s.file_id).name
        if m["error"]:
            specimens.append(SummarySpecimen(name, s.included, None, error=m["error"]))
            continue
        a = analyze_specimen(s.file_id, s.mode, s.x_col, s.y_col, s.A0, s.L0, s.range, s.x2_col, body.E_fixed)
        specimens.append(SummarySpecimen(
            name, s.included, analysis_json(a, a.elastic.stress_range)["results"],
            e_range=tuple(a.elastic.stress_range), A0=s.A0 if s.mode == "force_extension" else None,
            L0=s.L0 if s.mode == "force_extension" else None, mode=MODE_LABEL[s.mode]))
    files = list(dict.fromkeys(store.get(s.file_id).name.split(" #")[0] for s in body.specimens))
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
        notes=_notes(data), specimens=specimens, lang=body.lang, placed=body.E_fixed is not None)


def xlsx_response(s: Summary) -> Response:
    return Response(summary_xlsx(s), media_type=XLSX,
                    headers={"Content-Disposition": 'attachment; filename="materialfit_ozet.xlsx"'})


class SpaStaticFiles(StaticFiles):
    """Serve the built front end; unknown non-API paths fall back to index.html."""

    async def get_response(self, path, scope):
        try:
            res = await super().get_response(path, scope)
        except StarletteHTTPException as exc:
            if exc.status_code == 404 and not path.startswith("api/"):
                res = await super().get_response("index.html", scope)
            else:
                raise
        if not path.startswith("assets/"):
            # the page itself is always checked again, so an update shows up on the next reload;
            # files under assets/ carry a content hash in their name and may be cached
            res.headers["Cache-Control"] = "no-cache"
        return res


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


def readable(exc: Exception) -> InputError:
    """An unexpected numeric failure (e.g. LinAlgError) as a message the user can act on."""
    log.error("analysis failed", exc_info=exc)
    return InputError("Bu veriyle hesap yapılamadı. "
                      "Sütun seçimini, veri türünü ve E hesap aralığını kontrol et.", "genel")


def run_analysis(body: AnalyzeIn):
    try:
        return _run_analysis(body)
    except InputError:
        raise
    except Exception as exc:  # noqa: BLE001 — shown to the user instead of a bare 500
        raise readable(exc) from exc


def _run_analysis(body: AnalyzeIn):
    entry = store.get(body.file_id)
    curve = to_engineering(entry.df, body.mode, body.x_col, body.y_col, A0=body.A0, L0=body.L0,
                           x2_col=body.x2_col)
    check_points(curve)
    a = analyze(curve, stress_range=body.range, nu=body.nu, reduction_area=z_fraction(body), alpha=body.alpha,
                E_fixed=body.E_fixed)
    # the range the automatic analysis would use (with unloading loops: where the E line sits)
    auto = a.elastic.stress_range if body.range is None or body.E_fixed is not None else (
        fixed_modulus(curve.strain, curve.stress, curve.unload_E).stress_range if curve.unload_E
        else auto_elastic_range(curve.strain, curve.stress))
    return a, auto


def z_fraction(body) -> float | None:
    if body.z_pct is None:
        return None
    if not 0 < body.z_pct < 100:
        raise InputError("Z 0 ile 100 arasında olmalı.", "Z")
    return body.z_pct / 100


@lru_cache(maxsize=128)
def analyze_specimen(file_id, mode, x_col, y_col, A0, L0, stress_range, x2_col=None, E_fixed=None):
    """Cached: ν, Z and α only affect the average, so changing them must not redo every specimen."""
    curve = to_engineering(store.get(file_id).df, mode, x_col, y_col, A0=A0, L0=L0, x2_col=x2_col)
    return analyze(curve, stress_range=stress_range, E_fixed=E_fixed)


def run_average(body: AverageIn):
    """(average, included analyses, one summary per specimen). Unusable specimens are skipped and noted."""
    check_E_fixed(body.E_fixed)  # the same for every specimen: an input error, not a bad specimen
    members, included, names, notes, first_error = [], [], [], [], None
    for s in body.specimens:
        try:
            try:
                a = analyze_specimen(s.file_id, s.mode, s.x_col, s.y_col, s.A0, s.L0, s.range, s.x2_col,
                                     body.E_fixed)
            except InputError:
                raise
            except Exception as exc:  # noqa: BLE001 — one bad specimen must not stop the average
                raise readable(exc) from exc
            name = store.get(s.file_id).name
        except InputError as exc:
            members.append({"E": None, "uts": None, "warn": True, "error": str(exc)})
            if s.included:
                first_error = first_error or exc
                notes.append(Note(f"{len(members)}. numune hesaplanamadı, ortalamaya girmedi: {exc}"))
            continue
        members.append(member_json(a))
        if s.included:
            included.append(a)
            names.append(name)
    if not included:
        raise first_error or InputError("En az bir numune seçili olmalı.", "genel")
    avg = average(included, names, nu=body.nu, reduction_area=z_fraction(body), alpha=body.alpha)
    avg.analysis.warnings[:0] = notes
    return avg, included, members


def csv_response(a) -> Response:
    if len(a.table) == 0:
        return error_response(
            409, "Plastisite tablosu yok: Rp0,2 ya da pekleşme eğrisi belirlenemedi. ANSYS'te yalnızca E ve ν gir.", "genel")
    return Response(workbench_csv(a.table), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="materialfit_ansys.csv"'})


def create_app(dist_dir: Path | None = None, settings_path: Path | None = None) -> FastAPI:
    app = FastAPI(title="MaterialFit")
    dist = Path(dist_dir) if dist_dir is not None else REPO / "web" / "dist"
    spath = Path(settings_path) if settings_path is not None else settings_mod.default_path()
    store.configure(spath.parent / "files")

    @app.exception_handler(InputError)
    async def _input_error(_: Request, exc: InputError):
        return error_response(422, str(exc), exc.field)

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError):
        loc = exc.errors()[0].get("loc", ())
        return error_response(422, "Geçersiz istek.", str(loc[-1]) if loc else "genel")

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, exc: Exception):
        log.error("unexpected error", exc_info=exc)
        return error_response(500, "Beklenmeyen hata.", "genel")

    @app.get("/api/health")
    def health():
        return {"ok": True}

    @app.get("/api/settings")
    def get_settings():
        return settings_mod.load(spath)

    @app.put("/api/settings")
    def put_settings(body: SettingsBody):
        data = {**settings_mod.load(spath), **body.model_dump(exclude_none=True)}
        settings_mod.save(spath, data)
        return data

    @app.post("/api/load")
    async def load(file: UploadFile = File(...)):
        name = file.filename or "dosya"
        return describe_all(load_tables(await file.read(), name), name)

    @app.post("/api/analyze")
    def analyze_endpoint(body: AnalyzeIn):
        a, auto = run_analysis(body)
        return analysis_json(a, auto)

    @app.post("/api/export/csv")
    def export_csv(body: AnalyzeIn):
        return csv_response(run_analysis(body)[0])

    @app.post("/api/export/apdl")
    def export_apdl(body: AnalyzeIn):
        a, _ = run_analysis(body)
        return {"text": apdl_snippet(a.elastic.E, a.nu, a.table)}

    @app.post("/api/export/summary")
    def export_summary(body: SummaryIn):
        return xlsx_response(single_summary(body))

    @app.post("/api/average/summary")
    def average_summary_endpoint(body: AverageSummaryIn):
        return xlsx_response(average_summary(body))

    @app.post("/api/average")
    def average_endpoint(body: AverageIn):
        return average_json(*run_average(body))

    @app.post("/api/average/csv")
    def average_csv(body: AverageIn):
        return csv_response(run_average(body)[0].analysis)

    @app.post("/api/average/apdl")
    def average_apdl(body: AverageIn):
        a = run_average(body)[0].analysis
        return {"text": apdl_snippet(a.elastic.E, a.nu, a.table)}

    @app.post("/api/sample")
    def sample():
        df = load_table(str(SAMPLE_PATH), SAMPLE_PATH.name)
        return describe(df, SAMPLE_PATH.name, True)

    if dist.exists():
        app.mount("/", SpaStaticFiles(directory=dist, html=True), name="static")
    return app


app = create_app()
