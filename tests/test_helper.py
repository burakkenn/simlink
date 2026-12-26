"""Yardımcı: signing in, asking, and what may leave the computer. No test reaches the net."""
import base64
import hashlib
import json
import random
import subprocess
import time
import urllib.error
import urllib.request

import httpx
import pytest
from fastapi.testclient import TestClient

from webapi import chatgpt, claude_code, helper, settings
from webapi.chatgpt import API, PLAN, ChatGPT, Net, Problem, Refused, Vault, best, read_stream, verify_id
from webapi.main import create_app

GOOD = json.dumps({"text": "Tamam {{s}}", "card": {"kind": "none"}, "asks": ["a", " ", "b", "c", "d"]})


# ---- an RSA key of our own, to sign identity tokens with
def _prime(bits, rnd):
    while True:
        n = rnd.getrandbits(bits) | (3 << bits - 2) | 1
        if all(n % q for q in (3, 5, 7, 11, 13, 17, 19, 23)) and n % 65537 != 1 and all(pow(a, n - 1, n) == 1 for a in (2, 3, 5)):
            return n


RND = random.Random(7)
P, Q = _prime(1024, RND), _prime(1024, RND)
N, E, D = P * Q, 65537, pow(65537, -1, (P - 1) * (Q - 1))
b64 = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=").decode()  # noqa: E731
KEYS = {"keys": [{"kid": "k", "kty": "RSA", "n": b64(N.to_bytes(256, "big")), "e": b64(E.to_bytes(3, "big"))}]}


def token(alg="RS256", **claims):
    c = {"iss": "https://auth.openai.com", "aud": ["app_1"], "nonce": "n", "exp": time.time() + 60, "email": "a@example.com", **claims}
    body = ".".join(b64(json.dumps(q).encode()) for q in ({"alg": alg, "kid": "k"}, c))
    digest = bytes.fromhex("3031300d060960864801650304020105000420") + hashlib.sha256(body.encode()).digest()
    m = b"\x00\x01" + b"\xff" * (256 - len(digest) - 3) + b"\x00" + digest
    return f"{body}.{b64(pow(int.from_bytes(m, 'big'), D, N).to_bytes(256, 'big'))}"


def test_identity_token():
    assert verify_id(token(), KEYS, "app_1", "n", time.time()) == "a@example.com"
    head, body, sign = token().split(".")
    other = token(email="b@example.com").split(".")[1]
    for bad in (token(aud=["app_2"]), token(nonce="x"), token(exp=1), token(iss="https://evil.example"), token(alg="none"), f"{head}.{other}.{sign}", "x", "a.b.c"):
        with pytest.raises(ValueError):
            verify_id(bad, KEYS, "app_1", "n", time.time())


class FakeNet(Net):
    def __init__(self):
        self.forms, self.bodies, self.revoked, self.nonce = [], [], [], None
        self.answers = [GOOD]
        self.scope = f"openid {PLAN}"
        self.left = 3600

    def token(self, form):
        self.forms.append(form)
        return {"access_token": f"access{len(self.forms)}", "refresh_token": f"refresh{len(self.forms)}", "expires_in": self.left, "scope": self.scope, "id_token": token(nonce=self.nonce)}

    def revoke(self, form):
        self.revoked.append(form)

    def jwks(self):
        return KEYS

    def models(self, access):
        return [{"id": "gpt-6-sol", "levels": ["low"]}, {"id": "gpt-6.2-sol", "levels": ["medium", "high"]}, {"id": "gpt-7-luna", "levels": []}]

    def respond(self, access, body):
        self.bodies.append((access, body))
        a = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(a, Exception):
            raise a
        return a


def until(what):
    for _ in range(100):
        if what():
            return
        time.sleep(0.05)
    raise AssertionError("it did not come")


