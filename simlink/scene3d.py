"""The ANSYS result of a solved case as 3D data for the browser: case_NNN_scene.json.

The model is mirrored to the whole body here; spinning a section (`revolve`), extruding a plate (`plane`) and
warping are done in the browser. Points are undeformed, in mm, and only the corner nodes of the drawn surface
are kept. Arrays are base64 little-endian float32 / uint32. `write` needs only a mesh and one value per node,
so it is tested without ANSYS; `save` reads those from a live MAPDL session in /POST1.
"""
from __future__ import annotations

import base64
import json
import logging
import re
import sys
from pathlib import Path
from typing import Literal

import numpy as np

from simlink import pictures

Shape = Literal["revolve", "solid", "plane"]
SCENE_NAME = re.compile(r"^case_\d{3}_scene\.json$")
FRAMES = 12
FOLLOWED = 0.015  # force error of a blend between moments, as a share of the force peak, that needs no moment more
MAX_BYTES = 24 * 1024 * 1024  # a bigger file gets fewer frames, but never less than the force peak and the last one
VALUE_KINDS = ("vonmises", "plastic")  # one number per node, read from ANSYS; `deform` is the size of u
# VTK cell type -> corner count (quadratic cells list their corners first)
CORNERS = {5: 3, 8: 4, 9: 4, 10: 4, 11: 8, 12: 8, 13: 6, 14: 5, 22: 3, 23: 4, 24: 4, 25: 8, 26: 6, 27: 5}
AS_LINEAR = {22: 5, 23: 9, 24: 10, 25: 12, 26: 13, 27: 14}
FACES = {  # VTK's corner order; which way round does not matter, faces are turned outward afterwards
    10: ((0, 1, 2), (0, 1, 3), (1, 2, 3), (2, 0, 3)),
    12: ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)),
    13: ((0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)),
    14: ((0, 3, 2, 1), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)),
}


def scene_name(index: int) -> str:
    """The file of case `index` (1, 2, …) in its run folder; SCENE_NAME matches it."""
    return f"case_{index:03d}_scene.json"


def frame_sets(sets: list, curve: list, n: int = FRAMES) -> list[tuple[int, int]]:
    """(curve index, result set) of up to `n` moments of the kept curve, where the curve bends; always with the
    force peak and the last point. A point without a result set (None) is never chosen."""
    have = [i for i in range(min(len(sets), len(curve))) if sets[i] is not None]
    return [(i, sets[i]) for i in _bends(have, curve, n)]


def _bends(have: list[int], curve, n: int) -> list[int]:
    """Up to `n` of the ascending curve indexes `have`, with the force peak and the last one among them (n below 2
    still gives those two). The page blends two moments by elongation (web/src/stage/result.ts, momentAt), so the
    point whose force such a blend misses most comes next. Once the curve is followed: one in the neck, where the
    force hardly tells how fast the strain grows, then the middle of the longest stretches of the drawn curve.
    A smaller `n` gives the first ones of the same order."""
    if len(have) <= max(n, 1):
        return have
    ids = np.asarray(have)
    c = np.asarray(curve, float)[:, :2]
    dl, force = (c / np.where(c.max(axis=0) > 0, c.max(axis=0), 1.0)).T
    peak, last = int(ids[np.argmax(force[ids])]), have[-1]
    chosen = {peak, last}
    while len(chosen) < n:
        knots = np.array([0, *sorted(chosen - {0})])  # 0: the unloaded body
        right = np.clip(np.searchsorted(knots, ids), 1, len(knots) - 1)
        a, b = knots[right - 1], knots[right]
        way = dl[b] - dl[a]
        share = np.clip(np.divide(dl[ids] - dl[a], way, out=np.zeros(len(ids)), where=way > 0), 0, 1)
        score = np.abs(force[a] + share * (force[b] - force[a]) - force[ids])
        if score.max() <= FOLLOWED:
            score = np.minimum(np.hypot(dl[ids] - dl[a], force[ids] - force[a]), np.hypot(dl[b] - dl[ids], force[b] - force[ids]))
            if not any(peak < i < last for i in chosen) and np.any((ids > peak) & (ids < last)):
                score[ids <= peak] = -1.0
        score[np.isin(ids, list(chosen))] = -1.0
        chosen.add(int(ids[np.argmax(score)]))
    return sorted(chosen)


