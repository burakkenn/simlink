from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app.py")


def _app():
    return AppTest.from_file(APP, default_timeout=60).run()


def test_app_loads_with_plate_explanation():
    at = _app()
    assert not at.exception
    assert any("çeyrek simetri" in md.value for md in at.markdown)


def test_invalid_plate_not_solved(tmp_path, monkeypatch):
    from simlink import runner, session

    def no_ansys(*a, **k):
        raise AssertionError("ANSYS must not start for an invalid case")

    monkeypatch.setattr(session, "start_mapdl", no_ansys)
    monkeypatch.setattr(runner, "default_out_root", lambda: tmp_path)
    at = _app()
    at.number_input(key="plate_d").set_value(50.0).run()
    at.button[0].click().run()
    assert not at.exception, at.exception
    df = at.dataframe[0].value
    assert list(df["durum"]) == ["geçersiz"] and "delik" in df["mesaj"][0]
    assert not at.error


def test_vpn_error_shown(tmp_path, monkeypatch):
    from simlink import runner, session

    def offline(*a, **k):
        raise session.MapdlUnavailable("ANSYS başlatılamadı. İTÜ VPN açık mı?")

    monkeypatch.setattr(session, "start_mapdl", offline)
    monkeypatch.setattr(runner, "default_out_root", lambda: tmp_path)
    at = _app()
    at.button[0].click().run()
    assert any("VPN" in e.value for e in at.error)
    assert list(tmp_path.iterdir()) == []


def test_tensile_tab_loads_sample_material():
    at = _app()
    at.radio[0].set_value("Çekme numunesi").run()
    assert not at.exception, at.exception
    assert any("Malzeme hazır" in s.value for s in at.success)
    assert any("eksenel simetri" in md.value for md in at.markdown)
