"""Forces and pressures on a part's faces, as forces on the nodes of its 6-node triangles."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
from scipy.special import roots_jacobi, roots_legendre

AXES = {"X": 0, "Y": 1, "Z": 2}
G = 9.80665  # m/s²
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
    dir: Literal["n", "X", "Y", "Z", "v"]  # n: square to the face, into the part; a pressure is always n; v: along `way`
    sign: int = 1  # -1: the other way
    way: list[float] | None = None  # in the file's axes, of any length
    pin: bool = True  # a force across a hole is that of a pin; False: spread evenly, as in runs from before that


def way_of(dir: str, way, normal) -> np.ndarray:
    """The unit vector of a force's direction."""
    v = -np.asarray(normal, float) if dir == "n" else np.asarray(way, float) if dir == "v" else np.eye(3)[AXES[dir]]
    return v / np.linalg.norm(v) if dir == "v" else v


@dataclass(frozen=True)
class Weight:
    """The part's own weight, along an axis of the file."""
    dir: Literal["X", "Y", "Z"] = "Z"
    sign: int = -1


def weight_of(volume: float, rho: float) -> float:
    """N, from mm³ and g/cm³."""
    return volume * rho * 1e-6 * G


def weight_forces(xyz: np.ndarray, tets: np.ndarray, rho: float, w: Weight) -> tuple[np.ndarray, float]:
    """(n, 3) forces of the weight on the nodes of 10-node tetrahedra (SOLID187 order), and its size."""
    t, wj = roots_jacobi(3, 2, 0)  # a product rule on the tetrahedron, exact to degree 5: also right for curved ones
    s, ws = roots_jacobi(3, 1, 0)
    r, wr = roots_legendre(3)
    p, share = xyz[tets], np.zeros(tets.shape)
    pairs = ((0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3))
    d = np.array([[-1, -1, -1], [1, 0, 0], [0, 1, 0], [0, 0, 1]], float)  # of the four corner coordinates
    for i in range(3):
        for j in range(3):
            for k in range(3):
                a = (1 + t[i]) / 2
                b = (1 + s[j]) / 2 * (1 - a)
                c = (1 + r[k]) / 2 * (1 - a - b)
                l = np.array([1 - a - b - c, a, b, c])
                n = np.array([*(l * (2 * l - 1)), *(4 * l[x] * l[y] for x, y in pairs)])
                dn = np.array([*((4 * l - 1)[:, None] * d), *(4 * (l[x] * d[y] + l[y] * d[x]) for x, y in pairs)])
                det = np.abs(np.linalg.det(np.einsum("ni,mnj->mij", dn, p)))
                share += np.outer(det * (wj[i] / 8 * ws[j] / 4 * wr[k] / 2), n)
    f = np.zeros((len(xyz), 3))
    np.add.at(f[:, AXES[w.dir]], tets.ravel(), w.sign * weight_of(share.ravel(), rho))
    return f, weight_of(float(share.sum()), rho)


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


