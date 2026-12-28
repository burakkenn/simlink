"""Sign in with ChatGPT and one question to it, on the plan of the person who signed in. No client secret; the keys stay
in one file that only this Windows account can read."""
from __future__ import annotations

import base64
import ctypes
import hashlib
import json
import os
import re
import secrets
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit

import httpx

AUTH = "https://auth.openai.com/api/accounts"
API = "https://api.openai.com/v1"
JWKS = "https://auth.openai.com/.well-known/jwks.json"
PLAN = "chatgpt.tokens.use.direct"
SCOPES = f"openid profile email offline_access resource.invoke {PLAN}"
NEW_CLIENT = "dynamic_agent_client"
WAIT_S = 600  # for the person to sign in
LEVELS = ("low", "medium")  # how long it may think, the first one the model knows


class Problem(Exception):
    """kind: login | quota | offline | broken | off"""

    def __init__(self, kind: str, detail: str = ""):
        super().__init__(detail or kind)
        self.kind = kind


class Refused(Exception):
    """The server said no; holds its code only, never the request."""

    def __init__(self, status: int, code: str = ""):
        super().__init__(f"{status} {code}")
        self.status, self.code = status, code


# ---------------------------------------------------------------- the file with the keys
class _Blob(ctypes.Structure):
    _fields_ = [("n", ctypes.c_uint32), ("p", ctypes.POINTER(ctypes.c_char))]


def _dpapi(data: bytes, way: str) -> bytes:
    """Windows' own encryption, bound to the account that is signed in to Windows."""
    crypt, kernel = ctypes.WinDLL("crypt32", use_last_error=True), ctypes.WinDLL("kernel32")
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    buf, out = ctypes.create_string_buffer(data, len(data)), _Blob()
    given = _Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    if not getattr(crypt, way)(ctypes.byref(given), None, None, None, None, 1, ctypes.byref(out)):  # 1: never ask on screen
        raise OSError(ctypes.get_last_error(), way)
    try:
        return ctypes.string_at(out.p, out.n)
    finally:
        kernel.LocalFree(out.p)


