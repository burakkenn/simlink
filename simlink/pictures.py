"""Contour pictures (PNG) of a solved case: ANSYS-like banded colours, drawn off-screen with PyVista.

`render` only needs a mesh and one value per node, so it is tested without ANSYS;
`from_mapdl` reads those from a live MAPDL session in /POST1.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pyvista as pv

LABELS = {
    "vonmises": "von Mises gerilmesi (MPa)",
    "plastic": "Eşdeğer plastik şekil değiştirme (-)",
    "deform": "Toplam yer değiştirme (mm)",
}
SIZE = (1400, 800)
BANDS = 9  # ANSYS shows 9 colour bands
PLATE_WARP = 0.05  # plate: largest move drawn as 5 % of the body size (real moves are invisible)


def synthetic_grid(nx: int = 20, ny: int = 10, w: float = 10.0, h: float = 5.0) -> pv.UnstructuredGrid:
    """Flat quad mesh in the XY plane with its corner at the origin (tests and fake ANSYS)."""
    x, y = np.meshgrid(np.linspace(0, w, nx + 1), np.linspace(0, h, ny + 1))
    grid = pv.StructuredGrid(x, y, np.zeros_like(x)).cast_to_unstructured_grid()
    grid["ansys_node_num"] = np.arange(1, grid.n_points + 1)
    return grid


def _mirrored(grid: pv.DataSet, axes) -> pv.DataSet:
    for ax in axes:
        normal = (1, 0, 0) if ax == "x" else (0, 1, 0)
        grid = grid.merge(grid.reflect(normal, point=(0, 0, 0)))
    return grid


def render(grid: pv.UnstructuredGrid, values: np.ndarray, path: Path, label: str, *,
           mirror: tuple[str, ...] = (), revolve: bool = False) -> None:
    """Write `path` (PNG, SIZE): `values` coloured on `grid`, mirrored about the origin planes in
    `mirror`; `revolve` spins the (axisymmetric) section 270° about Y so the inside stays visible."""
    values = np.asarray(values, float)
    if values.shape != (grid.n_points,):
        raise ValueError(f"{grid.n_points} düğüm için {values.shape} değer verildi")
    body = grid.copy()
    body.clear_data()
    body["v"] = values  # attached first: mirroring and revolving carry it along
    body = _mirrored(body, mirror)
    if revolve:
        body = body.extract_surface(algorithm=None).extrude_rotate(resolution=90, rotation_axis=(0, 1, 0),
                                                      angle=270.0, capping=True)
    pl = pv.Plotter(off_screen=True, window_size=SIZE)
    pl.set_background("white")
    pl.add_mesh(body, scalars="v", cmap="jet", n_colors=BANDS, smooth_shading=revolve,
                show_scalar_bar=True,
                scalar_bar_args={"title": label, "color": "black", "fmt": "%.3g", "n_labels": BANDS + 1,
                                 "vertical": True, "position_x": 0.86, "position_y": 0.1,
                                 "height": 0.8, "width": 0.06, "title_font_size": 18,
                                 "label_font_size": 15})
    if revolve:
        pl.view_xy()
        pl.camera.azimuth = -35
        pl.camera.elevation = 15
        pl.reset_camera()
    else:
        pl.view_xy()
        pl.reset_camera()
        pl.camera.tight(padding=0.08, adjust_render_window=False, view="xy")
    pl.screenshot(str(path))
    pl.close()
