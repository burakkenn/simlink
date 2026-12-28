"""FastAPI app of SimLink: the simulation routes, the settings and the built interface; Malzeme is in webapi/material."""
from __future__ import annotations

import gzip
import os
import re
import uuid
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

from materialfit.pipeline import E_FIXED_MIN
from simlink import calibrate, materials, runner, session
from simlink import fracture, history
from simlink import pictures, scene3d
from simlink import report as report_mod
from simlink.materials import COLS
from simlink.compare import read_test_curve
from simlink.outputs import OUTPUTS
from simlink.specimen import Notch, Specimen, prefill, prefill_notched
from simlink.sweep import grid
from simlink.templates.plate import PLATE
from simlink.templates.notched import KEEP, NotchedTemplate, make_notched, pull_from_tests
from simlink.templates.flat import TENSILE_KEYS, FlatTensileTemplate, make_flat
from simlink.templates.tensile import TensileTemplate, make_tensile

from . import calib, fake, jobs
from . import helper
from . import part as part_mod
from .errors import ApiError
from .material import main as matfit
from .material import store as matstore
from .material.analysis import AnalyzeIn, AverageIn, run_analysis, run_average
from . import settings as settings_mod
from . import store
from .serialize import material_json

REPO = Path(__file__).resolve().parent.parent
PICTURE_NAME = re.compile(r"^case_\d{3}_[a-z]+\.png$")
MAX_STEPS = 20  # per swept parameter, as in v1: at most 20 x 20 = 400 cases
# 409 with this field: the server holds another material than the page that asks (a second tab, a restart)
OTHER_MATERIAL = "material_id"
OTHER_MATERIAL_MSG = ("SimLink'teki malzeme bu sayfadakiyle aynı değil: başka bir sekmede değişmiş ya da SimLink yeniden "
                      "başlamış olabilir. Malzemeyi kontrol edip yeniden dene.")


class SettingsBody(BaseModel):
    """Only what is sent changes; the other setting stays as it was."""
    theme: Literal["light", "dark"] | None = None
    lang: Literal["tr", "en"] | None = None
    step: Literal["mat", "sim"] | None = None
    bay: Literal["own", "ready"] | None = None
    ai: Literal["on", "off"] | None = None
    ai_who: Literal["chatgpt", "claude"] | None = None


class SpecimenIn(BaseModel):
    shape: Literal["round", "flat"] = "round"
    D: float | None = None
    width: float | None = None
    thickness: float | None = None
    L0: float | None = None
    Lc: float | None = None
    R: float | None = None
    Dg: float | None = None


def describe(path: Path) -> dict:
    from materialfit.io import guess_columns
    try:
        cols = materials.read_columns(path)
    except ValueError as exc:
        raise ApiError(str(exc), "file") from exc
    xi, yi = guess_columns(cols)
    return {"file_id": store.put(path), "name": path.name, "columns": cols, "guess": [xi, yi]}


def material_answer(m, spec: Specimen | None) -> dict:
    """material_json plus, per template, the boxes this material fills and the sizes it lacks."""
    out = material_json(m)
    out["fills"], out["missing"] = {}, {}
    for key in ("plate", "tensile", "flat"):
        out["fills"][key], out["missing"][key] = prefill(key, spec, E=float(m.E), nu=float(m.nu))
    return out


class TableIn(BaseModel):
    """A Workbench table loaded in the Malzeme step; the table has no E and no ν, the user types them."""
    file_id: str
    E: float  # MPa
    nu: float = 0.3


class FitIn(BaseModel):
    """What the Malzeme step shows: exactly one of its analysis requests (single / average) or a loaded table."""
    single: AnalyzeIn | None = None
    average: AverageIn | None = None
    table: TableIn | None = None
    specimen: SpecimenIn | None = None  # only prefills the model sizes


TABLE_ID = re.compile(r"^[0-9a-f]{12}$")


def table_path(uploads: Path, file_id: str) -> Path:
    """A table's file, found on disk: a saved work reopens it after a server restart too."""
    try:
        files = list((uploads / file_id).iterdir()) if TABLE_ID.match(file_id) else []
    except FileNotFoundError:
        files = []
    except OSError as exc:
        raise ApiError(matstore.READ_FAILED, matstore.READ_FIELD) from exc
    if len(files) != 1:
        raise ApiError("Dosya bulunamadı, tekrar yükle.", "file")
    return files[0]


