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


class _Mesh:
    def __init__(self, grid, nnum):
        self.grid, self.nnum = grid, nnum


class _Post:
    def __init__(self, n):
        self.n = n

    def nodal_eqv_stress(self):
        return np.arange(self.n, dtype=float)


class _Mapdl:
    def __init__(self, grid, nnum):
        self.mesh, self.post_processing = _Mesh(grid, nnum), _Post(len(nnum))


def test_from_mapdl_maps_values_by_node_number():
    g = pictures.synthetic_grid(nx=2, ny=1)
    nnum = np.sort(np.asarray(g["ansys_node_num"]))
    g["ansys_node_num"] = g["ansys_node_num"][::-1].copy()  # grid order differs from nnum order
    _, v = pictures.from_mapdl(_Mapdl(g, nnum), "vonmises")
    assert list(v) == [float(n - 1) for n in g["ansys_node_num"]]


def test_from_mapdl_refuses_nodes_without_results():
    g = pictures.synthetic_grid(nx=2, ny=1)
    nnum = np.asarray(g["ansys_node_num"])[[0, 1, 3, 4, 5]]  # node 3 has no result
    with pytest.raises(ValueError):
        pictures.from_mapdl(_Mapdl(g, nnum), "vonmises")