def save(mapdl, sets, folder: Path, index: int, *, kinds, shape: Shape, mirror=(), thickness=None,
         curve=None) -> str | None:
    """Read `sets` [(curve index, result set; None: the set in memory)] in /POST1 and write the case's file.
    `curve`: the case's (ΔL, F) points, which say what stays when the size limit drops frames.
    Returns its name, or None on any failure: the 3D view must never cost the results."""
    name = scene_name(index)
    path = Path(folder) / name
    try:
        path.unlink(missing_ok=True)  # never keep an older mesh's file
        if not sets:
            return None
        grid = mapdl.mesh.grid
        order = pictures.node_order(mapdl, grid)
        pp = mapdl.post_processing
        read = {"vonmises": pp.nodal_eqv_stress, "plastic": pp.nodal_plastic_eqv_strain}

        def moment(nset):
            if nset is not None:
                mapdl.set(nset=nset)
            u = np.asarray(pp.nodal_displacement("ALL"), float)[order]
            return u, {k: np.asarray(read[k](), float)[order] for k in VALUE_KINDS if k in kinds}

        write(path, np.asarray(grid.points, float), grid.cells_dict, sets, moment, kinds=kinds, shape=shape,
              mirror=mirror, thickness=thickness, curve=curve)
        return name
    except Exception:  # noqa: BLE001
        logging.exception("3D export of %s failed", name)
        return None


def write(path: Path, points: np.ndarray, cells: dict, moments, read, *, kinds, shape: Shape, mirror=(),
          thickness=None, curve=None, group=None) -> None:
    """`cells`: VTK cell type -> (n, corners) point numbers; `moments`: (curve index, key) in curve order;
    `read(key)` -> (u (n, 3), {kind: (n,)}), called only for the frames that fit into MAX_BYTES; `curve`, needed
    with more than one moment, says which those are; `group`: (n,) a number every point keeps, the body it is of."""
    cells = _linear(cells)
    all_points, source, sign, cells = _mirrored(points, cells, mirror)
    edges = np.empty((0, 2), int)
    if shape == "solid":
        tris = _skin(all_points, cells)
    else:
        tris, edges = _section(all_points, cells)
        if shape == "revolve":  # a segment on the axis spins to nothing
            tol = _tolerance(points)
            edges = edges[~np.all(np.abs(all_points[edges, 0]) <= tol, axis=1)]
    keep = np.unique(tris)
    new = np.full(len(all_points), -1)
    new[keep] = np.arange(len(keep))
    src, sgn = source[keep], sign[keep]

    data = {"v": 1, "shape": shape, "thickness": None if thickness is None else float(thickness),
            "n_points": int(len(keep)), "tris": _pack(new[tris], "<u4"), "edges": _pack(new[edges], "<u4"),
            "points": _pack(all_points[keep], "<f4"), "kinds": list(kinds),
            "max": {kind: -sys.float_info.max for kind in kinds}, "frames": [], **({} if group is None else {"group": _pack(np.asarray(group)[src], "<u4")})}  # max: its longest, for the size
    moments = list(moments)
    keys = dict(moments)
    fit = (MAX_BYTES - len(_json(data))) // _frame_bytes(len(keep), kinds, max(keys))
    for i in _bends([i for i, _ in moments], curve, int(fit)):
        u, values = read(keys[i])
        values = dict(values)
        if "deform" in kinds:
            values["deform"] = np.linalg.norm(u, axis=1)
        row = {"i": int(i), "u": _pack(u[src] * sgn, "<f4")}
        for kind in kinds:
            row[kind] = _pack(values[kind][src], "<f4")
        data["frames"].append(row)
        # the largest value of all frames on what is drawn: the whole section, or a solid's outer surface
        data["max"] = {kind: max(top, float(np.max(values[kind][src]))) for kind, top in data["max"].items()}
    path = Path(path)
    part = path.with_suffix(".part")
    try:
        part.write_text(_json(data), encoding="utf-8")
        part.replace(path)  # never a half-written file
    finally:
        part.unlink(missing_ok=True)


def _json(data: dict) -> str:
    return json.dumps(data, allow_nan=False, separators=(",", ":"))


