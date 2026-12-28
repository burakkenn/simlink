"""Kendi parçan: open a STEP part, solve it, open an old one. Its job is its own; the specimens' page never sees it."""
from __future__ import annotations

import base64
import hashlib
import json
import shutil
import threading
import time
import uuid
from collections import OrderedDict
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd
from fastapi import FastAPI, File, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from simlink import history
from simlink.part import assembly, beyond, doctor, live, many, mesher, resize
from simlink.part.loads import Load, Weight
from simlink.part.template import PartMaterial, PartTemplate, Setup, Sweep, SweepTemplate
from simlink.part.verdict import OVER, assembly_summary, summary
from simlink.templates.base import CaseError

from . import fake, jobs
from .errors import ApiError

STEP_NAME, VIEW_NAME = "parca.step", "parca.json"  # in the run folder
FILE_STEP, FILE_VIEW = "parca_dosya.step", "parca_dosya.json"  # the part as in the file, when other sizes were put on it
ONE_ONLY = "Ölçü değiştirme yalnız tek parçalı dosyalarda çalışıyor."
NO_ROOM = "Bu ölçülerden biri parçaya sığmıyor; aralığı daralt."
NO_FACE = "Seçtiğin yüzeylerden biri bu ölçülerin birinde kalmıyor; aralığı daralt."
KEPT = 6  # parts that stay open on the server
LOST = "Parça SimLink'te artık açık değil. STEP dosyasını yeniden seç."
CHANGED = "STEP dosyası açıldıktan sonra değişmiş; seçtiğin yüzeyler tutmayabilir. Dosyayı yeniden seç."
FIRST = "Parça çözülüyor. Önce bitmesini bekle ya da durdur."
_ARRAYS = {"points": "<f4", "tris": "<u4", "tri_face": "<u4"}


class LoadIn(BaseModel):
    face: int
    value: float
    unit: Literal["N", "MPa"]
    dir: Literal["n", "X", "Y", "Z", "v"]
    sign: Literal[1, -1] = 1
    way: tuple[float, float, float] | None = None
    play: float | None = None


class WeightIn(BaseModel):
    dir: Literal["X", "Y", "Z"] = "Z"
    sign: Literal[1, -1] = -1


class PartMaterialIn(BaseModel):
    E: float  # MPa
    nu: float
    sy: float | None = None
    rho: float | None = None
    name: str = ""


class SweepIn(BaseModel):
    keys: list[str]
    values: list[float]


class PartRunIn(BaseModel):
    id: str
    material: PartMaterialIn
    fixed: list[int]
    loads: list[LoadIn]
    weight: WeightIn | None = None
    materials: list[PartMaterialIn] = []
    loose: list[tuple[int, int]] = []
    sizes: dict[str, float] = {}
    sweep: SweepIn | None = None


class SizesIn(BaseModel):
    id: str
    sizes: dict[str, float] = {}
    keys: list[str] = []
    values: list[float] = []


class FolderIn(BaseModel):
    folder: str


class DoctorIn(FolderIn):
    keep: list[Literal["hole", "shaft", "round", "edge", "wall", "extent"]] = []  # kinds of sizes that stay as they are


@dataclass
class Opened:
    step: Path
    name: str
    part: mesher.Part
    digest: str
    own: Path | None  # the folder made for it here; None: it lies in a run folder
    forms: OrderedDict = field(default_factory=OrderedDict)  # sizes -> (STEP file, part, edges and new faces), the last few


def size_name(i: int, end: str) -> str:
    """The part at the i-th size of a range, from 1, in the run folder."""
    return f"olcu_{i:03d}.{end}"


def digest_of(path: Path) -> str:
    try:
        return hashlib.sha1(Path(path).read_bytes()).hexdigest()
    except OSError:
        return ""


