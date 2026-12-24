"""Canlı dene: the solved part under 1000 N along X, Y and Z once; every other direction, size and stiffness is their
sum, made on the page (web/src/part/live.svelte.ts). canli.json in the run folder.

A sum of the averaged components is what ANSYS itself would average, so von Mises comes from the summed components."""
from __future__ import annotations

import base64
import json
import os
from dataclasses import replace
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from simlink import scene3d
from simlink.part.loads import nodal_forces
from simlink.part.template import AWAY, PartTemplate, Setup, balls_name
from simlink.templates.base import CaseError

NAME = "canli.json"
N = 1000.0  # of every direction
WAYS, GAP = 2000, 0.046  # directions looked at on half a ball, and how far any other one can be from them (as a chord)


def problem(setup: Setup) -> str | None:
    """Why the part cannot be tried live; web/src/part/store.svelte.ts (liveFits) asks the same."""
    if setup.materials or setup.sweep or setup.weight or len(setup.loads) != 1 or setup.loads[0].unit != "N":
        return "Canlı dene tek parçalı dosyada, tek kuvvetle ve kendi ağırlığı kapalıyken çalışır."
    return None


def ball(n: int) -> np.ndarray:
    """(n, 3) directions spread over the upper half of a ball."""
    z = (np.arange(n) + 0.5) / n
    r, a = np.sqrt(1 - z ** 2), np.arange(n) * np.pi * (3 - 5 ** 0.5)
    return np.stack([r * np.cos(a), r * np.sin(a), z], 1)


def mises_rows(s: np.ndarray) -> np.ndarray:
    """(n, 6, 3) B of stress components (3, n, 6): von Mises under the direction d is |B d|."""
    x, y, z, xy, yz, xz = np.moveaxis(s, 2, 0)
    half, three = 0.5 ** 0.5, 3 ** 0.5
    return np.stack([half * (x - y), half * (y - z), half * (z - x), three * xy, three * yz, three * xz], 0).transpose(2, 0, 1)


def highest(b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Of values |B d|, `b` (n, k, 3): the points that are the highest one in some direction (and some that nearly are),
    and their BᵀB as xx, yy, zz, xy, yz, xz. |B d| changes by no more than its largest singular value per step of d."""
    m = np.einsum("nki,nkj->nij", b, b)
    steep = np.sqrt(np.maximum(np.linalg.eigvalsh(m)[:, 2], 0))
    six = np.stack([m[:, 0, 0], m[:, 1, 1], m[:, 2, 2], m[:, 0, 1], m[:, 1, 2], m[:, 0, 2]], 1)
    keep = np.zeros(len(b), bool)
    for d in np.array_split(ball(WAYS), max(1, WAYS // 100)):
        x, y, z = d.T
        v = np.sqrt(np.maximum(six @ np.stack([x * x, y * y, z * z, 2 * x * y, 2 * y * z, 2 * x * z]), 0))
        top = v.argmax(axis=0)
        need = v[top, np.arange(len(d))] - GAP * steep[top]
        keep |= (v + GAP * steep[:, None] >= need).any(axis=1)
    at = np.nonzero(keep)[0]
    return at, six[at]


def solve(t: PartTemplate, m, folder: Path, level: int, tell=lambda stage: None) -> dict:
    """`level`: the mesh of the result on screen."""
    folder, setup, part = Path(folder), t.setup, t.part
    bad = problem(setup) or t.validate({})
    if bad:
        raise CaseError(bad)
    tell("ways")
    try:
        t._balls = [tuple(b) for b in json.loads((folder / balls_name(1)).read_text(encoding="utf-8"))]
    except (OSError, ValueError):
        t._balls = []
    for k in range(level):  # a run of before these were kept: found again, as they were the first time
        if not any(b[0] == k + 1 for b in t._balls):
            t.solve(m, {}, k)
    mesh, normals = t._mesh(level), {f.id: f.normal for f in part.faces}
    forces = [nodal_forces(mesh.xyz, mesh.faces, [replace(setup.loads[0], value=N, dir=a, sign=1, way=None)], normals)[0] for a in "XYZ"]
    s, u = t.directions(m, mesh, forces)
    if not (np.isfinite(s).all() and np.isfinite(u).all()):
        raise CaseError("ANSYS sayı olmayan bir sonuç döndürdü; sonuç gösterilmiyor.")
    data = pack(mesh.xyz, mesh.tets[:, :4], np.unique(np.concatenate([mesh.faces[i].ravel() for i in setup.fixed])), s, u, part.diagonal)
    half = folder / (NAME + ".part")
    half.write_text(json.dumps({"v": 1, "level": level, "N": N, "E": setup.material.E, **data}, allow_nan=False), encoding="utf-8")
    os.replace(half, folder / NAME)
    return {"level": level}


def pack(xyz: np.ndarray, corners: np.ndarray, held: np.ndarray, s: np.ndarray, u: np.ndarray, diagonal: float) -> dict:
    """The surface with its values as whole numbers of `s_step` and `u_step`, and the points where the highest ones are."""
    tris = scene3d._skin(xyz, {10: corners})
    skin, all_ = np.unique(tris), np.unique(corners)
    new = np.full(len(xyz), -1)
    new[skin] = np.arange(len(skin))
    near = cKDTree(xyz[held]).query(xyz[all_])[0] <= AWAY * diagonal
    if near.all():  # as in PartTemplate.outputs: then everything is watched
        near[:] = False
    show = cKDTree(xyz[skin])  # one inside the part is pointed at from the surface

    def of(rows: np.ndarray, ids: np.ndarray) -> dict | None:
        if not len(ids):
            return None
        at, six = highest(rows[ids])
        return {"at": _pack(show.query(xyz[ids[at]])[1], "<u4"), "m": _pack(six, "<f4")}

    def whole(v: np.ndarray) -> tuple[str, float]:
        step = float(np.abs(v).max()) / 32767 or 1.0
        return _pack(np.round(v / step), "<i2"), step

    b = mises_rows(s)
    (stress, s_step), (move, u_step) = whole(s[:, skin].transpose(0, 2, 1)), whole(u[:, skin])
    return {"n": len(skin), "points": _pack(xyz[skin], "<f4"), "tris": _pack(new[tris], "<u4"), "s": stress, "s_step": s_step, "u": move, "u_step": u_step,
            "watch": of(b, all_[~near]), "edge": of(b, all_[near]), "move": of(u.transpose(1, 2, 0), np.union1d(skin, farthest(u)))}


def farthest(u: np.ndarray) -> np.ndarray:
    """The nodes that move the most in some direction, also those between the corners of an element and inside the part."""
    return np.unique(np.concatenate([(np.tensordot(d, u, 1) ** 2).sum(-1).argmax(axis=1) for d in np.array_split(ball(WAYS), WAYS // 50)]))


def _pack(v: np.ndarray, kind: str) -> str:
    return base64.b64encode(np.ascontiguousarray(v, dtype=kind).tobytes()).decode("ascii")


def read(folder: Path | str) -> dict | None:
    """What the status says of it: the mesh it is of. None: it was never made."""
    path = Path(folder) / NAME
    try:
        return {"level": int(json.loads(path.read_text(encoding="utf-8"))["level"])} if path.exists() else None
    except (OSError, ValueError, KeyError, TypeError):
        return None