def come_back(c, link, **more):
    q = dict(httpx.URL(link).params)
    c.net.nonce = q["nonce"]
    back = httpx.URL(q["redirect_uri"], params={"code": "c", "state": q["state"], "client_id": "app_1", **more})
    with urllib.request.urlopen(str(back), timeout=10) as r:
        return q, r.read().decode()


@pytest.fixture
def signed(tmp_path):
    c = ChatGPT(tmp_path / "yardimci.bin", FakeNet(), "tamam")
    q, page = come_back(c, c.begin())
    until(lambda: c.state()["signed"])
    with c.lock:  # it says so a moment before it has written the keys
        pass
    assert page == "tamam" and q["client_id"] == "dynamic_agent_client" and q["agent_name_hint"] == "SimLink" and q["code_challenge_method"] == "S256"
    return c


def test_sign_in_keeps_the_keys_unreadable(signed):
    form = signed.net.forms[0]
    assert form["client_id"] == "app_1" and form["resource"] == API and len(form["code_verifier"]) > 40
    assert signed.state() == {"signed": True, "email": "a@example.com", "waiting": False, "link": None, "failed": None}
    raw = signed.vault.path.read_bytes()
    assert b"refresh1" not in raw and b"example.com" not in raw
    again = ChatGPT(signed.vault.path, FakeNet())
    assert again.state()["signed"] and again.v["refresh"] == "refresh1"
    again.begin()  # the second time it is known
    assert dict(httpx.URL(again.link).params)["client_id"] == "app_1"
    again.cancel()


def test_a_foreign_answer_does_not_sign_in(tmp_path):
    c = ChatGPT(tmp_path / "x.bin", FakeNet())
    link = c.begin()
    with pytest.raises(urllib.error.HTTPError):
        come_back(c, link, state="wrong")
    assert c.state()["waiting"] and not c.state()["signed"]
    come_back(c, link, error="access_denied")
    until(lambda: not c.state()["waiting"])
    assert c.state()["failed"] == "denied" and not c.state()["signed"]


def test_without_the_right_to_use_the_plan(tmp_path):
    c = ChatGPT(tmp_path / "x.bin", FakeNet())
    c.net.scope = "openid"
    come_back(c, c.begin())
    until(lambda: not c.state()["waiting"])
    assert c.state()["failed"] == "plan" and not c.state()["signed"]


def test_given_up(tmp_path):
    c = ChatGPT(tmp_path / "x.bin", FakeNet())
    c.begin()
    c.cancel()
    time.sleep(0.7)
    assert c.state() == {"signed": False, "email": "", "waiting": False, "link": None, "failed": None}


def test_asking(signed):
    assert signed.ask("kural", "soru", helper.SCHEMA) == GOOD
    access, body = signed.net.bodies[0]
    assert access == "access1" and body["model"] == "gpt-6.2-sol" and body["reasoning"] == {"effort": "medium"} and body["store"] is False
    assert body["text"]["format"]["strict"] is True


def test_the_key_is_renewed(signed):
    signed._edit(until=time.time() + 60)
    signed.ask("", "", {})
    assert signed.net.forms[-1]["grant_type"] == "refresh_token" and signed.net.bodies[-1][0] == "access2" and signed.v["refresh"] == "refresh2"
    signed.net.answers = [Refused(401), GOOD]
    signed.ask("", "", {})
    assert signed.net.bodies[-1][0] == "access3"


@pytest.mark.parametrize("said, kind", [([Refused(429)], "quota"), ([Refused(200, "insufficient_quota")], "quota"), ([Refused(503)], "offline"), ([httpx.ConnectError("x")], "offline"), ([Refused(401)], "login"), ([Refused(400)], "broken")])
def test_what_goes_wrong(signed, said, kind):
    signed.net.answers = said
    with pytest.raises(Problem) as e:
        signed.ask("", "", {})
    assert e.value.kind == kind


def test_a_level_the_model_does_not_know_is_left_out(signed):
    signed.net.answers = [Refused(400, "bad"), GOOD]
    assert signed.ask("", "", {}) == GOOD
    assert "reasoning" not in signed.net.bodies[-1][1]


