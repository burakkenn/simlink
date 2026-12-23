"""Forces and pressures on a part's faces, as forces on the nodes of its 6-node triangles."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np

AXES = {"X": 0, "Y": 1, "Z": 2}
# 7-point rule on a triangle (degree 5): area coordinates and weights
_A, _B = (6 + 15 ** 0.5) / 21, (6 - 15 ** 0.5) / 21
_GAUSS = [((1 / 3,) * 3, 9 / 40)] + [
    (tuple(1 - 2 * k if i == j else k for j in range(3)), (155 + s * 15 ** 0.5) / 1200)
    for k, s in ((_A, 1), (_B, -1)) for i in range(3)]


@dataclass(frozen=True)
class Load:
    face: int
    value: float
    unit: Literal["N", "MPa"]
    dir: Literal["n", "X", "Y", "Z"]  # n: square to the face, into the part; a pressure is always n
    sign: int = 1  # -1: the other way


def _shape(l1: float, l2: float, l3: float):
    """Values and derivatives (by l2, l3) of the six shape functions; midsides 12, 23, 31."""
    n = np.array([l1 * (2 * l1 - 1), l2 * (2 * l2 - 1), l3 * (2 * l3 - 1), 4 * l1 * l2, 4 * l2 * l3, 4 * l3 * l1])
    a, b, c = 4 * l1 - 1, 4 * l2 - 1, 4 * l3 - 1
    return n, np.array([-a, b, 0, 4 * (l1 - l2), 4 * l3, -4 * l3]), np.array([-a, 0, c, -4 * l2, 4 * l2, 4 * (l1 - l3)])


def _over(p: np.ndarray, vector: bool) -> np.ndarray:
    """∫ N dA of every node, (m, 6), or with the outward normal inside, (m, 6, 3). `p`: (m, 6, 3)."""
    out = 0.0
    for l, w in _GAUSS:
        n, du, dv = _shape(*l)
        cross = np.cross(np.einsum("i,mij->mj", du, p), np.einsum("i,mij->mj", dv, p)) * (w / 2)
        out = out + (np.einsum("i,mj->mij", n, cross) if vector else np.outer(np.linalg.norm(cross, axis=1), n))
    return out


def nodal_forces(xyz: np.ndarray, faces: dict[int, np.ndarray], loads: list[Load],
                 normals: dict[int, list[float] | None]) -> tuple[np.ndarray, float]:
    """(n, 3) forces, and the sum of the loads' sizes: |F| of a force, pressure × area of a pressure."""
    f, size = np.zeros((len(xyz), 3)), 0.0
    for q in loads:
        t = faces[q.face]
        if q.unit == "MPa":
            each = -q.sign * q.value * _over(xyz[t], True)
            size += q.value * float(_over(xyz[t], False).sum())
        else:
            way = -np.asarray(normals[q.face], float) if q.dir == "n" else np.eye(3)[AXES[q.dir]]
            share = _over(xyz[t], False)
            each = (share / share.sum())[:, :, None] * (q.sign * q.value * way)
            size += q.value
        np.add.at(f, t.ravel(), each.reshape(-1, 3))
    return f, size
