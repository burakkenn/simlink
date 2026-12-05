"""FastAPI app for the SimLink UI (same look and API style as MaterialFit)."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

from simlink.templates.plate import PLATE
from simlink.templates.tensile import TensileTemplate

from . import settings as settings_mod

REPO = Path(__file__).resolve().parent.parent


class ApiError(Exception):
    """An error the UI shows next to a field."""

    def __init__(self, message: str, field: str = "genel", status: int = 422):
        super().__init__(message)
        self.field, self.status = field, status


class SettingsBody(BaseModel):
    theme: Literal["light", "dark"]


class SpaStaticFiles(StaticFiles):
    """Serve the built front end; unknown non-API paths fall back to index.html."""

    async def get_response(self, path, scope):
        try:
            return await super().get_response(path, scope)
        except StarletteHTTPException as exc:
            if exc.status_code == 404 and not path.startswith("api/"):
                return await super().get_response("index.html", scope)
            raise


def error_response(status: int, message: str, field: str) -> JSONResponse:
    return JSONResponse({"error": {"message": message, "field": field}}, status_code=status)


def template_json(t) -> dict:
    return {"key": t.key, "title": t.title, "explanation_md": t.explanation_md,
            "main_output": t.main_output,
            "params": [{"name": p.name, "label": p.label, "unit": p.unit, "default": p.default,
                        "min": p.min, "max": p.max} for p in t.params]}


def create_app(dist_dir: Path | None = None, settings_path: Path | None = None,
               mapdl_factory=None, out_root: Path | None = None) -> FastAPI:
    app = FastAPI(title="SimLink")
    dist = Path(dist_dir) if dist_dir is not None else REPO / "web" / "dist"
    spath = Path(settings_path) if settings_path is not None else settings_mod.default_path()
    app.state.mapdl_factory = mapdl_factory
    app.state.out_root = out_root

    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError):
        return error_response(exc.status, str(exc), exc.field)

    @app.exception_handler(ValueError)
    async def _value_error(_: Request, exc: ValueError):
        return error_response(422, str(exc), "genel")

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError):
        loc = exc.errors()[0].get("loc", ())
        return error_response(422, "Geçersiz istek.", str(loc[-1]) if loc else "genel")

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, exc: Exception):
        return error_response(500, f"Beklenmeyen hata: {exc}", "genel")

    @app.get("/api/health")
    def health():
        return {"ok": True}

    @app.get("/api/settings")
    def get_settings():
        return settings_mod.load(spath)

    @app.put("/api/settings")
    def put_settings(body: SettingsBody):
        data = {"theme": body.theme}
        settings_mod.save(spath, data)
        return data

    @app.get("/api/templates")
    def templates():
        return [template_json(PLATE), template_json(TensileTemplate)]

    # ---- static front end: mounted last so the catch-all never shadows an API route
    if dist.exists():
        app.mount("/", SpaStaticFiles(directory=dist, html=True), name="static")
    return app


app = create_app()