def table_json(path: Path) -> dict:
    """What the Malzeme step draws; E and ν do not matter here, they are typed afterwards."""
    try:
        m = materials.material_from_csv(path, E=E_FIXED_MIN, nu=0.3)
    except ValueError as exc:
        raise ApiError(str(exc), "file") from exc
    return {"file_id": path.parent.name, "name": path.name, "rows": m.table.to_numpy().tolist()}


def fit_material(body: FitIn, uploads: Path):
    """(material, specimen) from what the Malzeme step shows, so SimLink simulates exactly that."""
    if sum(x is not None for x in (body.single, body.average, body.table)) != 1:
        raise ApiError("Tek numune, ortalama ya da tablo: bunlardan tam biri gönderilmeli.", "material")
    try:
        spec = None
        if body.specimen is not None:
            spec = Specimen(**body.specimen.model_dump())
            reason = spec.validate()
            if reason:
                raise ValueError(reason)
        if body.table is not None:
            t = body.table
            m = materials.material_from_csv(table_path(uploads, t.file_id), E=t.E, nu=t.nu)
        elif body.single is not None:
            a, _ = run_analysis(body.single)
            m = materials.material_from_fit(a, a.curve.strain, a.curve.stress, a.nu,
                                            matstore.get(body.single.file_id).name)
        else:
            avg, included, _ = run_average(body.average)
            a = avg.analysis
            # one entry per included specimen that analysed (run_average skipped the others, in order)
            curves = [materials.from_zero(i, i.curve.strain, i.curve.stress) for i in included]
            extra = [{"name": n, "strain": e.tolist(), "stress": s.tolist()}
                     for n, (e, s) in zip(_included_names(body.average, included), curves)]
            m = materials.material_from_fit(a, a.curve.strain, a.curve.stress, a.nu,
                                            f"Ortalama ({len(included)} numune)", extra=extra)
    except ValueError as exc:  # materialfit's InputError is a ValueError: its message, in SimLink's error shape
        raise ApiError(str(exc), "material") from exc
    return m, spec


def _included_names(body: AverageIn, included: list) -> list[str]:
    """File names of the specimens run_average kept: included ones whose analysis did not fail."""
    from .material.analysis import analyze_specimen
    out = []
    for s in body.specimens:
        if not s.included:
            continue
        try:
            analyze_specimen(s.file_id, s.mode, s.x_col, s.y_col, s.A0, s.L0, s.range, s.x2_col, body.E_fixed)
        except Exception:  # noqa: BLE001 — the same specimens run_average skipped
            continue
        out.append(matstore.get(s.file_id).name)
    return out


class NotchIn(BaseModel):
    D: float | None = None
    d: float | None = None
    r: float | None = None
    Le: float | None = None


class CompareIn(BaseModel):
    files: list[str] = []
    x_col: str = ""
    y_col: str = ""
    notch: NotchIn | None = None


class RunRef(BaseModel):
    folder: str


class FractureIn(BaseModel):
    mode: Literal["test", "manual"]
    eps_f: float | None = None


class StudyIn(BaseModel):
    template: Literal["plate", "tensile", "notched", "flat"]
    base: dict[str, float]
    sweep: dict[str, tuple[float, float, int]] = {}
    fracture: FractureIn | None = None  # Çatlak başlangıcı card; None: off
    sources: dict[str, str] = {}  # param -> where its value came from (testten / elle / varsayılan …)
    material_id: str | None = None  # the material the page shows; None (a script): whatever the server holds


class MaterialRef(BaseModel):
    material_id: str | None = None  # as in StudyIn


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


def template_json(t) -> dict:
    return {"key": t.key, "title": t.title, "explanation_md": t.explanation_md,
            "main_output": t.main_output, "reference_output": getattr(t, "reference_output", t.main_output),
            "reference_label": t.reference_label, "tolerance_pct": round(t.tolerance * 100, 6),
            "outputs": {k: list(v) for k, v in OUTPUTS.items()},
            "local_outputs": [list(x) for x in getattr(t, "local_outputs", [])], "mesh_dim": getattr(t, "mesh_dim", 2),
            "params": [{"name": p.name, "label": p.label, "unit": p.unit, "default": p.default,
                        "min": p.min, "max": p.max} for p in t.params]}


