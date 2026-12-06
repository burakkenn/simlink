import struct

import numpy as np
import pytest

from simlink import pictures


def _png_size(path):
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", data[16:24])


def test_render_writes_png(tmp_path):
    g = pictures.synthetic_grid()
    out = tmp_path / "a.png"
    pictures.render(g, g.points[:, 0].copy(), out, pictures.LABELS["vonmises"])
    assert _png_size(out) == (1400, 800)


@pytest.mark.parametrize("kw", [{"mirror": ("x", "y")}, {"mirror": ("y",), "revolve": True}])
def test_render_mirror_and_revolve(tmp_path, kw):
    g = pictures.synthetic_grid()
    out = tmp_path / "b.png"
    pictures.render(g, g.points[:, 1].copy(), out, pictures.LABELS["plastic"], **kw)
    assert _png_size(out) == (1400, 800)
    assert out.stat().st_size > 10_000


def test_render_rejects_wrong_length(tmp_path):
    g = pictures.synthetic_grid()
    with pytest.raises(ValueError):
        pictures.render(g, np.zeros(3), tmp_path / "c.png", "x")