def _frame_bytes(n: int, kinds, i: int) -> int:
    """Length of one frame in the file, comma included, from the point count alone."""
    def packed(size):  # base64 of `size` bytes
        return 4 * ((size + 2) // 3)

    empty = {"i": int(i), "u": "", **{kind: "" for kind in kinds}}
    return len(_json(empty)) + packed(12 * n) + len(kinds) * packed(4 * n) + 1


def _pack(values: np.ndarray, dtype: str) -> str:
    a = np.ascontiguousarray(values, dtype=dtype)
    if dtype == "<f4" and not np.all(np.isfinite(a)):
        raise ValueError("non-finite value in the results")
    return base64.b64encode(a.tobytes()).decode("ascii")


def _linear(cells: dict) -> dict[int, np.ndarray]:
    out: dict[int, np.ndarray] = {}
    for kind, ids in cells.items():
        kind = int(kind)
        if kind not in CORNERS:
            raise ValueError(f"unknown cell type: {kind}")
        ids = np.asarray(ids, int)[:, :CORNERS[kind]]
        if kind in (8, 11):  # pixel / voxel list their corners row by row
            ids = ids[:, [0, 1, 3, 2, 4, 5, 7, 6][:ids.shape[1]]]
        kind = {8: 9, 11: 12}.get(kind, AS_LINEAR.get(kind, kind))
        out[kind] = np.vstack([out[kind], ids]) if kind in out else ids
    return out


def _tolerance(points: np.ndarray) -> float:
    return 1e-6 * float(np.ptp(points, axis=0).max())


def _mirrored(points: np.ndarray, cells: dict, mirror):
    """The model mirrored about the origin planes in `mirror`; nodes on a plane are shared by both halves.
    Returns points, the model node each one copies, the sign of its displacement, and the cells."""
    tol = _tolerance(points)
    source = np.arange(len(points))
    sign = np.ones((len(points), 3))
    for axis in mirror:
        k = "xyz".index(axis)
        off = np.abs(points[:, k]) > tol
        twin = np.arange(len(points))
        twin[off] = len(points) + np.arange(off.sum())
        flip = np.ones(3)
        flip[k] = -1.0
        points = np.vstack([points, points[off] * flip])
        source = np.concatenate([source, source[off]])
        sign = np.vstack([sign, sign[off] * flip])
        cells = {kind: np.vstack([ids, twin[ids]]) for kind, ids in cells.items()}
    return points, source, sign, cells


def _ring(ids) -> list[int]:
    """A polygon's corners without repeats (ANSYS writes a triangle as a quad with a doubled node)."""
    return list(dict.fromkeys(int(i) for i in ids))


def _fan(polygons: list[list[int]]) -> np.ndarray:
    return np.array([(p[0], p[k], p[k + 1]) for p in polygons for k in range(1, len(p) - 1)], int).reshape(-1, 3)


def _section(points: np.ndarray, cells: dict):
    """Triangles (all counter-clockwise) and outline segments of a 2D section."""
    polygons, seen = [], {}
    for kind, ids in cells.items():
        if kind not in (5, 9):
            raise ValueError("3D cell in a section")
        for row in ids:
            p = _ring(row)
            if len(p) < 3:
                continue
            x, y = points[p, 0], points[p, 1]
            if np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y) < 0:  # mirrored elements run the other way
                p.reverse()
            polygons.append(p)
            for a, b in zip(p, p[1:] + p[:1]):
                key = (a, b) if a < b else (b, a)
                seen[key] = None if key in seen else (a, b)
    edges = np.array([e for e in seen.values() if e is not None], int).reshape(-1, 2)
    return _fan(polygons), edges


def _skin(points: np.ndarray, cells: dict) -> np.ndarray:
    """Outer surface triangles of a 3D body, facing out; a face two elements share is inside (also the faces
    on the mirror planes). Whole arrays at once: a refined flat specimen has over a million faces."""
    faces, middles = [], []
    for kind, ids in cells.items():
        if kind not in FACES:
            raise ValueError("2D cell in a solid body")
        middle = points[ids].mean(axis=1)
        for face in FACES[kind]:
            corners = face if len(face) == 4 else (*face, face[-1])  # a triangle: last corner twice
            faces.append(ids[:, corners])
            middles.append(middle)
    faces, middles = np.vstack(faces), np.vstack(middles)
    # the face's set of nodes, however its corners are ordered or doubled (degenerate elements)
    key = np.sort(faces, axis=1)
    key[:, 1:][key[:, 1:] == key[:, :-1]] = -1
    key.sort(axis=1)
    _, first, count = np.unique(key, axis=0, return_index=True, return_counts=True)
    outer = first[(count == 1) & ((key[first] >= 0).sum(axis=1) >= 3)]
    faces, middles = faces[outer], middles[outer]
    corners = points[faces]
    normal = np.cross(corners, np.roll(corners, -1, axis=1)).sum(axis=1)
    inward = np.einsum("ij,ij->i", normal, corners.mean(axis=1) - middles) < 0
    faces[inward] = faces[inward, ::-1]
    tris = np.vstack([faces[:, [0, 1, 2]], faces[:, [0, 2, 3]]])
    return tris[(tris != np.roll(tris, 1, axis=1)).all(axis=1)]  # the half of a triangle that is a line
