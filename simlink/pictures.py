"""Contour pictures (PNG) of a solved case: ANSYS-like banded colours, drawn off-screen with PyVista.

`render` only needs a mesh and one value per node, so it is tested without ANSYS;
`from_mapdl` reads those from a live MAPDL session in /POST1.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pyvista as pv

from simlink import i18n

LABELS = {
    "vonmises": "von Mises gerilmesi (MPa)",
    "plastic": "Eşdeğer plastik gerinim (-)",
    "deform": "Toplam yer değiştirme (mm)",
}
SIZE = (1400, 800)
GAP = "\n "  # an empty line under the colour bar's title: it must not touch the top number
BANDS = 9  # ANSYS shows 9 colour bands
PLATE_WARP = 0.05  # plate: largest move drawn as 5 % of the body size (real moves are invisible)
FONT = Path(r"C:\Windows\Fonts\segoeui.ttf")  # VTK's own fonts have no ş, ğ, ı
TILT = -35.0  # revolved body: look into the cut-away quarter (it faces -y, +z)
BODY_W, BODY_H = 0.80, 0.85  # share of the picture a flat body may fill; the colour bar is on the right


def synthetic_grid(nx: int = 20, ny: int = 10, w: float = 10.0, h: float = 5.0) -> pv.UnstructuredGrid:
    """Flat quad mesh in the XY plane with its corner at the origin (tests and fake ANSYS)."""
    x, y = np.meshgrid(np.linspace(0, w, nx + 1), np.linspace(0, h, ny + 1))
    grid = pv.StructuredGrid(x, y, np.zeros_like(x)).cast_to_unstructured_grid()
    grid["ansys_node_num"] = np.arange(1, grid.n_points + 1)
    return grid


def _mirrored(grid: pv.DataSet, axes) -> pv.DataSet:
    for ax in axes:
        normal = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[ax]
        grid = grid.merge(grid.reflect(normal, point=(0, 0, 0)))
    return grid


def english_path(path: Path) -> Path:
    return path.with_name(f"{path.stem}_en{path.suffix}")


def in_language(path: Path, lang: str) -> Path:
    """The picture with labels in `lang`; runs from before the language option only have the Turkish one."""
    en = english_path(path)
    return en if lang == "en" and en.is_file() else path


def render(grid: pv.UnstructuredGrid, values: np.ndarray, path: Path, label: str, *,
           mirror: tuple[str, ...] = (), revolve: bool = False, solid: bool = False) -> None:
    """Write `path` (PNG, SIZE): `values` coloured on `grid`, mirrored about the origin planes in
    `mirror`; `revolve` spins the (axisymmetric) section 270° about Y so the inside stays visible;
    `solid` shows a 3D body laid down and tilted so its thickness shows.
    The same view is also written with the English label, next to it (case_001_vonmises_en.png)."""
    path = Path(path)
    for old in (path, english_path(path)):
        old.unlink(missing_ok=True)  # never keep an older mesh's picture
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
        body = body.rotate_z(-90.0)  # lay the specimen down: a long body fills a wide picture
    elif solid:
        body = body.extract_surface(algorithm=None).rotate_z(-90.0)
    shaded = revolve or solid
    pl = pv.Plotter(off_screen=True, window_size=SIZE)
    try:
        pl.set_background("white")
        pl.add_mesh(body, scalars="v", cmap="jet", n_colors=BANDS, smooth_shading=revolve,
                    ambient=0.55 if shaded else 0.0, diffuse=0.5 if shaded else 1.0, specular=0.0,
                    show_scalar_bar=True,
                    scalar_bar_args={"title": label + GAP, "color": "black", "fmt": "%.3g", "n_labels": BANDS + 1,
                                     "vertical": True, "position_x": 0.86, "position_y": 0.1,
                                     "height": 0.8, "width": 0.06, "title_font_size": 18,
                                     "label_font_size": 15})
        _turkish_font(pl)
        _fit_flat(pl, body.bounds)
        if shaded:
            pl.camera.elevation = TILT
        pl.screenshot(str(path))
        for bar in pl.scalar_bars.values():
            bar.SetTitle(i18n.tr("en", label) + GAP)
        pl.render()
        pl.screenshot(str(english_path(path)))
    finally:
        pl.close()


def node_order(mapdl, grid) -> np.ndarray:
    """For every point of `grid`, its place in MAPDL's per-node result arrays."""
    nnum, ids = np.asarray(mapdl.mesh.nnum), np.asarray(grid["ansys_node_num"])
    order = np.searchsorted(nnum, ids)
    if np.any(order >= len(nnum)) or np.any(nnum[np.minimum(order, len(nnum) - 1)] != ids):
        raise ValueError("ağdaki bazı düğümlerin sonucu yok; renkler yanlış düğüme düşerdi")
    return order


