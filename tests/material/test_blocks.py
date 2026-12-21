"""Files holding several specimens one after another, and readable messages for internal errors."""
import numpy as np
import pytest

from materialfit.io import load_table, load_tables


def _block(name, n, scale):
    t = np.arange(n) * 0.01
    force = scale * 1000 * np.minimum(t, 0.4 + 0.05 * t)
    rows = [f'"{name}",', '"Time","Force","Stroke","Ext.1"', '"sec","N","mm","mm"']
    for a, f in zip(t, force):
        rows.append(",".join(f'"{v:.6g}"'.replace(".", ",") for v in (a, f, a * 0.5, a * 0.3)))
    return rows


def shimadzu(n_blocks=3, n=120):
    head = [
        '"Test Name","Test Mode","Speed","Shape"',
        '"x.xtak","Single","1mm/min","Plate"',
        '',
        '"Name","Thickness","Width","Gauge_Length"',
        '"Size Unit:","mm","mm","mm"',
    ] + ['"0036_01","2,0500","5,0000","50,0000"'] * n_blocks + [
        '',
        '"Name","E Modul","Max_Stress"',
        '"Unit","GPa","MPa"',
        '"0036_01","1,12289","39,8"',
        '"Average","1,50798","39,9"',
        '',
    ]
    body = []
    for k in range(n_blocks):
        body += _block("0036_01", n + 10 * k, 1 + 0.1 * k) + [""]
    return ("\n".join(head + body)).encode("utf-8")


def test_every_block_is_a_specimen():
    dfs = load_tables(shimadzu(3), "t.csv")
    assert len(dfs) == 3
    assert [len(d) for d in dfs] == [120, 130, 140]
    assert list(dfs[0].columns) == ["Time (sec)", "Force (N)", "Stroke (mm)", "Ext.1 (mm)"]


def test_quoted_decimal_commas_are_read():
    df = load_tables(shimadzu(1), "t.csv")[0]
    assert df["Time (sec)"].iloc[5] == pytest.approx(0.05)
    assert df["Force (N)"].max() > 100


def test_load_table_gives_the_first_block():
    df = load_table(shimadzu(3), "t.csv")
    assert len(df) == 120


def test_small_numeric_table_before_the_header_is_not_data():
    text = "Thickness;Width\n2;5\n2;5\n\nStrain (%);Stress (MPa)\n" + "\n".join(
        f"{i * 0.1};{i * 3}" for i in range(50))
    df = load_table(text.encode(), "a.csv")
    assert list(df.columns) == ["Strain (%)", "Stress (MPa)"]
    assert len(df) == 50


def test_a_stray_line_inside_the_data_does_not_split_it():
    lines = [f"{i * 0.1};{i * 3}" for i in range(60)]
    lines.insert(30, "pause")
    text = "Strain (%);Stress (MPa)\n" + "\n".join(lines)
    dfs = load_tables(text.encode(), "a.csv")
    assert len(dfs) == 1 and len(dfs[0]) == 60


def test_tiny_file_still_loads():
    df = load_table(b"x;y\n1;2\n2;4\n3;6\n", "a.csv")
    assert len(df) == 3


# ---------------------------------------------------------------- API

def test_api_load_returns_the_other_blocks(tmp_path):
    from material.test_api_analyze import make_client
    c = make_client(tmp_path)
    j = c.post("/api/mat/load", files={"file": ("t.csv", shimadzu(3))}).json()
    assert j["name"] == "t.csv #1" and j["rows"] == 120
    assert [m["name"] for m in j["more"]] == ["t.csv #2", "t.csv #3"]
    assert len({j["file_id"], *(m["file_id"] for m in j["more"])}) == 3
    assert all(m["more"] == [] for m in j["more"])


def test_api_single_block_has_no_more(tmp_path):
    from material.test_api_analyze import make_client
    j = make_client(tmp_path).post("/api/mat/sample").json()
    assert j["more"] == []


def _crash(*_a, **_k):
    raise np.linalg.LinAlgError("SVD did not converge")


def test_internal_error_is_readable(tmp_path, monkeypatch):
    from webapi.material import analysis as main
    from material.test_api_analyze import make_client, sample_req
    c = make_client(tmp_path)
    req = sample_req(c)
    monkeypatch.setattr(main, "analyze", _crash)
    r = c.post("/api/mat/analyze", json=req)
    assert r.status_code == 422
    msg = r.json()["error"]["message"]
    assert msg.startswith("Bu veriyle hesap yapılamadı")
    assert "SVD" not in msg  # the raw text only goes to the log


def test_average_skips_a_specimen_that_crashes(tmp_path, monkeypatch):
    from webapi.material import analysis as main
    from material.test_api_analyze import make_client
    c = make_client(tmp_path)
    j = c.post("/api/mat/load", files={"file": ("t.csv", shimadzu(3))}).json()
    ids = [j["file_id"]] + [m["file_id"] for m in j["more"]]
    real = main.analyze_specimen.__wrapped__

    def flaky(file_id, *a):
        if file_id == ids[1]:
            _crash()
        return real(file_id, *a)

    monkeypatch.setattr(main, "analyze_specimen", flaky)
    sp = [{"file_id": i, "mode": "force_extension", "x_col": "Ext.1 (mm)", "y_col": "Force (N)",
           "A0": 10.25, "L0": 50, "included": True} for i in ids]
    r = c.post("/api/mat/average", json={"specimens": sp})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["members"][1]["error"].startswith("Bu veriyle hesap yapılamadı")
    assert any("2. numune" in n["text"] for n in body["notes"])
