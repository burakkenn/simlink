"""Canlı dene: the solved part under 1000 N along X, Y and Z once; every other direction, size and stiffness is their
sum, made on the page (web/src/part/live.svelte.ts). canli.json in the run folder. A pin in a hole needs eight loads
instead of three (loads.py, Pin).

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
from simlink.part.loads import Pin, nodal_forces
from simlink.part.template import AWAY, PartTemplate, Setup, at_border, balls_name
from simlink.templates.base import CaseError

NAME = "canli.json"
N = 1000.0  # of every direction
WAYS, GAP = 2000, 0.046  # directions looked at on half a ball, and how far any other one can be from them (as a chord)


def problem(setup: Setup) -> str | None:
    """Why the part cannot be tried live; web/src/part/store.svelte.ts (liveFits) asks the same."""
    if setup.materials or setup.sweep or setup.weight or len(setup.loads) != 1 or setup.loads[0].unit != "N":
        return "Canlı dene tek parçalı dosyada, tek kuvvetle ve kendi ağırlığı kapalıyken çalışır."
    if setup.loads[0].play:
        return "Pim boşluğu varken Canlı dene çalışmaz: kuvvetle birlikte pimin yaslandığı yer de değişir."
    return None


def ball(n: int) -> np.ndarray:
    """(n, 3) directions spread over the upper half of a ball."""
    z = (np.arange(n) + 0.5) / n
    r, a = np.sqrt(1 - z ** 2), np.arange(n) * np.pi * (3 - 5 ** 0.5)
    return np.stack([r * np.cos(a), r * np.sin(a), z], 1)


def mises_rows(s: np.ndarray) -> np.ndarray:
    """(n, 6, k) B of stress components (k, n, 6): von Mises under the loads times c is |B c|."""
    x, y, z, xy, yz, xz = np.moveaxis(s, 2, 0)
    half, three = 0.5 ** 0.5, 3 ** 0.5
    return np.stack([half * (x - y), half * (y - z), half * (z - x), three * xy, three * yz, three * xz], 0).transpose(2, 0, 1)


def looks(pin: Pin | None) -> list[np.ndarray]:
    """What the loads are multiplied by in directions all over the ball, a hundred at a time. Without a pin the opposite direction has the same values."""
    d = ball(WAYS)
    d = d if pin is None else pin.shares(np.vstack([d, -d]))
    return np.array_split(d, max(1, len(d) // 100))


def pairs(k: int) -> tuple[np.ndarray, np.ndarray]:
    """Which numbers of a symmetric k × k matrix are kept, in order; web/src/part/live.ts has the same."""
    return (np.array([0, 1, 2, 0, 1, 0]), np.array([0, 1, 2, 1, 2, 2])) if k == 3 else np.triu_indices(k)


def highest(b: np.ndarray, pin: Pin | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Of values |B c(d)|, `b` (n, r, k): the points that are the highest one in some direction d (and some that nearly are),
    and their BᵀB. |B d| changes by no more than its largest singular value per step of d; the numbers of a pin that
    turn twice and four times as fast as the direction, by twice and four times that."""
    m = np.einsum("nki,nkj->nij", b, b)

    def size(q: slice) -> np.ndarray:
        return np.sqrt(np.maximum(np.linalg.eigvalsh(m[:, q, q])[:, -1], 0))

    steep = size(slice(0, 3))
    if pin is not None:
        steep = steep + size(slice(3, 4)) + 2 * size(slice(4, 6)) + 4 * size(slice(6, 8))
    i, j = pairs(b.shape[2])
    six = m[:, i, j]
    keep = np.zeros(len(b), bool)
    for d in looks(pin):
        v = np.sqrt(np.maximum(six @ (np.where(i == j, 1, 2) * d[:, i] * d[:, j]).T, 0))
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
    load = setup.loads[0]
    pin = None
    if load.pin and load.face in t.holes:
        tri = mesh.faces[load.face]
        pin = Pin.of(mesh.xyz[tri])
        forces = [np.zeros_like(mesh.xyz) for _ in range(8)]
        for f, each in zip(forces, pin.parts(mesh.xyz[tri], N), strict=True):
            np.add.at(f, tri.ravel(), each.reshape(-1, 3))
    else:
        forces = [nodal_forces(mesh.xyz, mesh.faces, [replace(load, value=N, dir=a, sign=1, way=None)], normals)[0] for a in "XYZ"]
    s, u = t.directions(m, mesh, forces)
    if not (np.isfinite(s).all() and np.isfinite(u).all()):
        raise CaseError("ANSYS sayı olmayan bir sonuç döndürdü; sonuç gösterilmiyor.")
    data = pack(mesh.xyz, mesh.tets[:, :4], np.unique(np.concatenate([mesh.faces[i].ravel() for i in setup.fixed])), s, u, part.diagonal, pin)
    half = folder / (NAME + ".part")
    half.write_text(json.dumps({"v": 1 if pin is None else 2, "level": level, "N": N, "E": setup.material.E, **data}, allow_nan=False), encoding="utf-8")
    os.replace(half, folder / NAME)
    return {"level": level}


