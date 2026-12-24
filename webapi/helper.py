"""Yardımcı: a question with what is on the screen goes to ChatGPT or Claude; a text and at most one proposal come back.
It solves nothing and changes nothing; the page does that when the person presses the button."""
from __future__ import annotations

import json
import re
import webbrowser
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, Request
from pydantic import BaseModel, Field, ValidationError

from simlink import i18n

from . import claude_code, fake
from . import settings as settings_mod
from .chatgpt import ChatGPT, Problem
from .errors import ApiError

FILE = "yardimci.bin"  # beside settings.json
RULES = (Path(__file__).parent / "helper_rules.md").read_text(encoding="utf-8")
KEEP = ("hole", "shaft", "round", "edge", "wall", "extent")
KINDS = ("none", "plan", "load", "material", "show", "open")
SAYS = {
    "off": "Yardımcı kapalı. Ayarlar'dan açabilirsin.",
    "kept": "Giriş bilgisi bilgisayardan silinemedi. SimLink'i kapatıp açtıktan sonra yeniden çıkış yap.",
    "login": "Yardımcı için hesabına giriş yapman gerekiyor.",
    "claude": "Claude Code bulunamadı ya da girişi bitmiş. Claude Code'u açıp giriş yap, sonra yeniden sor.",
    "quota": "Hesabının kullanım hakkı şimdilik dolmuş. Biraz sonra yeniden dene.",
    "offline": "Yapay zekâya ulaşılamadı. İnternetini kontrol edip yeniden dene.",
    "broken": "Yapay zekâdan anlaşılır bir cevap gelmedi. Yeniden dene.",
}
PAGE = ("<!doctype html><meta charset=utf-8><title>SimLink</title><body style='font-family:Segoe UI,sans-serif;text-align:center;padding:22vh 24px;background:#111;color:#fff'>"
        "<h2>%s</h2><p>%s</p>")


def _maybe(kind: str, among=None) -> dict:
    return {"type": [kind, "null"], **({"enum": [*among, None]} if among else {})}


def _object(**props) -> dict:
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


SCHEMA = _object(
    text={"type": "string"},
    card=_object(kind={"type": "string", "enum": list(KINDS)}, goal=_maybe("string", ("light", "strong")), least=_maybe("number"),
                 keep={"type": "array", "items": {"type": "string", "enum": list(KEEP)}}, face=_maybe("integer"), value=_maybe("number"),
                 unit=_maybe("string", ("N", "kg", "MPa")), dir=_maybe("string", ("X", "Y", "Z", "n")), sign=_maybe("integer", (1, -1)),
                 material=_maybe("string"), change=_maybe("integer"), screen=_maybe("string")),
    asks={"type": "array", "items": {"type": "string"}})


class Card(BaseModel):
    kind: Literal[KINDS] = "none"
    goal: Literal["light", "strong"] | None = None
    least: float | None = None
    keep: list[Literal[KEEP]] = []
    face: int | None = None
    value: float | None = None
    unit: Literal["N", "kg", "MPa"] | None = None
    dir: Literal["X", "Y", "Z", "n"] | None = None
    sign: Literal[1, -1] | None = None
    material: str | None = None
    change: int | None = None
    screen: str | None = None


class Reply(BaseModel):
    text: str = Field(min_length=1, max_length=6000)
    card: Card = Card()
    asks: list[str] = []


class Said(BaseModel):
    who: Literal["me", "ai"]
    text: str = Field(max_length=6000)


class AskIn(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    talk: list[Said] = Field([], max_length=12)
    screen: dict = {}
    lang: Literal["tr", "en"] = "tr"


def rules(lang: str) -> str:
    """The names in « » are what stands on the buttons in that language."""
    text = re.sub("«(.+?)»", lambda m: f"“{i18n.tr(lang, m[1])}”", RULES)
    return text.replace("{lang}", "Turkish" if lang == "tr" else "English")


def read_reply(raw: str) -> dict:
    """The answer in its form; what does not fit is a Problem."""
    try:
        r = Reply.model_validate_json(raw)
    except ValidationError as exc:
        raise Problem("broken", "form") from exc
    if not r.text.strip():
        raise Problem("broken", "empty")
    r.asks = [q.strip()[:80] for q in r.asks if q.strip()][:3]
    return r.model_dump()


def own_page(request: Request) -> None:
    """Only SimLink's own page may use the account: other web pages can also reach this address."""
    host, origin = request.headers.get("host", ""), request.headers.get("origin")
    foreign = request.headers.get("sec-fetch-site", "none") not in ("same-origin", "none")  # a picture on another page sends no Origin
    if urlsplit(f"//{host}").hostname not in ("127.0.0.1", "localhost", "testserver") or foreign or (origin and urlsplit(origin).netloc != host):
        raise ApiError("SimLink", "ai", 403)


def register(app: FastAPI, spath: Path) -> None:
    app.state.chatgpt = fake.FakeChatGPT() if fake.enabled() else ChatGPT(spath.parent / FILE)
    app.state.claude = claude_code  # the tests put another one here
    app.state.browse = (lambda url: None) if fake.enabled() else webbrowser.open  # the person's own browser, where they are signed in
    own = [Depends(own_page)]

    def state() -> dict:
        s = settings_mod.load(spath)
        return {"on": s["ai"] == "on", "who": s["ai_who"], "chatgpt": app.state.chatgpt.state()}

    @app.get("/api/ai", dependencies=own)
    def ai_state():
        return state()

    @app.get("/api/ai/claude", dependencies=own)
    def ai_claude():
        """Asks the program itself, so it takes a second."""
        return app.state.claude.state() if settings_mod.load(spath)["ai"] == "on" else {"found": False, "signed": False}

    @app.post("/api/ai/login", dependencies=own)
    def ai_login():
        lang = settings_mod.load(spath)["lang"]
        app.state.chatgpt.page = PAGE % (i18n.tr(lang, "Giriş alındı"), i18n.tr(lang, "Bu sayfayı kapatıp SimLink'e dönebilirsin."))
        app.state.browse(app.state.chatgpt.begin())
        return state()

    @app.post("/api/ai/cancel", dependencies=own)
    def ai_cancel():
        app.state.chatgpt.cancel()
        return state()

    @app.post("/api/ai/logout", dependencies=own)
    def ai_logout():
        try:
            app.state.chatgpt.logout()
        except OSError as exc:
            raise ApiError(SAYS["kept"], "ai", 500) from exc
        return state()

    @app.post("/api/ai/ask", dependencies=own)
    def ai_ask(body: AskIn):
        s = settings_mod.load(spath)
        if s["ai"] != "on":
            raise ApiError(SAYS["off"], "ai", 409)
        claude = s["ai_who"] == "claude"
        said = json.dumps({"screen": body.screen, "talk": [q.model_dump() for q in body.talk], "question": body.question}, ensure_ascii=False)
        if len(said) > 60_000:
            raise ApiError(SAYS["broken"], "ai", 413)
        def still() -> bool:
            now = settings_mod.load(spath)
            return now["ai"] == "on" and now["ai_who"] == s["ai_who"]

        try:
            return read_reply(app.state.claude.ask(rules(body.lang), said, SCHEMA) if claude else app.state.chatgpt.ask(rules(body.lang), said, SCHEMA, still))
        except Problem as exc:
            raise ApiError(SAYS["claude" if claude and exc.kind == "login" else exc.kind], f"ai_{exc.kind}", 502) from exc