def part_json(p: mesher.Part) -> dict:
    out = asdict(p)
    for k, kind in _ARRAYS.items():
        out[k] = base64.b64encode(np.ascontiguousarray(getattr(p, k), dtype=kind).tobytes()).decode("ascii")
    return out


def part_from(d: dict) -> mesher.Part:
    a = {k: np.frombuffer(base64.b64decode(d[k]), kind) for k, kind in _ARRAYS.items()}
    return mesher.Part(size=d["size"], low=d["low"], volume=d["volume"], area=d["area"], faces=[mesher.Face(**f) for f in d["faces"]],
                       points=a["points"].reshape(-1, 3), tris=a["tris"].reshape(-1, 3), tri_face=a["tri_face"],
                       bodies=[mesher.Body(**b) for b in d.get("bodies", [])], pairs=[mesher.Pair(**p) for p in d.get("pairs", [])], lapped=d.get("lapped", False), put=d.get("put", False))


class Parts:
    """The parts opened on this server, the last few."""

    def __init__(self, root: Path):
        self.root, self._all, self._lock = Path(root), OrderedDict(), threading.RLock()

    def add(self, o: Opened) -> str:
        key = uuid.uuid4().hex
        with self._lock:
            self._all[key] = o
            gone = [self._all.popitem(last=False)[1] for _ in range(len(self._all) - KEPT)]
        for old in gone:
            for folder in (old.own, *(f[0].parent for f in list(old.forms.values()))):
                if folder:
                    shutil.rmtree(folder, ignore_errors=True)
        return key

    def get(self, key: str) -> Opened:
        with self._lock:
            if key not in self._all:
                raise ApiError(LOST, "part", 404)
            self._all.move_to_end(key)
            return self._all[key]

    def folder(self) -> Path:
        """A new one; what an earlier SimLink left behind goes after a day."""
        self.root.mkdir(parents=True, exist_ok=True)
        with self._lock:
            used = {q for o in self._all.values() for q in (o.own, *(f[0].parent for f in list(o.forms.values())))}
        for old in self.root.iterdir():
            if old.is_dir() and time.time() - old.stat().st_mtime > 86400 and old not in used:
                shutil.rmtree(old, ignore_errors=True)
        new = self.root / uuid.uuid4().hex[:12]
        new.mkdir()
        return new


