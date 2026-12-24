"""Kendi parçan: open a STEP part, solve it, open an old one. Its job is its own; the specimens' page never sees it."""
from __future__ import annotations

import base64
import hashlib
import json
import shutil
import time
import uuid
from collections import OrderedDict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

import numpy as np
from fastapi import FastAPI, File, UploadFile
from pydantic import BaseModel

from simlink import history
from simlink.part import assembly, beyond, mesher
from simlink.part.loads import Load, Weight
from simlink.part.template import PartMaterial, PartTemplate, Setup
from simlink.part.verdict import OVER, assembly_summary, summary

from . import fake, jobs
from .errors import ApiError

STEP_NAME, VIEW_NAME = "parca.step", "parca.json"  # in the run folder
KEPT = 6  # parts that stay open on the server
LOST = "Parça SimLink'te artık açık değil. STEP dosyasını yeniden seç."
CHANGED = "STEP dosyası açıldıktan sonra değişmiş; seçtiğin yüzeyler tutmayabilir. Dosyayı yeniden seç."
FIRST = "Parça çözülüyor. Önce bitmesini bekle ya da durdur."
_ARRAYS = {"points": "<f4", "tris": "<u4", "tri_face": "<u4"}


class LoadIn(BaseModel):
    face: int
    value: float
    unit: Literal["N", "MPa"]
    dir: Literal["n", "X", "Y", "Z"]
    sign: Literal[1, -1] = 1


class WeightIn(BaseModel):
    dir: Literal["X", "Y", "Z"] = "Z"
    sign: Literal[1, -1] = -1


class PartMaterialIn(BaseModel):
    E: float  # MPa
    nu: float
    sy: float | None = None
    rho: float | None = None
    name: str = ""


class PartRunIn(BaseModel):
    id: str
    material: PartMaterialIn
    fixed: list[int]
    loads: list[LoadIn]
    weight: WeightIn | None = None
    materials: list[PartMaterialIn] = []
    loose: list[tuple[int, int]] = []


class FolderIn(BaseModel):
    folder: str


@dataclass
class Opened:
    step: Path
    name: str
    part: mesher.Part
    digest: str
    own: Path | None  # the folder made for it here; None: it lies in a run folder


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
                       bodies=[mesher.Body(**b) for b in d.get("bodies", [])], pairs=[mesher.Pair(**p) for p in d.get("pairs", [])], lapped=d.get("lapped", False))


