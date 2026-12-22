"""The stand-ins for ANSYS. On GitHub (CI=true) there is no GPU, so the fake writes blank pictures instead of
drawing with VTK; the rest of the fake run stays the same."""
import struct

from simlink import pictures
from simlink.templates.plate import PLATE
from webapi import fake


def test_fake_pictures_in_ci_do_not_use_vtk(tmp_path, monkeypatch):
    def draw(*a, **kw):
        raise AssertionError("VTK was used")

    monkeypatch.setenv("CI", "true")
    monkeypatch.setattr(pictures, "render", draw)
    done = fake.FakeSolve(PLATE).save_pictures(None, {}, tmp_path, 1)
    assert sorted(done) == sorted(PLATE.picture_kinds)
    for name in done.values():
        data = (tmp_path / name).read_bytes()
        assert data[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", data[16:24]) == pictures.SIZE
