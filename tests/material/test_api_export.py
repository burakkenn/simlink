import numpy as np

from material.test_api_analyze import make_client, sample_req, upload_stress_strain


def brittle_req(c):
    e = np.linspace(0, 0.0015, 200)
    return upload_stress_strain(c, e, 200000 * e - 3e6 * e**2)


def test_csv_sample(tmp_path):
    c = make_client(tmp_path)
    r = c.post("/api/mat/export/csv", json=sample_req(c))
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert r.headers["content-disposition"] == 'attachment; filename="materialfit_ansys.csv"'
    lines = r.text.strip().splitlines()
    assert lines[0] == "Plastic Strain [-],Stress [MPa]"
    assert "Kaynak" not in r.text
    rows = [tuple(float(v) for v in ln.split(",")) for ln in lines[1:]]
    assert len(rows) > 2
    for (e0, s0), (e1, s1) in zip(rows, rows[1:]):
        assert e1 > e0 and s1 > s0


def test_csv_brittle_is_409(tmp_path):
    c = make_client(tmp_path)
    r = c.post("/api/mat/export/csv", json=brittle_req(c))
    assert r.status_code == 409
    assert r.json() == {"error": {
        "message": "Plastisite tablosu yok: Rp0,2 ya da pekleşme eğrisi belirlenemedi. ANSYS'te yalnızca E ve ν gir.",
        "field": "genel"}}


def test_apdl_sample(tmp_path):
    c = make_client(tmp_path)
    r = c.post("/api/mat/export/apdl", json=sample_req(c))
    assert r.status_code == 200
    text = r.json()["text"]
    assert "MP,EX" in text and "TB,PLAS" in text


def test_apdl_brittle(tmp_path):
    c = make_client(tmp_path)
    text = c.post("/api/mat/export/apdl", json=brittle_req(c)).json()["text"]
    assert "MP,EX" in text and "TB," not in text