class Parts:
    """The parts opened on this server, the last few."""

    def __init__(self, root: Path):
        self.root, self._all = Path(root), OrderedDict()

    def add(self, o: Opened) -> str:
        key = uuid.uuid4().hex
        self._all[key] = o
        while len(self._all) > KEPT:
            _, old = self._all.popitem(last=False)
            if old.own:
                shutil.rmtree(old.own, ignore_errors=True)
        return key

    def get(self, key: str) -> Opened:
        if key not in self._all:
            raise ApiError(LOST, "part", 404)
        self._all.move_to_end(key)
        return self._all[key]

    def folder(self) -> Path:
        """A new one; what an earlier SimLink left behind goes after a day."""
        self.root.mkdir(parents=True, exist_ok=True)
        for old in self.root.iterdir():
            if old.is_dir() and time.time() - old.stat().st_mtime > 86400 and all(o.own != old for o in self._all.values()):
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

    def view(key: str) -> dict:
        o = parts.get(key)
        return {"id": key, "name": o.name, **part_json(o.part)}

    def status() -> dict:
        st = job.status()
        about = st.get("part")
        for r in st["rows"] if about else ():
            r.pop("say", None)  # the rows are the ones of the call before
            values = [m["value"] for m in r["mesh"] if m["value"] is not None]
            if r["status"] == "tamam" and values:
                mats = about["setup"].get("materials")
                rows = assembly.read(st["folder"]) if mats else []
                if mats and not rows:
                    continue  # one material cannot speak for all parts
                r["say"] = (assembly_summary(r["outputs"], rows, [m["sy"] for m in mats], about["thickness"]) if rows else
                            summary(r["outputs"], values, about["setup"]["material"]["sy"], about["thickness"]))
        return st

    def about(key: str, o: Opened, setup: Setup) -> dict:
        return {"id": key, "name": o.name, "setup": setup.to_json(), "thickness": 2 * o.part.volume / o.part.area}

    @app.post("/api/part/open")
    def part_open(file: UploadFile = File(...)):
        if job.busy:
            raise ApiError(FIRST, "part", 409)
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

    @app.post("/api/part/run")
    def part_run(body: PartRunIn):
        o = parts.get(body.id)
        setup = Setup(PartMaterial(**body.material.model_dump()), list(dict.fromkeys(body.fixed)),
                      [Load(**q.model_dump()) for q in body.loads], Weight(**body.weight.model_dump()) if body.weight else None,
                      [PartMaterial(**m.model_dump()) for m in body.materials], [list(p) for p in body.loose])
        bad = setup.problem(o.part)
        if bad:
            raise ApiError(bad, "part")
        if digest_of(o.step) != o.digest:
            raise ApiError(CHANGED, "part", 409)
        if busy():
            raise ApiError(jobs.BUSY_MSG, "part", 409)

        def stop() -> bool:
            if job.stop_asked:
                raise jobs.StopRequested()
            return False

        def keep(folder: Path) -> None:
            """The run folder can be opened again without this one."""
            shutil.copyfile(o.step, folder / STEP_NAME)
            (folder / VIEW_NAME).write_text(json.dumps({"name": o.name, "digest": o.digest, **part_json(o.part)}, ensure_ascii=False),
                                            encoding="utf-8")
            # a finer mesh later is made from this copy: the opened one goes when other parts are opened
            t.step = folder / STEP_NAME
            solved.update(step=t.step, digest=o.digest)

        make = fake.FakePart if fake.enabled() else PartTemplate
        work = parts.root / f"work-{uuid.uuid4().hex[:8]}"
        t = make(o.step, o.part, setup, work, stop)
        try:
            job.start(t, [{"E": setup.material.E, "nu": setup.material.nu}], mapdl_factory, app.state.out_root,
                      extra={"part": about(body.id, o, setup)}, meta={"part_name": o.name, "part_curve": None if o.part.many else beyond.curve_of(app.state.material, setup.material)}, on_folder=keep,
                      on_end=lambda: shutil.rmtree(work, ignore_errors=True))
        except RuntimeError as exc:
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
        if solved and digest_of(solved["step"]) != solved["digest"]:
            raise ApiError(CHANGED, "part", 409)
        try:
            job.refine(mapdl_factory)
        except RuntimeError as exc:
            raise ApiError(str(exc), "part", 409 if str(exc) == jobs.BUSY_MSG else 400) from exc
        return status()

    @app.post("/api/part/beyond")
    def part_beyond(body: FolderIn):
        """The run on screen once more, now past its yield."""
        if busy():
            raise ApiError(jobs.BUSY_MSG, "part", 409)
        st = status()
        row = st["rows"][0] if st["rows"] else None
        if row is None or body.folder != st["folder"] or not st.get("part"):
            raise ApiError("Bu çalışma SimLink'te artık açık değil. Geçmiş'ten yeniden açıp tekrar dene.", "part", 404)
        if row.get("say", {}).get("code") != OVER:
            raise ApiError("Bu parçada akma aşılmadı; akmadan sonrasını hesaplamaya gerek yok.", "part")
        if st["part"]["setup"].get("materials"):
            raise ApiError("Akmadan sonrası yalnız tek parçalı dosyalarda hesaplanıyor.", "part")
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
            job.task("beyond", st["folder"], lambda m, tell: {"beyond": beyond.solve(t, m, folder, inputs.get("part_curve"), tell)}, mapdl_factory,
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

    @app.get("/api/part/scene")
    def part_scene(run: str, v: int = 0):
        st = job.status()
        row = st["rows"][0] if st["rows"] else None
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
            st = history.load_run(folder)
            if setup.materials and any(r["status"] == "tamam" for r in st["rows"]):
                rows = assembly.read(folder)
                if not rows or any(len(m) != len(setup.materials) for m in rows):
                    raise ValueError(assembly.NAME)
        except Exception as exc:  # noqa: BLE001 — a folder someone changed by hand
            raise ApiError("Bu çalışmanın dosyaları eksik ya da bozuk; açılamadı.", "history") from exc
        o = Opened(folder / STEP_NAME, kept["name"], part, kept["digest"], None)
        key = parts.add(o)
        job.show_old({**st, "part": about(key, o, setup), "beyond": beyond.read(folder)}, history.run_label(folder.name))
        return status()
