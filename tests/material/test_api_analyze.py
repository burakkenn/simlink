import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from materialfit.io import load_table, to_engineering
from materialfit.pipeline import analyze
from webapi.main import create_app
from material.synthetic import make_curve

SAMPLE = Path(__file__).resolve().parents[2] / "samples" / "ornek_celik.csv"


def make_client(tmp_path):
    (tmp_path / "index.html").write_text("<html>MF</html>", encoding="utf-8")
    return TestClient(create_app(dist_dir=tmp_path, settings_path=tmp_path / "s.json"))


def sample_req(c):
    j = c.post("/api/mat/sample").json()
    xi, yi = j["guess"]
    return {"file_id": j["file_id"], "mode": j["mode_guess"], "x_col": j["columns"][xi],
            "y_col": j["columns"][yi], "A0": 78.5, "L0": 50}


def upload_stress_strain(c, strain, stress):
    csv = "Gerinim;Gerilme (MPa)\n" + "\n".join(f"{float(a)!r};{float(b)!r}" for a, b in zip(strain, stress))
    j = c.post("/api/mat/load", files={"file": ("a.csv", csv.encode("utf-8"))}).json()
    return {"file_id": j["file_id"], "mode": "stress_strain", "x_col": "Gerinim", "y_col": "Gerilme (MPa)"}


def test_sample_defaults(tmp_path):
    c = make_client(tmp_path)
    req = sample_req(c)
    r = c.post("/api/mat/analyze", json=req)
    assert r.status_code == 200
    j = r.json()
    df = load_table(str(SAMPLE), SAMPLE.name)
    ref = analyze(to_engineering(df, req["mode"], req["x_col"], req["y_col"], A0=78.5, L0=50))
    assert abs(j["results"]["E"] - ref.elastic.E) / ref.elastic.E < 0.02
    assert j["brittle"] is False
    assert len(j["charts"]["eng"]["strain"]) <= 2000
    assert len(j["auto_range"]) == 2
    assert j["results"]["rp02"] is not None and j["results"]["n"] is not None
    assert [m["model"] for m in j["charts"]["models"]] and len(j["charts"]["models"][0]["x"]) == 60
    assert j["table"] and set(j["table"][0]) == {"eps", "sigma", "source"}
    assert all(set(n) == {"text", "kind", "area"} for n in j["notes"])
    json.dumps(j, allow_nan=False)


def test_missing_a0_is_field_error(tmp_path):
    c = make_client(tmp_path)
    req = sample_req(c)
    req["A0"] = None
    r = c.post("/api/mat/analyze", json=req)
    assert r.status_code == 422
    assert r.json()["error"]["field"] == "A0"


def test_unknown_file(tmp_path):
    r = make_client(tmp_path).post("/api/mat/analyze", json={
        "file_id": "nope", "mode": "stress_strain", "x_col": "a", "y_col": "b"})
    assert r.status_code == 422 and r.json()["error"]["field"] == "file"


def test_z_gives_fracture_and_source_z(tmp_path):
    c = make_client(tmp_path)
    req = sample_req(c)
    req["z_pct"] = 55
    ext = c.post("/api/mat/analyze", json=req).json()["charts"]["ext"]
    assert ext["alpha_source"] == "Z"
    assert ext["fracture"] is not None
    assert len(ext["x"]) == len(ext["swift"]) == len(ext["voce"]) == len(ext["used"])


def test_user_alpha(tmp_path):
    c = make_client(tmp_path)
    req = sample_req(c)
    req["alpha"] = 1.0
    ext = c.post("/api/mat/analyze", json=req).json()["charts"]["ext"]
    assert ext["alpha_source"] == "kullanıcı" and ext["alpha"] == 1.0


def test_explicit_range_is_used(tmp_path):
    c = make_client(tmp_path)
    req = sample_req(c)
    auto = c.post("/api/mat/analyze", json=req).json()["auto_range"]
    req["range"] = [auto[0], auto[1] * 0.8]
    j = c.post("/api/mat/analyze", json=req).json()
    assert j["auto_range"] == auto
    assert j["charts"]["elastic"]["range"] == req["range"]


def test_brittle(tmp_path):
    c = make_client(tmp_path)
    e = np.linspace(0, 0.0015, 200)
    req = upload_stress_strain(c, e, 200000 * e - 3e6 * e**2)
    r = c.post("/api/mat/analyze", json=req)
    assert r.status_code == 200
    j = r.json()
    assert j["brittle"] is True
    assert j["results"]["rp02"] is None and j["results"]["n"] is None
    assert j["table"] == []
    assert j["charts"]["ext"] is None and j["charts"]["yield"] is None
    assert any("gevrek" in n["text"] for n in j["notes"])
    json.dumps(j, allow_nan=False)


def test_large_upload_fast_and_thinned(tmp_path):
    c = make_client(tmp_path)
    strain, stress = make_curve(n_points=100_000)
    req = upload_stress_strain(c, strain, stress)
    t0 = time.perf_counter()
    r = c.post("/api/mat/analyze", json=req)
    dt = time.perf_counter() - t0
    assert r.status_code == 200
    assert dt < 2.0, dt
    eng = r.json()["charts"]["eng"]
    assert len(eng["strain"]) <= 2000
    assert max(eng["stress"]) == float(stress.max())
    assert r.json()["results"]["uts"] == float(stress.max())
    ch = r.json()["charts"]
    pairs = [(ch["eng"]["strain"], ch["eng"]["stress"]), (ch["true"]["eps_p"], ch["true"]["sigma_p"])]
    pairs += [(m["x"], m["y"]) for m in ch["models"]]
    if ch["ext"]:
        pairs += [(ch["ext"]["x"], ch["ext"][k]) for k in ("swift", "voce", "used")]
    for xs, ys in pairs:
        assert len(xs) == len(ys) <= 2000
    assert len(ch["true"]["eps_p"]) > 100