def test_an_ended_login_is_forgotten(signed, monkeypatch):
    signed._edit(until=0)
    monkeypatch.setattr(signed.net, "token", lambda form: (_ for _ in ()).throw(Refused(400, "invalid_grant")))
    with pytest.raises(Problem) as e:
        signed.ask("", "", {})
    assert e.value.kind == "login" and not signed.state()["signed"]


def test_logout(signed):
    signed.logout()
    assert signed.net.revoked == [{"token": "refresh1", "client_id": "app_1"}] and not signed.state()["signed"]
    assert not {"access", "refresh", "email"} & set(Vault(signed.vault.path).load())


def test_logout_leaves_nothing_behind_when_the_file_cannot_be_written(signed, monkeypatch):
    path = signed.vault.path
    assert path.exists()
    monkeypatch.setattr(Vault, "save", lambda *_: (_ for _ in ()).throw(OSError()))
    signed.logout()
    assert not path.exists() and not signed.state()["signed"]


def test_turned_off_while_the_models_are_looked_up(signed):
    with pytest.raises(Problem) as e:
        signed.ask("", "", {}, lambda: False)
    assert e.value.kind == "off" and not signed.net.bodies


def test_claude_is_not_taken_from_the_folder_it_was_started_in(tmp_path, monkeypatch):
    name = "claude.exe" if claude_code.os.name == "nt" else "claude"
    (tmp_path / name).write_bytes(b"")
    (tmp_path / "bin").mkdir()
    monkeypatch.setattr(claude_code.Path, "home", lambda: tmp_path / "home")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PATH", claude_code.os.pathsep.join(["", ".", str(tmp_path / "bin")]))
    assert claude_code.find() is None
    (tmp_path / "bin" / name).write_bytes(b"")
    assert claude_code.find() == str(tmp_path / "bin" / name)


def test_stream():
    line = lambda **e: ["data: " + json.dumps(e), ""]  # noqa: E731
    parts = [*line(type="response.output_text.delta", delta="a"), *line(type="response.output_text.delta", delta="b")]
    assert read_stream(iter([*parts, *line(type="response.completed")])) == "ab"
    with pytest.raises(httpx.HTTPError):
        read_stream(iter(parts))
    with pytest.raises(Refused, match="quota"):
        read_stream(iter(line(type="response.failed", response={"error": {"code": "quota"}})))


def test_newest_model():
    assert best([{"id": "gpt-6.10-sol"}, {"id": "gpt-6.9-sol"}])["id"] == "gpt-6.10-sol" and best([{"id": "x"}])["id"] == "x"
    with pytest.raises(Problem):
        best([])


# ---- Claude Code
def test_claude_runs_without_tools_files_or_paid_keys(monkeypatch):
    seen = {}

    def run(args, **kw):
        seen.update(kw, args=args)
        return subprocess.CompletedProcess(args, 0, json.dumps({"is_error": False, "result": "", "structured_output": json.loads(GOOD)}), "")

    monkeypatch.setattr(claude_code, "find", lambda: "claude.exe")
    monkeypatch.setattr(claude_code.subprocess, "run", run)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    monkeypatch.setenv("CLAUDECODE", "1")
    assert json.loads(claude_code.ask("kural", "soru", {})) == json.loads(GOOD)
    a = seen["args"]
    assert a[a.index("--tools") + 1] == "" and a[a.index("--setting-sources") + 1] == "" and "--strict-mcp-config" in a and seen["input"] == "soru"
    assert not {"ANTHROPIC_API_KEY", "CLAUDECODE"} & set(seen["env"])


@pytest.mark.parametrize("why, kind", [("Failed to authenticate: this login reached its time limit", "login"), ("You've hit your limit", "quota"), ("Unable to connect", "offline"), ("?", "broken")])
def test_claude_says_why(monkeypatch, why, kind):
    monkeypatch.setattr(claude_code, "_run", lambda *a: json.dumps({"is_error": True, "result": why}))
    with pytest.raises(Problem) as e:
        claude_code.ask("", "", {})
    assert e.value.kind == kind