def register(app: FastAPI, root: Path, mapdl_factory, busy, run_folder, scene_answer, report_answer) -> None:
    """`busy()`: ANSYS is at work for any page; `run_folder(name)`: a checked run folder; `scene_answer(path)`: its 3D file;
    `report_answer(folder, fmt, lang)`: its report."""
    parts, job = Parts(root), jobs.Job()
    app.state.part_job, app.state.parts = job, parts
    solved: dict = {}  # the file of the run on screen, for one more mesh
    bench: dict = {}  # the Gmsh process with one part open: "of" (its key), "is"
    at_bench = threading.Lock()

    def leave_bench() -> None:
        if bench:
            bench.pop("is").close()
            bench.clear()

    def bench_for(key: str, o: Opened) -> mesher.Bench:
        if o.part.many:
            raise ApiError(ONE_ONLY, "sizes")
        if digest_of(o.step) != o.digest:
            raise ApiError(CHANGED, "sizes", 409)
        if bench.get("of") != key or not bench["is"].open:
            leave_bench()
            made = mesher.Bench(o.step, o.part, parts.root / "bench")
            bench.update({"of": key, "is": made})
        return bench["is"]

    def form(key: str, sizes: dict[str, float]) -> tuple[Path, mesher.Part, dict]:
        """The part with these sizes."""
        o, name = parts.get(key), json.dumps(sizes, sort_keys=True)
        with at_bench:
            if name not in o.forms:
                folder = parts.root / f"form-{uuid.uuid4().hex[:12]}"
                folder.mkdir(parents=True)
                try:
                    part, more = bench_for(key, o).put(sizes, folder / STEP_NAME)
                except mesher.PartError as exc:
                    shutil.rmtree(folder, ignore_errors=True)
                    raise ApiError(str(exc), "sizes") from exc
                o.forms[name] = folder / STEP_NAME, part, more
                while len(o.forms) > KEPT:
                    _, old = o.forms.popitem(last=False)
                    shutil.rmtree(old[0].parent, ignore_errors=True)
            o.forms.move_to_end(name)
            return o.forms[name]

    def each_size(key: str, o: Opened, setup: Setup, make, work: Path) -> dict:
        """value -> template of the part at that size"""
        out = {}
        work.mkdir(parents=True, exist_ok=True)
        for i, v in enumerate(setup.sweep.values, 1):
            sizes, step = setup.sweep.sizes(setup.sizes, v), work / size_name(i, "step")
            with at_bench:
                try:
                    part, _ = bench_for(key, o).put(sizes, step)
                except mesher.PartError as exc:
                    raise ApiError(NO_ROOM if str(exc) == resize.NO_FIT else str(exc), "sizes") from exc
            if any(part.face(q) is None for q in (*setup.fixed, *(q.face for q in setup.loads))):
                raise ApiError(NO_FACE, "part")
            out[v] = make(step, part, replace(setup, sizes=sizes, sweep=None))
        return out

    app.router.add_event_handler("shutdown", leave_bench)

    def view(key: str) -> dict:
        o = parts.get(key)
        return {"id": key, "name": o.name, **part_json(o.part)}

    def status() -> dict:
        st = job.status()
        about = st.get("part")
        st["rows"] = [dict(r) for r in st["rows"]]  # the job's own ones are read by other requests too
        for n, r in enumerate(st["rows"] if about else ()):
            r.pop("say", None)
            values = [m["value"] for m in r["mesh"] if m["value"] is not None]
            thick = about["cases"][n]["thickness"] if about.get("cases") else about["thickness"]
            if r["status"] == "tamam" and values:
                mats = about["setup"].get("materials")
                rows = assembly.read(st["folder"]) if mats else []
                if mats and not rows:
                    continue  # one material cannot speak for all parts
                r["say"] = (assembly_summary(r["outputs"], rows, [m["sy"] for m in mats], thick) if rows else
                            summary(r["outputs"], values, about["setup"]["material"]["sy"], thick))
        return st

    def about(key: str, o: Opened, setup: Setup, part: mesher.Part, each=()) -> dict:
        """`each`: volume and area of the part at every size of a range."""
        return {"id": key, "name": o.name, "setup": setup.to_json(), "thickness": 2 * part.volume / part.area,
                "cases": [{"volume": v, "thickness": 2 * v / a} for v, a in each]}

    @app.post("/api/part/open")
    def part_open(file: UploadFile = File(...)):
        if job.busy:
            raise ApiError(FIRST, "part", 409)
        with at_bench:
            leave_bench()
        folder = parts.folder()
        try:
            with (folder / STEP_NAME).open("wb") as f:
                shutil.copyfileobj(file.file, f)
            part = mesher.read_part(folder / STEP_NAME, folder)
        except mesher.PartError as exc:
            shutil.rmtree(folder, ignore_errors=True)
            raise ApiError(str(exc), "part") from exc
        name = Path((file.filename or "part.step").replace("\\", "/")).name
        return view(parts.add(Opened(folder / STEP_NAME, name, part, digest_of(folder / STEP_NAME), folder)))

    @app.get("/api/part/view/{key}")
    def part_view(key: str):
        return view(key)

    @app.post("/api/part/sizes")
    def part_sizes(body: SizesIn):
        """The part with other sizes; the opened one stays as it is. `edges`: those that can be rounded; `made`: faces of new roundings."""
        _, part, more = form(body.id, body.sizes)
        return {**view(body.id), **part_json(part), **more}

    @app.post("/api/part/reach")
    def part_reach(body: SizesIn):
        """How far the slider of these keys goes."""
        o = parts.get(body.id)
        if not body.keys:
            raise ApiError(resize.ODD_FACE, "sizes")
        with at_bench:
            try:
                low, high = bench_for(body.id, o).reach(body.sizes, body.keys)
            except mesher.PartError as exc:
                raise ApiError(str(exc), "sizes") from exc
        return {"low": low, "high": high}

    @app.post("/api/part/fits")
    def part_fits(body: SizesIn):
        """Whether the keys can have every one of these values: true or false for each."""
        o, bad = parts.get(body.id), Sweep(body.keys, body.values).problem()
        if bad:
            raise ApiError(bad, "sizes")
        with at_bench:
            try:
                return {"fits": bench_for(body.id, o).fits(body.sizes, body.keys, body.values)}
            except mesher.PartError as exc:
                raise ApiError(str(exc), "sizes") from exc

    @app.post("/api/part/step")
    def part_step(body: SizesIn):
        """The STEP file with these sizes, to keep."""
        path, _, _ = form(body.id, body.sizes)
        return FileResponse(path, media_type="application/step", filename=f"{Path(parts.get(body.id).name).stem}-yeni.step")

    @app.post("/api/part/run")
    def part_run(body: PartRunIn):
        o = parts.get(body.id)
        setup = Setup(PartMaterial(**body.material.model_dump()), list(dict.fromkeys(body.fixed)),
                      [Load(**{**q.model_dump(), "way": list(q.way) if q.way and q.dir == "v" else None}) for q in body.loads], Weight(**body.weight.model_dump()) if body.weight else None,
                      [PartMaterial(**m.model_dump()) for m in body.materials], [list(p) for p in body.loose], dict(body.sizes),
                      Sweep(**body.sweep.model_dump()) if body.sweep else None)
        if digest_of(o.step) != o.digest:
            raise ApiError(CHANGED, "part", 409)
        step, part = form(body.id, setup.sizes)[:2] if setup.sizes else (o.step, o.part)
        bad = setup.problem(part) or (setup.sweep and setup.sweep.problem())
        if bad:
            raise ApiError(bad, "part")
        if busy():
            raise ApiError(jobs.BUSY_MSG, "part", 409)

        def stop() -> bool:
            if job.stop_asked:
                raise jobs.StopRequested()
            return False

        def keep(folder: Path) -> None:
            """The run folder can be opened again without this one."""
            kept = [(step, part, STEP_NAME, VIEW_NAME)] + ([(o.step, o.part, FILE_STEP, FILE_VIEW)] if setup.sizes else [])
            kept += [(t.each[v].step, t.each[v].part, size_name(i, "step"), size_name(i, "json")) for i, v in enumerate(swept, 1)]
            for path, p, step_name, view_name in kept:
                shutil.copyfile(path, folder / step_name)
                (folder / view_name).write_text(json.dumps({"name": o.name, "digest": digest_of(folder / step_name), **part_json(p)}, ensure_ascii=False),
                                                encoding="utf-8")
            # a finer mesh later is made from this copy: the opened one goes when other parts are opened
            for i, one in enumerate([t.each[v] for v in swept] or [t], 1):
                one.step = folder / (size_name(i, "step") if swept else STEP_NAME)
            solved["files"] = [(q, digest_of(q)) for q in ([t.each[v].step for v in swept] or [t.step])]

        make = fake.FakePart if fake.enabled() else PartTemplate
        work = parts.root / f"work-{uuid.uuid4().hex[:8]}"
        swept = setup.sweep.values if setup.sweep else []
        try:
            t = SweepTemplate(setup, each_size(body.id, o, setup, lambda *a: make(*a, work, stop), work)) if swept else make(step, part, setup, work, stop)
        except ApiError:
            shutil.rmtree(work, ignore_errors=True)
            raise
        case = {"E": setup.material.E, "nu": setup.material.nu}
        try:
            if busy():  # another page started while the sizes were made
                raise RuntimeError(jobs.BUSY_MSG)
            job.start(t, [{**case, "size": v} for v in swept] or [case], mapdl_factory, app.state.out_root,
                      extra={"part": about(body.id, o, setup, part, [(t.each[v].part.volume, t.each[v].part.area) for v in swept])}, meta={"part_name": o.name, "part_curve": None if o.part.many else beyond.curve_of(app.state.material, setup.material)}, on_folder=keep,
                      on_end=lambda: shutil.rmtree(work, ignore_errors=True))
        except RuntimeError as exc:
            shutil.rmtree(work, ignore_errors=True)
            raise ApiError(str(exc), "part", 409) from exc
        return status()

    @app.get("/api/part/run")
    def part_status():
        return status()

    @app.post("/api/part/stop")
    def part_stop():
        job.stop()
        return {"ok": True}

    @app.post("/api/part/refine")
    def part_refine():
        if busy():
            raise ApiError(jobs.BUSY_MSG, "part", 409)
        if any(digest_of(q) != d for q, d in solved.get("files", [])):
            raise ApiError(CHANGED, "part", 409)
        try:
            job.refine(mapdl_factory)
        except RuntimeError as exc:
            raise ApiError(str(exc), "part", 409 if str(exc) == jobs.BUSY_MSG else 400) from exc
        return status()

    @app.post("/api/part/beyond")
    def part_beyond(body: FolderIn):
        """The run on screen once more, now past its yield."""
        st, row = on_screen(body.folder)
        if row.get("say", {}).get("code") != OVER:
            raise ApiError("Bu parçada akma aşılmadı; akmadan sonrasını hesaplamaya gerek yok.", "part")
        if st["part"]["setup"].get("sweep"):
            raise ApiError("Akmadan sonrası bir aralıkta hesaplanmıyor. Bu ölçüyü kullanıp parçayı tek başına çöz.", "part")
        if st["part"]["setup"].get("materials"):
            raise ApiError("Akmadan sonrası yalnız tek parçalı dosyalarda hesaplanıyor.", "part")
        return once_more("beyond", st, lambda t, m, folder, inputs, tell: beyond.solve(t, m, folder, inputs.get("part_curve"), tell))

    @app.post("/api/part/live")
    def part_live(body: FolderIn):
        """The run on screen once more, under a load along X, Y and Z."""
        st, row = on_screen(body.folder)
        if row["status"] != "tamam":
            raise ApiError("Bu çalışmanın dosyaları eksik ya da bozuk; açılamadı.", "part")
        bad = live.problem(Setup.from_json(st["part"]["setup"]))
        if bad:
            raise ApiError(bad, "part")
        return once_more("live", st, lambda t, m, folder, inputs, tell: live.solve(t, m, folder, row["mesh_level"] or 0, tell))

    @app.post("/api/part/doctor")
    def part_doctor(body: DoctorIn):
        """Small changes of the part on screen, each solved."""
        st, row = on_screen(body.folder)
        if row["status"] != "tamam" or "say" not in row:
            raise ApiError("Bu çalışmanın dosyaları eksik ya da bozuk; açılamadı.", "part")
        bad = doctor.problem(Setup.from_json(st["part"]["setup"]))
        if bad:
            raise ApiError(bad, "part")
        key = st["part"]["id"]
        o = parts.get(key)

        def work_on(t, m, folder, inputs, tell):
            make = type(t)
            d = doctor.Doctor(folder, t.work, folder / STEP_NAME, t.part, t.setup, row, at_the_bench(key, o, "put"),
                              at_the_bench(key, o, "compare"), make, part_json, tell, t.stop, body.keep)
            whole = True
            try:
                d.run(m)
            except jobs.StopRequested:
                whole = False
                if not d.tries:
                    raise
            if not d.tries:
                raise CaseError("Denenen değişikliklerin hiçbiri bu parçaya uymadı.")
            return d.keep(whole)

        return once_more("doctor", st, work_on)

    def at_the_bench(key: str, o: Opened, what: str):
        """Something the Gmsh process does, for work in the background."""
        def go(*a):
            with at_bench:
                try:
                    return getattr(bench_for(key, o), what)(*a)
                except ApiError as exc:
                    raise CaseError(str(exc)) from exc
        return go

    @app.post("/api/part/many")
    def part_many(body: FolderIn):
        """The sizes nearest to the highest stress of the part on screen, each solved a bit smaller and a bit larger."""
        st, row = on_screen(body.folder)
        if row["status"] != "tamam" or "say" not in row:
            raise ApiError("Bu çalışmanın dosyaları eksik ya da bozuk; açılamadı.", "part")
        bad = many.problem(Setup.from_json(st["part"]["setup"]))
        if bad:
            raise ApiError(bad, "part")
        key = st["part"]["id"]
        o = parts.get(key)
        return once_more("many", st, lambda t, m, folder, inputs, tell: many.Many(folder, t.work, t.part, t.setup, row, at_the_bench(key, o, "put"), type(t), tell, t.stop).solve(m))

    def of_doctor(run: str, name: str, v: int | None) -> Response:
        """`v`: the stamp of the study the page has; another one has other changes under the same numbers."""
        st = job.status()
        if run != st["folder"] or not st.get("doctor") or v not in (None, st["doctor"]["stamp"]):
            raise ApiError("Bu görüntü yok.", "part", 404)
        return scene_answer(Path(run) / name)

    @app.get("/api/part/doctor")
    def part_doctor_list(run: str, v: int | None = None):
        return of_doctor(run, doctor.NAME, v)

    @app.get("/api/part/doctor/shape")
    def part_doctor_shape(run: str, i: int, v: int | None = None):
        return of_doctor(run, doctor.shape_name(i), v)

    @app.get("/api/part/doctor/scene")
    def part_doctor_scene(run: str, i: int, v: int | None = None):
        return of_doctor(run, doctor.scene_name(i), v)

    def on_screen(name: str) -> tuple[dict, dict]:
        """The status and the first row of the run in this folder, when it is the one on screen and ANSYS is free."""
        if busy():
            raise ApiError(jobs.BUSY_MSG, "part", 409)
        st = status()
        row = st["rows"][0] if st["rows"] else None
        if row is None or name != st["folder"] or not st.get("part"):
            raise ApiError("Bu çalışma SimLink'te artık açık değil. Geçmiş'ten yeniden açıp tekrar dene.", "part", 404)
        return st, row

    def once_more(mode: str, st: dict, work_on) -> dict:
        """`work_on(template, mapdl, folder, inputs, tell)` in the background, with the part as its run folder has it; what it
        returns is in the status under `mode`."""
        folder = Path(st["folder"])
        try:
            kept = json.loads((folder / VIEW_NAME).read_text(encoding="utf-8"))
            inputs = json.loads((folder / "inputs.json").read_text(encoding="utf-8"))
            setup, part = Setup.from_json(inputs["part"]), part_from(kept)
        except Exception as exc:  # noqa: BLE001 — a folder someone changed by hand
            raise ApiError("Bu çalışmanın dosyaları eksik ya da bozuk; açılamadı.", "part") from exc
        if digest_of(folder / STEP_NAME) != kept["digest"]:
            raise ApiError(CHANGED, "part", 409)

        def stop() -> bool:
            if job.stop_asked:
                raise jobs.StopRequested()
            return False

        make = fake.FakePart if fake.enabled() else PartTemplate
        work = parts.root / f"work-{uuid.uuid4().hex[:8]}"
        t = make(folder / STEP_NAME, part, setup, work, stop)
        try:
            job.task(mode, st["folder"], lambda m, tell: {mode: work_on(t, m, folder, inputs, tell)}, mapdl_factory,
                     lambda: shutil.rmtree(work, ignore_errors=True))
        except RuntimeError as exc:
            raise ApiError(str(exc), "part", 409) from exc
        return status()

    @app.get("/api/part/beyond/scene")
    def part_beyond_scene(run: str):
        st = job.status()
        if run != st["folder"] or not st.get("beyond"):
            raise ApiError("Bu görüntü yok.", "part", 404)
        return scene_answer(Path(run) / beyond.SCENE)

    @app.get("/api/part/live/data")
    def part_live_data(run: str, v: int = 0):
        """`v`: the mesh it is of, so that nothing older is taken for it."""
        st = job.status()
        if run != st["folder"] or (st.get("live") or {}).get("level") != v:
            raise ApiError("Bu görüntü yok.", "part", 404)
        return scene_answer(Path(run) / live.NAME)

    @app.get("/api/part/scene")
    def part_scene(run: str, v: int = 0, i: int = 0):
        st = job.status()
        row = st["rows"][i] if 0 <= i < len(st["rows"]) else None
        if row is None or run != st["folder"] or not row["scene"] or v != (row["mesh_level"] or 0):
            raise ApiError("Bu görüntü yok.", "part", 404)
        return scene_answer(Path(run) / row["scene"])

    @app.get("/api/part/report")
    def part_report(fmt: Literal["pdf", "docx"], run: str, lang: Literal["tr", "en"] = "tr"):
        st = job.status()
        if run != st["folder"]:
            raise ApiError("Bu çalışma SimLink'te artık açık değil. Geçmiş'ten yeniden açıp tekrar dene.", "report", 404)
        if job.busy:
            raise ApiError("Çözüm sürüyor; bitince raporu kaydet.", "report", 409)
        if any(r["status"] == "tamam" and "say" not in r for r in status()["rows"]):
            raise ApiError("Bu çalışmanın dosyaları eksik ya da bozuk; açılamadı.", "report", 409)
        return report_answer(Path(run), fmt, lang)

    @app.post("/api/part/runs/open")
    def part_reopen(body: FolderIn):
        folder = run_folder(body.folder)
        if busy():
            raise ApiError(jobs.BUSY_MSG, "history", 409)
        try:
            kept = json.loads((folder / VIEW_NAME).read_text(encoding="utf-8"))
            inputs = json.loads((folder / "inputs.json").read_text(encoding="utf-8"))
            setup, part = Setup.from_json(inputs["part"]), part_from(kept)
            of_file = json.loads((folder / FILE_VIEW).read_text(encoding="utf-8")) if setup.sizes else kept
            whole = part_from(of_file), of_file["digest"]
            each = [json.loads((folder / size_name(i, "json")).read_text(encoding="utf-8")) for i in range(1, len(setup.sweep.values) + 1)] if setup.sweep else []
            each = [(q["volume"], q["area"]) for q in each]
            st = history.load_run(folder)
            if len(st["rows"]) != (len(each) or 1) or (each and pd.read_csv(folder / "results.csv", encoding="utf-8-sig")["size"].tolist() != setup.sweep.values):
                raise ValueError("results.csv")
            if setup.materials and any(r["status"] == "tamam" for r in st["rows"]):
                rows = assembly.read(folder)
                if not rows or any(len(m) != len(setup.materials) for m in rows):
                    raise ValueError(assembly.NAME)
        except Exception as exc:  # noqa: BLE001 — a folder someone changed by hand
            raise ApiError("Bu çalışmanın dosyaları eksik ya da bozuk; açılamadı.", "history") from exc
        o = Opened(folder / (FILE_STEP if setup.sizes else STEP_NAME), kept["name"], *whole, None)
        key = parts.add(o)
        job.show_old({**st, "part": about(key, o, setup, part, each), "beyond": beyond.read(folder), "live": live.read(folder), "doctor": doctor.read(folder), "many": many.read(folder)}, history.run_label(folder.name))
        return status()