@dataclass(frozen=True)
class Pin:
    """A pin in a round hole. Pushed across, it presses on the half it leans on with p0 cos(angle), p0 = 4 F / area; along the
    hole its force is spread evenly. validation/random/pin_contact.py has it against a real pin in contact.

    That pressure is no sum of three directions, but it is one of a few that do not depend on the direction (`parts`), each
    times a number that does (`shares`): cos⁺ = cos/2 + 1/π + 2/π (cos 2ψ / 3 − cos 4ψ / 15 + …), cut after 4ψ."""
    e1: np.ndarray
    e2: np.ndarray
    axis: np.ndarray

    @classmethod
    def of(cls, p: np.ndarray) -> Pin:
        """`p`: (m, 6, 3), the triangles of the hole."""
        square = 0.0
        for l, w in _GAUSS:
            cross, size = _cross(p, l)
            square = square + np.einsum("mi,mj->ij", cross / size[:, None], cross) * w
        axis = np.linalg.eigh(square)[1][:, 0]
        axis = axis * np.sign(axis[np.abs(axis).argmax()])
        e1 = np.cross(axis, np.eye(3)[np.abs(axis).argmin()])
        e1 /= np.linalg.norm(e1)
        return cls(e1, np.cross(axis, e1), axis)

    def forces(self, p: np.ndarray, force: np.ndarray) -> np.ndarray:
        """(m, 6, 3) of `force`, N."""
        across = force - (force @ self.axis) * self.axis
        share = _over(p, False)
        return _level(share, _press(p, lambda n: np.maximum(n @ across, 0) * 4 / share.sum()), force)

    def parts(self, p: np.ndarray, size: float) -> list[np.ndarray]:
        share, zero = _over(p, False), np.zeros(3)
        p0 = 4 * size / share.sum()

        def turned(k: int, part: str, times: float) -> np.ndarray:
            return _level(share, _press(p, lambda n: p0 * times * getattr((n @ self.e1 + 1j * (n @ self.e2)) ** k, part)), zero)

        pushed = [_level(share, _press(p, lambda n, e=e: p0 / 2 * (n @ e)), size * e) for e in (self.e1, self.e2)]
        return [*pushed, _level(share, 0.0 * _over(p, True), size * self.axis), turned(0, "real", 1 / np.pi),
                turned(2, "real", 2 / (3 * np.pi)), turned(2, "imag", 2 / (3 * np.pi)), turned(4, "real", -2 / (15 * np.pi)), turned(4, "imag", -2 / (15 * np.pi))]

    def shares(self, d: np.ndarray) -> np.ndarray:
        """(k, 8) of the directions (k, 3); web/src/part/live.ts has the same."""
        x, y = d @ self.e1, d @ self.e2
        s = np.hypot(x, y)
        turn = (x + 1j * y) / np.where(s > 0, s, 1)
        return np.stack([x, y, d @ self.axis, s, s * (turn ** 2).real, s * (turn ** 2).imag, s * (turn ** 4).real, s * (turn ** 4).imag], 1)


def _cross(p: np.ndarray, l) -> tuple[np.ndarray, np.ndarray]:
    _, du, dv = _shape(*l)
    cross = np.cross(np.einsum("i,mij->mj", du, p), np.einsum("i,mij->mj", dv, p)) / 2
    return cross, np.linalg.norm(cross, axis=1)


def _press(p: np.ndarray, pressure) -> np.ndarray:
    """(m, 6, 3) of a pressure on the material; `pressure`: of its directions (m, 3) into the material."""
    out = 0.0
    for l, w in _GAUSS:
        cross, size = _cross(p, l)
        into = -cross / size[:, None]
        out = out + np.einsum("m,i,mj->mij", w * size * pressure(into), _shape(*l)[0], into)
    return out


def _level(share: np.ndarray, each: np.ndarray, force: np.ndarray) -> np.ndarray:
    """`each` with what it lacks of `force` spread evenly: next to nothing, unless something cuts into the hole."""
    return each + (share / share.sum())[:, :, None] * (force - each.sum(axis=(0, 1)))


def nodal_forces(xyz: np.ndarray, faces: dict[int, np.ndarray], loads: list[Load],
                 normals: dict[int, list[float] | None], holes: frozenset[int] = frozenset()) -> tuple[np.ndarray, float]:
    """(n, 3) forces, and the sum of the loads' sizes: |F| of a force, pressure × area of a pressure. `holes`: the round holes among the faces."""
    f, size = np.zeros((len(xyz), 3)), 0.0
    for q in loads:
        t = faces[q.face]
        if q.unit == "MPa":
            each = -q.sign * q.value * _over(xyz[t], True)
            size += q.value * float(_over(xyz[t], False).sum())
        else:
            force = q.sign * q.value * way_of(q.dir, q.way, normals[q.face])
            each = Pin.of(xyz[t]).forces(xyz[t], force) if q.pin and q.face in holes else _level(_over(xyz[t], False), np.zeros((*t.shape, 3)), force)
            size += q.value
        np.add.at(f, t.ravel(), each.reshape(-1, 3))
    return f, size