def test_no_claude(monkeypatch):
    monkeypatch.setattr(claude_code, "find", lambda: None)
    assert claude_code.state() == {"found": False, "signed": False}
    with pytest.raises(Problem):
        claude_code.ask("", "", {})


# ---- the routes
@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SIMLINK_FAKE_MAPDL", "1")
    monkeypatch.setenv("SIMLINK_FAKE_DELAY", "0")
    with TestClient(create_app(settings_path=tmp_path / "settings.json", out_root=tmp_path / "runs")) as c:
        yield c


def test_nothing_is_asked_while_it_is_off(client):
    assert client.get("/api/ai").json()["on"] is True
    client.put("/api/settings", json={"ai": "off"})
    r = client.post("/api/ai/ask", json={"question": "x"})
    assert r.status_code == 409 and client.app.state.chatgpt.said is None


def test_ask_route(client):
    assert client.post("/api/ai/login").json()["chatgpt"]["signed"] is True
    r = client.post("/api/ai/ask", json={"question": "Bu ne demek?", "screen": {"facts": [{"id": "s", "ansys": True}]}, "talk": [{"who": "me", "text": "a"}]}).json()
    assert "{{s}}" in r["text"] and r["card"]["kind"] == "none" and r["asks"] == ["Peki ya sonra?"]
    bad = client.post("/api/ai/ask", json={"question": "bozuk"})
    assert bad.status_code == 502 and bad.json()["error"]["field"] == "ai_broken"
    assert client.post("/api/ai/ask", json={"question": "x" * 3000}).status_code == 422
    assert client.post("/api/ai/ask", json={"question": "x", "screen": {"facts": "y" * 70_000}}).status_code == 413


def test_the_chosen_account_answers(client):
    class Claude:
        def ask(self, *a):
            raise Problem("login")

    client.app.state.claude = Claude()
    client.put("/api/settings", json={"ai_who": "claude"})
    r = client.post("/api/ai/ask", json={"question": "x"})
    assert r.json()["error"]["field"] == "ai_login" and "Claude Code" in r.json()["error"]["message"]


@pytest.mark.parametrize("headers", [{"origin": "https://evil.example"}, {"host": "evil.example"}, {"origin": "null"}, {"sec-fetch-site": "cross-site"}])
def test_other_pages_cannot_use_the_account(client, headers):
    assert client.post("/api/ai/ask", json={"question": "x"}, headers=headers).status_code == 403
    assert client.get("/api/ai", headers=headers).status_code == 403


def test_reply_form():
    assert helper.read_reply(GOOD)["asks"] == ["a", "b", "c"]
    for bad in ("", "[]", '{"text": " "}', '{"text": "a", "card": {"kind": "delete"}}'):
        with pytest.raises(Problem):
            helper.read_reply(bad)


def test_rules_use_the_names_on_the_buttons():
    tr, en = helper.rules("tr"), helper.rules("en")
    assert "“Parça doktoru”" in tr and "“Part doctor”" in en and "«" not in tr and "{lang}" not in tr
    missing = [n for n in helper.re.findall("«(.+?)»", helper.RULES) if helper.i18n.tr("en", n) == n]
    assert not missing


def test_every_field_is_required_for_the_strict_form():
    def walk(s):
        if s.get("type") == "object":
            assert s["required"] == list(s["properties"]) and s["additionalProperties"] is False
            for q in s["properties"].values():
                walk(q)

    walk(helper.SCHEMA)
    assert set(helper.SCHEMA["properties"]["card"]["properties"]) == set(helper.Card.model_fields)


def test_settings_default():
    assert settings.DEFAULT["ai"] == "on" and settings.DEFAULT["ai_who"] == "chatgpt"
    assert chatgpt.Problem("login").kind == "login"