def from_mapdl(mapdl, kind: str, warp: float | None = None) -> tuple[pv.UnstructuredGrid, np.ndarray]:
    """Mesh + one value per node for `kind`, from the active result set (call inside /POST1).
    `deform` moves the nodes: by the real displacement (warp=None) or scaled so the largest move
    is `warp` × the body size."""
    grid = mapdl.mesh.grid.copy()
    order = node_order(mapdl, grid)
    pp = mapdl.post_processing
    if kind == "vonmises":
        return grid, np.asarray(pp.nodal_eqv_stress(), float)[order]
    if kind == "plastic":
        return grid, np.asarray(pp.nodal_plastic_eqv_strain(), float)[order]
    if kind == "deform":
        u = np.asarray(pp.nodal_displacement("ALL"), float)[order]
        mag = np.linalg.norm(u, axis=1)
        scale = 1.0
        if warp is not None and mag.max() > 0:
            scale = warp * max(grid.bounds[1] - grid.bounds[0], grid.bounds[3] - grid.bounds[2]) / mag.max()
        grid.points = grid.points + scale * u
        return grid, mag
    raise ValueError(f"bilinmeyen görüntü türü: {kind}")


def save_all(mapdl, kinds, folder: Path, index: int, *, warp: float | None = None, **layout) -> dict[str, str]:
    """Render every kind to case_NNN_<kind>.png; a kind that fails is skipped, the rest still come."""
    done = {}
    for kind in kinds:
        name = f"case_{index:03d}_{kind}.png"
        try:
            grid, values = from_mapdl(mapdl, kind, warp)
            render(grid, values, Path(folder) / name, LABELS[kind], **layout)
            done[kind] = name
        except Exception:  # noqa: BLE001 — a picture must never cost the results
            pass
    return done


def _turkish_font(pl: pv.Plotter) -> None:
    if not FONT.exists():
        return
    for bar in pl.scalar_bars.values():
        for prop in (bar.GetTitleTextProperty(), bar.GetLabelTextProperty()):
            prop.SetFontFamily(4)  # VTK_FONT_FILE
            prop.SetFontFile(str(FONT))


def _fit_flat(pl: pv.Plotter, bounds) -> None:
    """Look straight at the XY plane and fit the body into the left part of the picture."""
    x0, x1, y0, y1 = bounds[0], bounds[1], bounds[2], bounds[3]
    w, h = x1 - x0, y1 - y0
    aspect = SIZE[0] / SIZE[1]
    scale = max(w / (2 * BODY_W * aspect), h / (2 * BODY_H))  # half the visible height
    visible_w = 2 * scale * aspect
    fx = (x0 + x1) / 2 + (0.5 - BODY_W / 2 - 0.02) * visible_w  # body centred in the left part
    cy = (y0 + y1) / 2
    pl.enable_parallel_projection()
    pl.camera.focal_point = (fx, cy, 0.0)
    pl.camera.position = (fx, cy, 10 * max(w, h))
    pl.camera.up = (0.0, 1.0, 0.0)
    pl.camera.parallel_scale = scale
    pl.renderer.ResetCameraClippingRange()
