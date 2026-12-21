import json

import numpy as np

from material.synthetic import make_curve
from material.test_api_analyze import make_client, upload_stress_strain


def body(c, n=3, **extra):
    sp = [{**upload_stress_strain(c, *make_curve(sigma0=300.0 + 10 * i)), "included": True} for i in range(n)]
    return {"specimens": sp, **extra}


def test_average_shape(tmp_path):
    c = make_client(tmp_path)
    r = c.post("/api/mat/average", json=body(c))
    assert r.status_code == 200
    j = r.json()
    json.dumps(j, allow_nan=False)
    assert j["stats"]["n_specimens"] == 3 and j["stats"]["sd"]["uts"] > 0
    assert len(j["members"]) == 3 and all(m["E"] and m["uts"] and m["error"] is None for m in j["members"])
    assert len(j["charts"]["others"]) == 3 and len(j["charts"]["others"][0]["strain"]) <= 400
    assert j["results"]["uts"] == np.mean([m["uts"] for m in j["members"]])
    assert j["charts"]["uts"]["stress"] == j["results"]["uts"]


def test_excluded_specimen_is_listed_but_not_averaged(tmp_path):
    c = make_client(tmp_path)
    b = body(c)
    b["specimens"][2]["included"] = False
    j = c.post("/api/mat/average", json=b).json()
    assert j["stats"]["n_specimens"] == 2 and len(j["charts"]["others"]) == 2 and j["members"][2]["uts"]


def test_bad_specimen_is_skipped_and_reported(tmp_path):
    c = make_client(tmp_path)
    b = body(c)
    b["specimens"][1].update(mode="force_extension", A0=None, L0=50)
    j = c.post("/api/mat/average", json=b).json()
    assert j["members"][1]["error"] and j["stats"]["n_specimens"] == 2
    assert any("ortalamaya girmedi" in n["text"] for n in j["notes"])


def test_all_bad_is_a_field_error(tmp_path):
    c = make_client(tmp_path)
    b = body(c)
    for s in b["specimens"]:
        s.update(mode="force_extension", A0=None, L0=50)
    r = c.post("/api/mat/average", json=b)
    # the file has a stress (MPa) column, so force mode is refused on the columns first
    assert r.status_code == 422 and r.json()["error"]["field"] == "columns"


def test_exports_use_the_average(tmp_path):
    c = make_client(tmp_path)
    b = body(c)
    table = c.post("/api/mat/average", json=b).json()["table"]
    lines = c.post("/api/mat/average/csv", json=b).text.splitlines()
    assert lines[0] == "Plastic Strain [-],Stress [MPa]" and len(lines) == len(table) + 1
    assert "TB,PLAS" in c.post("/api/mat/average/apdl", json=b).json()["text"]


def test_thirty_files_stay_loaded(tmp_path):
    c = make_client(tmp_path)
    s, t = make_curve(n_points=200)
    sp = [upload_stress_strain(c, s, t) for _ in range(30)]
    assert c.post("/api/mat/average", json={"specimens": sp}).json()["stats"]["n_specimens"] == 30


def test_sd_band_in_charts(tmp_path):
    c = make_client(tmp_path)
    ch = c.post("/api/mat/average", json=body(c)).json()["charts"]
    assert len(ch["eng"]["sd"]) == len(ch["eng"]["stress"]) and max(ch["eng"]["sd"]) > 0
    assert len(ch["true"]["sd"]) == len(ch["true"]["sigma_p"])
    one = c.post("/api/mat/average", json=body(c, n=1)).json()["charts"]
    assert one["eng"]["sd"] is None


def test_store_keeps_files_in_use():
    from webapi.material import store
    keep = store.put(None, "a", False)
    for _ in range(store.MAX_ENTRIES - 1):
        store.put(None, "x", False)
    store.get(keep)
    store.put(None, "y", False)
    assert store.get(keep).name == "a"