def _open_in_file_manager(p: Path) -> None:
    if hasattr(os, "startfile"):
        os.startfile(p)  # noqa: S606 — a folder SimLink itself wrote
    else:
        import subprocess
        subprocess.Popen(["xdg-open", str(p)])


def create_app(dist_dir: Path | None = None, settings_path: Path | None = None,
               mapdl_factory=None, out_root: Path | None = None) -> FastAPI:
    app = FastAPI(title="SimLink")
    dist = Path(dist_dir) if dist_dir is not None else REPO / "web" / "dist"
    spath = Path(settings_path) if settings_path is not None else settings_mod.default_path()
    app.state.mapdl_factory = mapdl_factory
    env_root = os.environ.get("SIMLINK_OUT_ROOT")  # tests / e2e: never write into Belgeler
    app.state.out_root = out_root if out_root is not None else (Path(env_root) if env_root else None)
    app.state.material = None
    app.state.compare = []  # test curves of the row Test karşılaştırması
    app.state.job = jobs.Job()
    app.state.calib = calib.CalibJob()  # ters çözüm; never runs together with app.state.job
    # "Klasörü aç": the test stand-in opens nothing; tests swap in a recorder
    app.state.reveal = (lambda p: None) if fake.enabled() else _open_in_file_manager
    if mapdl_factory is None:
        mapdl_factory = fake.fake_factory if fake.enabled() else session.start_mapdl

    def wanted_material(material_id: str | None):
        """The server's one material, unless the page that asks shows another one."""
        m = app.state.material
        if material_id is not None and (m is None or m.id != material_id):
            raise ApiError(OTHER_MATERIAL_MSG, OTHER_MATERIAL, 409)
        return m

    def template_for(key: str, m, need_material: bool, frac=None):
        if key == "plate":
            t = PLATE
        elif m is None:
            if need_material:
                raise ApiError("Önce malzemeyi yükle.", "material")
            return None
        elif key == "notched":
            t = make_notched(m, app.state.compare)
        elif key == "flat":
            t = make_flat(m)
        else:
            t = make_tensile(m)
        if frac is not None:
            t.fracture = frac
            if frac.find and key in TENSILE_KEYS:
                t.run_to = max(x for x, _ in frac.tests)  # a smooth test breaks far past the force peak
        return fake.FakeSolve(t) if fake.enabled() else t

    def fracture_for(body: StudyIn, m) -> fracture.Fracture | None:
        if body.fracture is None or body.template == "plate":
            return None
        if body.template == "notched":
            points = fracture.notched_test_points(app.state.compare, KEEP)
        else:
            pt = fracture.smooth_test_point(m) if m else None
            points = [pt] if pt else []
        if body.fracture.mode == "manual":
            e = body.fracture.eps_f
            if e is None or not fracture.EPS_MIN <= e <= fracture.EPS_MAX:
                raise ApiError(f"Kritik eşdeğer plastik gerinim ε_f {fracture.EPS_MIN:g} ile {fracture.EPS_MAX:g} arasında olmalı.",
                               "fracture")
            return fracture.Fracture(e, points)
        if body.sweep:
            raise ApiError("Testten bulmak için tarama olmadan tek durum çöz.", "fracture")
        if not points:
            raise ApiError("Testten bulmak için kopmaya kadar giden bir test eğrisi gerekli: " +
                           ("Test karşılaştırması satırından yükle." if body.template == "notched" else
                            "malzemeyi çekme testi dosyasından yükle."), "fracture")
        return fracture.Fracture(None, points)

    def cases_for(body: StudyIn) -> list[dict]:
        if any(int(n) > MAX_STEPS for _, _, n in body.sweep.values()):
            # checked before grid(): 5000 x 5000 steps would build 25 million cases
            raise ApiError(f"Değer sayısı en fazla {MAX_STEPS} olabilir.", "sweep")
        try:
            return grid(dict(body.base), {k: tuple(v) for k, v in body.sweep.items()})
        except ValueError as exc:
            raise ApiError(str(exc), "sweep") from exc
    uploads = spath.parent / "uploads"

    async def save_upload(file: UploadFile) -> Path:
        folder = uploads / uuid.uuid4().hex[:12]  # own folder: a same-named upload never overwrites
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / Path(file.filename or "dosya.csv").name
        path.write_bytes(await file.read())
        return path

    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError):
        return error_response(exc.status, str(exc), exc.field)

    @app.exception_handler(ValueError)
    async def _value_error(request: Request, exc: ValueError):
        if matfit.owns(request):  # the Malzeme routes have their own error JSON
            return matfit.unexpected_response(exc)
        return error_response(422, str(exc), "genel")

    @app.exception_handler(RequestValidationError)
    async def _validation_error(request: Request, exc: RequestValidationError):
        if matfit.owns(request):
            return matfit.validation_response(exc)
        loc = exc.errors()[0].get("loc", ())
        return error_response(422, "Geçersiz istek.", str(loc[-1]) if loc else "genel")

    @app.exception_handler(Exception)
    async def _unexpected(request: Request, exc: Exception):
        if matfit.owns(request):
            return matfit.unexpected_response(exc)
        return error_response(500, f"Beklenmeyen hata: {exc}", "genel")

    @app.get("/api/health")
    def health():
        return {"ok": True}

    @app.get("/api/settings")
    def get_settings():
        return settings_mod.load(spath)

    @app.put("/api/settings")
    def put_settings(body: SettingsBody):
        return settings_mod.change(spath, body.model_dump(exclude_none=True))

    @app.get("/api/templates")
    def templates():
        return [template_json(PLATE), template_json(TensileTemplate), template_json(NotchedTemplate),
                template_json(FlatTensileTemplate)]

    @app.post("/api/material/load")
    async def material_load(file: UploadFile = File(...)):
        return describe(await save_upload(file))

    @app.post("/api/material/table")
    async def material_table(file: UploadFile = File(...)):
        return table_json(await save_upload(file))

    @app.get("/api/material/table/{file_id}")
    def material_table_again(file_id: str):
        path = table_path(uploads, file_id)
        try:
            return table_json(path)
        except ApiError as exc:  # it was read once, so this is about reading it now, not about a missing file
            raise ApiError(str(exc), matstore.READ_FIELD) from exc

    @app.post("/api/material/fit")
    def material_fit(body: FitIn):
        m, spec = fit_material(body, uploads)
        # the same material again (the button, a reload) stays the same object: a ters çözüm of it is still good
        for held in (app.state.material, app.state.calib.material):
            if held is not None and held.same_as(m):
                m = held
                break
        app.state.material = m
        return {**material_answer(m, spec), "extra": None if m.extra is None else [e["name"] for e in m.extra]}

    @app.post("/api/compare")
    def compare(body: CompareIn):
        try:
            curves = [read_test_curve(store.get(f), body.x_col, body.y_col) for f in body.files]
            notch = Notch(**body.notch.model_dump()) if body.notch else None
            if notch is not None and any(v is not None and v <= 0 for v in vars(notch).values()):
                raise ValueError("Çentik ölçüleri sıfırdan büyük olmalı.")
        except ValueError as exc:
            app.state.compare = []  # what the card shows (nothing) is what a run compares with
            raise ApiError(str(exc), "compare") from exc
        app.state.compare = curves
        pull = pull_from_tests(curves)
        fills, missing = prefill_notched(notch if notch and any(vars(notch).values()) else None, pull)
        return {"curves": curves, "pull": pull, "fills": {"notched": fills}, "missing": {"notched": missing}}

    @app.post("/api/cases")
    def cases(body: StudyIn):
        cs = cases_for(body)
        t = template_for(body.template, app.state.material, need_material=False)
        reasons = [r for r in (t.validate(c) for c in cs) if r] if t is not None else []
        return {"n": len(cs), "n_invalid": len(reasons), "first_reason": reasons[0] if reasons else None}

    @app.post("/api/run")
    def run(body: StudyIn):
        # read once: another tab may change it while this run is set up
        mat = None if body.template == "plate" else wanted_material(body.material_id)
        template_for(body.template, mat, need_material=True)  # a missing material is the first thing to say
        frac = fracture_for(body, mat)
        t = template_for(body.template, mat, need_material=True, frac=frac)
        cs = cases_for(body)
        if app.state.calib.busy or app.state.part_job.busy:
            raise ApiError(jobs.BUSY_MSG, "run", 409)
        try:
            # the test curve of the material this run used, so a later material change can't mislabel the chart
            m = mat if body.template in TENSILE_KEYS else None
            extra = {"test_curve": material_json(m)["test_curve"] if m is not None else None}
            if body.template == "notched":
                extra["test_curves"] = list(app.state.compare)
            elif m is not None and m.extra is not None:  # the other specimens of an average, engineering
                extra["specimen_curves"] = [{"name": e["name"], "points": [list(p) for p in zip(e["strain"], e["stress"])]}
                                            for e in m.extra]
            if frac is not None:
                extra["fracture"] = frac.to_json()
            # what was asked for, so the page can tell whether its boxes still say the same
            asked = {"base": dict(body.base), "sweep": {k: list(v) for k, v in body.sweep.items()},
                     "fracture": body.fracture.model_dump() if frac is not None else None,
                     "material": mat.digest if mat is not None else None}
            app.state.job.start(t, cs, mapdl_factory, app.state.out_root, extra={**extra, "inputs": asked},
                                # the folder keeps its tests, and `asked` for when it is opened again
                                meta={"param_sources": dict(body.sources), **extra, "asked": asked},
                                # a swept case is compared to the tests only at the size before the sweep
                                test_params={k: body.base[k] for k in body.sweep if k in body.base} or None)
        except RuntimeError as exc:
            raise ApiError(str(exc), "run", 409) from exc
        return app.state.job.status()

    @app.post("/api/run/refine")
    def run_refine():
        if app.state.calib.busy or app.state.part_job.busy:
            raise ApiError(jobs.BUSY_MSG, "run", 409)
        try:
            app.state.job.refine(mapdl_factory)
        except RuntimeError as exc:
            raise ApiError(str(exc), "run", 409 if str(exc) == jobs.BUSY_MSG else 400) from exc
        return app.state.job.status()

    @app.get("/api/run")
    def run_status():
        return app.state.job.status()

    @app.post("/api/run/stop")
    def run_stop():
        app.state.job.stop()
        return {"ok": True}

    def shown_folder(run: str | None, field: str) -> str | None:
        """The folder of the run the server shows; `run`: the one on the page, refused when it is another."""
        folder = app.state.job.status()["folder"]
        if run is not None and run != folder:
            raise ApiError("Bu çalışma SimLink'te artık açık değil. Geçmiş'ten yeniden açıp tekrar dene.", field, 404)
        return folder

    @app.get("/api/run/csv")
    def run_csv(run: str | None = None):
        folder = shown_folder(run, "run")
        path = Path(folder) / "results.csv" if folder else None
        if path is None or not path.exists():
            raise ApiError("Henüz bir sonuç tablosu yok.", "run", 404)
        return FileResponse(path, media_type="text/csv", filename="results.csv")

    @app.get("/api/run/report/ready")
    def run_report_ready():
        """Which formats can be made here: the Save-as window only offers those."""
        return {"pdf": report_mod.find_edge() is not None}

    def report_answer(folder: Path, fmt: str, lang: str) -> Response:
        rep = report_mod.build(folder, lang)
        try:
            data = report_mod.to_pdf(rep) if fmt == "pdf" else report_mod.to_docx(rep)
        except report_mod.EdgeMissing as exc:
            raise ApiError(str(exc), "report", 503) from exc
        except RuntimeError as exc:  # Edge timed out / wrote nothing: its own Turkish message
            raise ApiError(str(exc), "report", 500) from exc
        media = "application/pdf" if fmt == "pdf" else             "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        name = f"{report_mod.file_stem(folder, lang)}.{fmt}"
        return Response(data, media_type=media, headers={"Content-Disposition": f'attachment; filename="{name}"'})

    @app.get("/api/run/report")
    def run_report(fmt: Literal["pdf", "docx"], lang: Literal["tr", "en"] = "tr", run: str | None = None):
        job = app.state.job
        folder = shown_folder(run, "report")
        if not folder or not (Path(folder) / "results.csv").exists():
            raise ApiError("Henüz bir çalışma yok.", "report", 404)
        if job.busy:
            raise ApiError("Çözüm sürüyor; bitince raporu kaydet.", "report", 409)
        if app.state.calib.busy:  # ters_cozum/ is still being written
            raise ApiError("Ters çözüm sürüyor; bitince raporu kaydet.", "report", 409)
        return report_answer(Path(folder), fmt, lang)

    def case_folder(name: str, run: str | None, v: int | None) -> str | None:
        """Where the file of a case is; None for the page of another run (`run`) or of another mesh (`v`): a refine
        rewrites the files, and the page of another tab may still show the older mesh's numbers."""
        job = app.state.job.status()
        i = int(name.split("_")[1]) - 1
        level = job["rows"][i]["mesh_level"] if 0 <= i < len(job["rows"]) else None
        return job["folder"] if (run is None or run == job["folder"]) and (v is None or v == (level or 0)) else None

    @app.get("/api/run/picture/{name}")
    def run_picture(name: str, run: str | None = None, v: int | None = None, lang: Literal["tr", "en"] = "tr"):
        folder = case_folder(name, run, v) if PICTURE_NAME.fullmatch(name) else None
        path = pictures.in_language(Path(folder) / name, lang) if folder else None
        if path is None or not path.is_file():
            raise ApiError("Bu görüntü yok.", "run", 404)
        # a refine rewrites the same file name: never let the browser keep the old mesh's picture
        return FileResponse(path, media_type="image/png", headers={"Cache-Control": "no-store"})

    @app.get("/api/run/scene/{name}")
    def run_scene(name: str, run: str | None = None, v: int | None = None):
        folder = case_folder(name, run, v) if scene3d.SCENE_NAME.fullmatch(name) else None
        path = Path(folder) / name if folder else None
        if path is None or not path.is_file():
            raise ApiError("Bu görüntü yok.", "run", 404)
        return scene_answer(path)

    def scene_answer(path: Path) -> Response:
        if not path.is_file():
            raise ApiError("Bu görüntü yok.", "run", 404)
        return Response(gzip.compress(path.read_bytes(), 5), media_type="application/json",
                        headers={"Content-Encoding": "gzip", "Cache-Control": "no-store"})

    def runs_root() -> Path:
        return Path(app.state.out_root) if app.state.out_root else runner.default_out_root()

    def run_folder(folder: str) -> Path:
        """A run folder inside the output folder; anything else is 'not found'."""
        root = runs_root().resolve()
        p = Path(folder).resolve()
        if p.parent != root or not (p / "results.csv").is_file() or not (p / "inputs.json").is_file():
            raise ApiError("Bu çalışma bulunamadı.", "history", 404)
        return runs_root() / p.name  # written as in the list: the page finds the open run by this path

    @app.get("/api/runs")
    def runs_list():
        return history.list_runs(runs_root())

    @app.post("/api/runs/open")
    def runs_open(body: RunRef):
        p = run_folder(body.folder)
        if app.state.calib.busy:
            raise ApiError(jobs.BUSY_MSG, "history", 409)
        if (p / part_mod.VIEW_NAME).exists():  # Kendi parçan has a page of its own
            raise ApiError("Bu çalışma bulunamadı.", "history", 404)
        try:
            app.state.job.show_old(history.load_run(p), history.run_label(p.name))
        except RuntimeError as exc:
            raise ApiError(str(exc), "history", 409) from exc
        return app.state.job.status()

    @app.post("/api/runs/back")
    def runs_back():
        try:
            app.state.job.back()
        except RuntimeError as exc:
            raise ApiError(str(exc), "history", 409 if str(exc) == jobs.BUSY_MSG else 400) from exc
        return app.state.job.status()

    @app.post("/api/runs/reveal")
    def runs_reveal(body: RunRef):
        """Shows a run folder in the file manager; only SimLink's own run folders."""
        app.state.reveal(run_folder(body.folder))
        return {"ok": True}

    @app.get("/api/runs/curves")
    def runs_curves(folder: str):
        return history.run_curves(run_folder(folder))

    @app.post("/api/calibrate")
    def calibrate_start(body: MaterialRef | None = None):
        m = wanted_material(body.material_id if body else None)
        if m is None or m.eng_strain is None:
            raise ApiError("Önce test eğrili bir malzeme yükle.", "calibrate")
        if calibrate.target_range(m) is None:
            raise ApiError("Testte boyun sonrası veri yok.", "calibrate")
        js = app.state.job.status()
        if app.state.job.busy or app.state.calib.busy or app.state.part_job.busy:
            raise ApiError(jobs.BUSY_MSG, "calibrate", 409)
        # a stopped or failed refine leaves the run's results as they were: still a good start
        finished = js["state"] == jobs.DONE or (js.get("mode") == "refine" and js["state"] in (jobs.STOPPED, jobs.FAILED))
        if js["template"] not in TENSILE_KEYS or not finished or not js["rows"] or not js["folder"]:
            raise ApiError("Önce Çekme numunesini Çöz; ölçüler ve ağ oradan alınır.", "calibrate")
        if js.get("old"):
            raise ApiError("Ters çözüm için önce bu çalışmayı yeniden Çöz.", "calibrate")
        if len(js["rows"]) > 1:
            raise ApiError("Ters çözüm için tarama olmadan tek durum çöz.", "calibrate")
        row = js["rows"][0]
        if row["status"] != "tamam" or (js.get("inputs") or {}).get("material") not in (m.digest, *m.came_from):
            raise ApiError("Önce Çekme numunesini bu malzemeyle Çöz; ölçüler ve ağ oradan alınır.", "calibrate")
        level = row.get("mesh_level")
        try:
            app.state.calib.start(m, row["params"], 1 if level is None else int(level),
                                  Path(js["folder"]) / "ters_cozum", mapdl_factory, key=js["template"])
        except RuntimeError as exc:  # two presses at once
            raise ApiError(str(exc), "calibrate", 409) from exc
        return app.state.calib.status(app.state.material)

    @app.get("/api/calibrate")
    def calibrate_status():
        return app.state.calib.status(app.state.material)

    @app.post("/api/calibrate/stop")
    def calibrate_stop():
        app.state.calib.stop()
        return {"ok": True}

    @app.post("/api/calibrate/apply")
    def calibrate_apply(body: MaterialRef | None = None):
        c, m = app.state.calib, app.state.material
        if c.busy:
            raise ApiError(jobs.BUSY_MSG, "calibrate", 409)
        # the page that asks may show another tab's material although the searched one is current here
        if c.is_stale(m) or (body and body.material_id and not c.is_for(body.material_id)):
            raise ApiError("Malzeme değişti; ters çözümü yeniden çalıştır.", "calibrate", 409)
        if m is None or m is not c.applied:
            if c.is_worse():
                raise ApiError("Bulunan eğri eski tahminden iyi değil; eski tahmin kalıyor.", "calibrate", 409)
            new = c.new_material()
            if new is None:
                raise ApiError("Kullanılacak bir eğri yok.", "calibrate", 409)
            c.applied = app.state.material = m = new
        return material_json(m)

    @app.get("/api/calibrate/csv")
    def calibrate_csv():
        st = app.state.calib.status(app.state.material)
        path = Path(st["folder"]) / "egri.csv" if st["folder"] and st["best"] else None
        if path is None or not path.exists():
            raise ApiError("Henüz bulunan bir eğri yok.", "calibrate", 404)
        return FileResponse(path, media_type="text/csv", filename="ters_cozum_egri.csv")

    part_mod.register(app, spath.parent / "parts", mapdl_factory,
                      lambda: app.state.job.busy or app.state.calib.busy or app.state.part_job.busy, run_folder, scene_answer, report_answer)
    matfit.register(app, spath)  # the Malzeme routes under /api/mat

    helper.register(app, spath)  # Yardımcı, under /api/ai

    # ---- static front end: mounted last so the catch-all never shadows an API route
    if dist.exists():
        app.mount("/", SpaStaticFiles(directory=dist, html=True), name="static")
    return app


app = create_app()
