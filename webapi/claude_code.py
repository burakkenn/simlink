"""One question to Claude through the Claude Code program on this computer, as it is, with the login the person gave it.
SimLink offers no Claude login of its own."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from .chatgpt import Problem

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
WAIT_S = 120


def find() -> str | None:
    own = Path.home() / ".local" / "bin" / ("claude.exe" if os.name == "nt" else "claude")
    if own.exists():
        return str(own)
    # by hand: shutil.which also looks in the folder SimLink was started from; and a .cmd would read the text as commands
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        exe = Path(folder.strip('"')) / own.name
        if exe.is_absolute() and exe.is_file():
            return str(exe)
    return None


def _env() -> dict:
    """Without a paid key that happens to be set, and without the marks of a Claude Code that started SimLink."""
    return {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN") and not k.startswith("CLAUDE")}


def _run(args: list[str], said: str, wait: float) -> str:
    exe = find()
    if not exe:
        raise Problem("login", "missing")
    folder = tempfile.mkdtemp(prefix="simlink-claude-")  # empty: there is nothing to read in it
    try:
        return subprocess.run([exe, *args], input=said, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=wait, cwd=folder, env=_env(), creationflags=NO_WINDOW).stdout
    except subprocess.TimeoutExpired as exc:
        raise Problem("offline") from exc
    except OSError as exc:
        raise Problem("broken", type(exc).__name__) from exc
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def state() -> dict:
    if not find():
        return {"found": False, "signed": False}
    try:
        return {"found": True, "signed": bool(json.loads(_run(["auth", "status"], "", 20)).get("loggedIn"))}
    except (Problem, ValueError, AttributeError):
        return {"found": True, "signed": False}


def ask(rules: str, said: str, schema: dict) -> str:
    out = _run(["-p", "--output-format", "json", "--json-schema", json.dumps(schema), "--system-prompt", rules, "--tools", "", "--strict-mcp-config",
                "--setting-sources", "", "--no-session-persistence", "--disable-slash-commands", "--model", "sonnet"], said, WAIT_S)
    try:
        d = json.loads(out)
        if not d.get("is_error"):
            got = d.get("structured_output")
            return json.dumps(got) if got is not None else str(d["result"])
        why = str(d.get("result", "")).lower()
    except (ValueError, KeyError, AttributeError) as exc:
        raise Problem("broken", type(exc).__name__) from exc
    if "authenticate" in why or "login" in why or "log in" in why:
        raise Problem("login")
    raise Problem("quota" if "limit" in why else "offline" if "connect" in why or "network" in why else "broken")