class Vault:
    def __init__(self, path: Path):
        self.path = Path(path)

    def load(self) -> dict:
        try:
            data = json.loads(_dpapi(self.path.read_bytes(), "CryptUnprotectData"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError, AttributeError):
            return {}  # not there, or of another account: signing in again makes a new one

    def save(self, v: dict) -> None:
        if os.name != "nt":
            return  # kept until SimLink is closed
        self.path.parent.mkdir(parents=True, exist_ok=True)
        new = self.path.with_suffix(".new")
        new.write_bytes(_dpapi(json.dumps(v).encode(), "CryptProtectData"))
        os.replace(new, self.path)


# ---------------------------------------------------------------- the net
def _answer(r: httpx.Response) -> dict:
    if r.is_success:
        return r.json() if r.content else {}
    raise _refused(r)


def _refused(r: httpx.Response) -> Refused:
    try:
        d = r.json()
    except ValueError:
        d = {}
    e = d.get("error") if isinstance(d, dict) else None
    code = (e.get("code") or e.get("type") or "") if isinstance(e, dict) else str(e or "")
    return Refused(r.status_code, code)


class Net:
    """The calls that leave this computer; the tests put another one in its place."""

    def __init__(self):
        self.http = httpx.Client(timeout=httpx.Timeout(120, connect=20), follow_redirects=False)

    def token(self, form: dict) -> dict:
        return _answer(self.http.post(f"{AUTH}/oauth/token", data=form))

    def revoke(self, form: dict) -> None:
        self.http.post(f"{AUTH}/oauth/revoke", data=form)

    def jwks(self) -> dict:
        return _answer(self.http.get(JWKS))

    def models(self, access: str) -> list[dict]:
        got = _answer(self.http.get(f"{API}/models", headers={"Authorization": f"Bearer {access}"}))
        return [{"id": m["slug"], "levels": [q.get("effort") if isinstance(q, dict) else q for q in m.get("supported_reasoning_levels") or []]}
                for m in got.get("models", []) if m.get("visibility") == "list"]

    def respond(self, access: str, body: dict) -> str:
        with self.http.stream("POST", f"{API}/responses", json=body, headers={"Authorization": f"Bearer {access}", "Accept": "text/event-stream"}) as r:
            if not r.is_success:
                r.read()
                raise _refused(r)
            return read_stream(r.iter_lines())


def read_stream(lines) -> str:
    """The text of a streamed answer; only one that was completed counts."""
    out, data = [], []
    for line in (*lines, ""):
        if line.startswith("data:"):
            data.append(line[5:].strip())
            continue
        if line or not data:
            continue
        said, data = "".join(data), []
        if said == "[DONE]":
            continue
        e = json.loads(said)
        kind = e.get("type")
        if kind == "response.output_text.delta":
            out.append(e["delta"])
        elif kind == "response.completed":
            return "".join(out)
        elif kind in ("response.failed", "response.incomplete", "error"):
            err = (e.get("response") or {}).get("error") or e.get("error") or e
            raise Refused(200, str(err.get("code") or ""))
    raise httpx.ReadError("the answer was cut off")


# ---------------------------------------------------------------- signing in
def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _raw(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def verify_id(jwt: str, jwks: dict, client: str, nonce: str, now: float) -> str:
    """The e-mail in an identity token whose signature (RS256) and content are right; ValueError otherwise."""
    try:
        head, body, sign = jwt.split(".")
        h, c = json.loads(_raw(head)), json.loads(_raw(body))
        key = next(k for k in jwks["keys"] if k.get("kid") == h.get("kid") and k.get("kty") == "RSA")
        n, e = (int.from_bytes(_raw(key[k]), "big") for k in ("n", "e"))
        size = (n.bit_length() + 7) // 8
        digest = bytes.fromhex("3031300d060960864801650304020105000420") + hashlib.sha256(f"{head}.{body}".encode()).digest()
        want = b"\x00\x01" + b"\xff" * (size - len(digest) - 3) + b"\x00" + digest
        aud = c["aud"] if isinstance(c["aud"], list) else [c["aud"]]
        good = (h.get("alg") == "RS256" and size >= 256 and pow(int.from_bytes(_raw(sign), "big"), e, n).to_bytes(size, "big") == want
                and c["iss"].rstrip("/") == "https://auth.openai.com" and client in aud and c["nonce"] == nonce and c["exp"] > now - 60)
    except (ValueError, KeyError, StopIteration, TypeError, AttributeError, OverflowError) as exc:
        raise ValueError("id token") from exc
    if not good:
        raise ValueError("id token")
    return str(c.get("email") or "")


class Attempt:
    """One try at signing in: its secrets, and the address on this computer that the browser comes back to."""

    def __init__(self, client: str | None, page: str):
        self.client = client
        self.state, self.nonce, self.verifier = (_b64(secrets.token_bytes(32)) for _ in range(3))
        self.got: dict | None = None
        self.over = False
        me = self

        class Back(BaseHTTPRequestHandler):
            timeout = 5

            def do_GET(self):  # noqa: N802
                url = urlsplit(self.path)
                q = dict(parse_qsl(url.query))
                mine = url.path == "/auth/callback" and secrets.compare_digest(q.get("state", ""), me.state)
                body = (page if mine else "-").encode()
                self.send_response(200 if mine else 404)
                for k, v in {"Content-Type": "text/html; charset=utf-8", "Content-Length": str(len(body)), "Cache-Control": "no-store", "Referrer-Policy": "no-referrer", "Connection": "close"}.items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(body)
                if mine:
                    me.got = q

            def log_message(self, *_):
                pass  # its address holds the code

        class Server(HTTPServer):
            allow_reuse_address = False  # on Windows it would share a port that is in use

            def handle_error(self, *_):
                pass

        try:
            self.server = Server(("127.0.0.1", 1455), Back)
        except OSError:
            self.server = Server(("127.0.0.1", 0), Back)
        self.server.timeout = 0.5
        self.back = f"http://127.0.0.1:{self.server.server_port}/auth/callback"

    def url(self, host: str) -> str:
        q = {"client_id": self.client or NEW_CLIENT, "ext_agent_host_id": host, "response_type": "code", "redirect_uri": self.back, "scope": SCOPES,
             "resource": API, "state": self.state, "nonce": self.nonce, "code_challenge_method": "S256",
             "code_challenge": _b64(hashlib.sha256(self.verifier.encode()).digest())}
        if not self.client:
            q["agent_name_hint"] = "SimLink"
        return f"{AUTH}/authorize?{urlencode(q)}"

    def wait(self) -> dict | None:
        """What the browser brought back; None: given up."""
        end = time.monotonic() + WAIT_S
        try:
            while self.got is None and not self.over and time.monotonic() < end:
                self.server.handle_request()
        finally:
            self.server.server_close()
        return None if self.over else self.got

    def accept(self, q: dict) -> tuple[str, str]:
        """(code, client)"""
        client = self.client or q.get("client_id")
        if q.get("error") or not q.get("code") or not client or client == NEW_CLIENT or q.get("client_id", client) != client:
            raise ValueError("callback")
        return q["code"], client


class ChatGPT:
    def __init__(self, path: Path, net: Net | None = None, page: str = "SimLink"):
        """`page`: what the browser shows when it came back."""
        self.vault, self.page = Vault(path), page
        self._net = net
        self.lock = threading.RLock()
        self._v: dict | None = None
        self.attempt: Attempt | None = None
        self.link: str | None = None
        self.failed: str | None = None  # why the last try at signing in ended: denied | plan | offline | late

    @property
    def net(self) -> Net:
        self._net = self._net or Net()
        return self._net

    @property
    def v(self) -> dict:
        if self._v is None:
            self._v = self.vault.load()
        return self._v

    def _edit(self, drop=(), **new) -> None:
        with self.lock:
            self._v = {**{k: x for k, x in self.v.items() if k not in drop}, **new}
            try:
                self.vault.save(self._v)
            except OSError:
                pass  # good until SimLink is closed

    def state(self) -> dict:
        return {"signed": "refresh" in self.v, "email": self.v.get("email", ""), "waiting": self.attempt is not None, "link": self.link, "failed": self.failed}

    def begin(self) -> str:
        """The address to sign in at; the rest goes on by itself."""
        self.cancel()
        with self.lock:
            if "host" not in self.v:
                self._edit(host=f"urn:uuid:{uuid.uuid4()}")
            a = self.attempt = Attempt(self.v.get("client"), self.page)
            self.failed, self.link = None, a.url(self.v["host"])
            link = self.link
        threading.Thread(target=self._finish, args=(a,), daemon=True).start()
        return link

    def cancel(self) -> None:
        with self.lock:
            if self.attempt:
                self.attempt.over = True
            self.attempt = self.link = None

    def _finish(self, a: Attempt) -> None:
        q, failed, new = a.wait(), None, {}
        if a.over:
            return
        try:
            if q is None:
                failed = "late"
            else:
                code, client = a.accept(q)
                o = self.net.token({"grant_type": "authorization_code", "client_id": client, "code": code, "code_verifier": a.verifier, "redirect_uri": a.back, "resource": API})
                email = verify_id(o["id_token"], self.net.jwks(), client, a.nonce, time.time())
                if PLAN not in o.get("scope", SCOPES).split():
                    failed = "plan"
                else:
                    new = {"client": client, "email": email, **self._tokens(o)}
        except httpx.HTTPError:
            failed = "offline"
        except (Refused, ValueError, KeyError):
            failed = "denied"
        with self.lock:
            if self.attempt is not a:
                return  # given up meanwhile
            self.attempt = self.link = None
            self.failed = failed
            if new:
                self._edit(**new)

    @staticmethod
    def _tokens(o: dict) -> dict:
        keep = {"refresh": o["refresh_token"]} if o.get("refresh_token") else {}
        return {"access": o["access_token"], "until": time.time() + float(o.get("expires_in", 3600)), **keep}

    def logout(self) -> None:
        """OSError: the login could not be taken off the disk."""
        self.cancel()
        with self.lock:
            old = self.v
            kept = {k: old[k] for k in ("client", "host") if k in old}
            try:
                self.vault.save(kept)
            except OSError:
                self.vault.path.unlink(missing_ok=True)
            self._v = kept  # only once it is off the disk: else the page would say signed out
        if old.get("refresh"):
            try:
                self.net.revoke({"token": old["refresh"], "client_id": old.get("client", "")})
            except httpx.HTTPError:
                pass

    def access(self) -> str:
        with self.lock:
            if "refresh" not in self.v:
                raise Problem("login")
            if self.v.get("access") and self.v.get("until", 0) - time.time() > 120:
                return self.v["access"]
            try:
                self._edit(**self._tokens(self.net.token({"grant_type": "refresh_token", "client_id": self.v["client"], "refresh_token": self.v["refresh"], "resource": API})))
            except Refused as exc:
                if exc.status in (400, 401):
                    self._edit(drop=("access", "refresh", "until", "email"))
                    raise Problem("login") from exc
                raise
            return self.v["access"]

    def ask(self, rules: str, said: str, schema: dict, still=lambda: True) -> str:
        """`still`: whether it may go out, asked right before it does (the list of models can take a while)"""
        renewed = plain = False
        while True:
            try:
                access = self.access()
                if plain or not self.v.get("models"):
                    self._edit(models=self.net.models(access))
                m = best(self.v["models"])
                level = None if plain else next((q for q in LEVELS if q in m["levels"]), None)
                body = {"model": m["id"], "instructions": rules, "store": False, "stream": True, "input": [{"role": "user", "content": said}],
                        "text": {"format": {"type": "json_schema", "name": "answer", "strict": True, "schema": schema}}}
                if not still() or "refresh" not in self.v:
                    raise Problem("off")
                return self.net.respond(access, {**body, "reasoning": {"effort": level}} if level else body)
            except Refused as exc:
                if exc.status == 429 or "limit" in exc.code or "quota" in exc.code:
                    raise Problem("quota") from exc
                if exc.status >= 500:
                    raise Problem("offline") from exc
                if exc.status == 401:
                    if renewed:  # the page offers the login again
                        with self.lock:
                            self._edit(drop=("access", "refresh", "until", "email"))
                        raise Problem("login") from exc
                    renewed = True
                    with self.lock:
                        self._edit(drop=("access",))
                elif 400 <= exc.status < 500 and not plain:
                    plain = True  # the model is gone or does not know the level: once more with a fresh list
                else:
                    raise Problem("broken", str(exc)) from exc
            except httpx.HTTPError as exc:
                raise Problem("offline") from exc
            except (ValueError, KeyError, TypeError) as exc:
                raise Problem("broken", type(exc).__name__) from exc


def best(models: list[dict]) -> dict:
    """The newest of the middle family (sol), else the first one the account offers."""
    if not models:
        raise Problem("broken", "no model")

    def version(m: dict) -> tuple:
        return tuple(int(q) for q in re.findall(r"\d+", m["id"]))

    return max((m for m in models if m["id"].endswith("-sol")), key=version, default=models[0])
