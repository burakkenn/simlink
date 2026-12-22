"""Uploaded tables survive a server restart, so a saved work can be reopened."""
import pandas as pd
import pytest

from webapi.material import store


@pytest.fixture
def disk(tmp_path):
    store.configure(tmp_path / "files")
    yield tmp_path / "files"
    store.configure(None)


def test_table_comes_back_from_disk_after_restart(disk):
    df = pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})
    df.attrs["A0"] = 19.695
    fid = store.put(df, "x.lis", False)
    store._entries.clear()  # what a restart loses
    e = store.get(fid)
    assert e.name == "x.lis" and not e.is_sample
    assert e.df.equals(df) and e.df.attrs["A0"] == 19.695


def test_unknown_id_is_still_a_file_error(disk):
    from materialfit.notes import InputError
    with pytest.raises(InputError) as ei:
        store.get("0" * 32)
    assert ei.value.field == "file"


@pytest.mark.parametrize("why", ["locked", "damaged"])
def test_a_file_that_is_there_but_cannot_be_read_is_not_missing(disk, monkeypatch, why):
    """Only a missing file is a "file" error: the page then drops the work from its list."""
    import builtins

    from materialfit.notes import InputError
    fid = store.put(pd.DataFrame({"a": [1.0]}), "x.csv", False)
    store._entries.clear()
    if why == "damaged":
        (disk / f"{fid}.pkl").write_bytes(b"half a file")
    else:
        def locked(*a, **k):
            raise PermissionError("locked")
        monkeypatch.setattr(builtins, "open", locked)
    with pytest.raises(InputError) as ei:
        store.get(fid)
    monkeypatch.undo()
    assert ei.value.field == "read" and "okunamadı" in str(ei.value)


def test_odd_ids_never_touch_other_paths(disk):
    from materialfit.notes import InputError
    with pytest.raises(InputError):
        store.get("../../settings")


def test_disk_keeps_only_the_newest(disk, monkeypatch):
    monkeypatch.setattr(store, "MAX_DISK", 3)
    ids = [store.put(pd.DataFrame({"a": [float(i)]}), f"{i}.csv", False) for i in range(5)]
    assert len(list(disk.glob("*.pkl"))) == 3
    store._entries.clear()
    assert store.get(ids[-1]).name == "4.csv"


def test_api_reopens_after_restart(tmp_path):
    from material.test_api_analyze import make_client, sample_req
    c = make_client(tmp_path)
    req = sample_req(c)
    store._entries.clear()
    r = c.post("/api/mat/analyze", json=req)
    assert r.status_code == 200