def pack(xyz: np.ndarray, corners: np.ndarray, held: np.ndarray, s: np.ndarray, u: np.ndarray, diagonal: float, pin: Pin | None = None) -> dict:
    """The surface with its values as whole numbers of `s_step` and `u_step`, and the points where the highest ones are."""
    tris = scene3d._skin(xyz, {10: corners})
    skin, all_ = np.unique(tris), np.unique(corners)
    new = np.full(len(xyz), -1)
    new[skin] = np.arange(len(skin))
    off = np.full(len(xyz), np.inf)
    tree = cKDTree(xyz[held])
    off[all_] = tree.query(xyz[all_])[0]
    near = off[all_] <= AWAY * diagonal
    a, c, w = at_border(corners, xyz, off, AWAY * diagonal, lambda p: tree.query(p)[0])
    sure = off[a] >= AWAY * diagonal / 4  # one that starts right at the fixed face carries its false peak along
    a, c, w = a[sure], c[sure], w[sure]
    if near.all():  # as in PartTemplate.outputs: then everything is watched
        near[:] = False
    show = cKDTree(xyz[skin])  # one inside the part is pointed at from the surface

    def of(rows: np.ndarray, ids: np.ndarray) -> dict | None:
        if not len(ids):
            return None
        at, six = highest(rows, pin)
        return {"at": _pack(show.query(xyz[ids[at]])[1], "<u4"), "m": _pack(six, "<f4")}

    def whole(v: np.ndarray) -> tuple[str, float]:
        step = float(np.abs(v).max()) / 32767 or 1.0
        n = np.round(v / step)
        return _pack(np.where((n == 0) & (v != 0), np.sign(v), n), "<i2"), step  # 0 is only what is 0: the page knows a fixed point by it

    b, moves = mises_rows(s), np.union1d(skin, farthest(u, pin))
    border = b[a] + w[:, None, None] * (b[c] - b[a])
    (stress, s_step), (move, u_step) = whole(s[:, skin].transpose(0, 2, 1)), whole(u[:, skin])
    return {**({} if pin is None else {"pin": [pin.e1.tolist(), pin.e2.tolist(), pin.axis.tolist()]}), "n": len(skin), "points": _pack(xyz[skin], "<f4"), "tris": _pack(new[tris], "<u4"), "s": stress, "s_step": s_step, "u": move, "u_step": u_step,
            "watch": of(np.concatenate([b[all_[~near]], border]), np.concatenate([all_[~near], np.where(w < 0.5, a, c)])), "edge": of(b[all_[near]], all_[near]),
            "move": of(u.transpose(1, 2, 0)[moves], moves)}


def farthest(u: np.ndarray, pin: Pin | None = None) -> np.ndarray:
    """The nodes that move the most in some direction, also those between the corners of an element and inside the part."""
    return np.unique(np.concatenate([(np.tensordot(d, u, 1) ** 2).sum(-1).argmax(axis=1) for d in looks(pin)]))


def _pack(v: np.ndarray, kind: str) -> str:
    return base64.b64encode(np.ascontiguousarray(v, dtype=kind).tobytes()).decode("ascii")


def read(folder: Path | str) -> dict | None:
    """What the status says of it: the mesh it is of. None: it was never made."""
    path = Path(folder) / NAME
    try:
        return {"level": int(json.loads(path.read_text(encoding="utf-8"))["level"])} if path.exists() else None
    except (OSError, ValueError, KeyError, TypeError):
        return None
