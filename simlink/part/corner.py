"""Inner corners without a rounding. The stress there grows with every finer mesh, and it is read too low on a mesh that is fine somewhere else."""
from __future__ import annotations

import numpy as np

TURN = 30.0  # degrees between the two sides; less is a rounding cut into flat pieces
HIDDEN = 4.0  # times the stress beside the corner: what a 0.2 mm rounding came to at steps of 1 to 8 mm (validation/random/corner2d.py)


def inner(part) -> dict[tuple[int, int], bool]:
    """Two faces of one body that meet in a sharp corner pointing into it -> whether both are flat."""
    p, tris, of = np.asarray(part.points, float), np.asarray(part.tris, int), np.asarray(part.tri_face, int)
    same = np.unique(np.round(p / (1e-6 * part.diagonal)).astype(np.int64), axis=0, return_inverse=True)[1].reshape(-1)  # every face has its own points
    t, n = same[tris], np.cross(p[tris[:, 1]] - p[tris[:, 0]], p[tris[:, 2]] - p[tris[:, 0]])
    n = n / np.maximum(np.linalg.norm(n, axis=1), 1e-300)[:, None]
    face = {f.id: f for f in part.faces}
    sides: dict[tuple[int, int], list[tuple[int, int]]] = {}  # edge -> (triangle, its corner across from the edge)
    for k in range(3):
        a, b = t[:, k], t[:, (k + 1) % 3]
        for i, e in enumerate(zip(np.minimum(a, b).tolist(), np.maximum(a, b).tolist())):
            sides.setdefault(e, []).append((i, (k + 2) % 3))
    out: dict[tuple[int, int], bool] = {}
    for (a, _), two in sides.items():
        for x, (i, _) in enumerate(two):
            for j, across in two[x + 1:]:
                f, g = face.get(int(of[i])), face.get(int(of[j]))
                if f is None or g is None or f.id == g.id or f.body != g.body or n[i] @ n[j] > np.cos(np.radians(TURN)):
                    continue
                on = p[tris[i][t[i] == a][0]]
                if (p[tris[j, across]] - on) @ n[i] > 1e-5 * part.diagonal:  # the other face rises in front of this one
                    pair = (min(f.id, g.id), max(f.id, g.id))
                    out[pair] = f.normal is not None and g.normal is not None
    return out


def nodes(mesh, pair: tuple[int, int]) -> np.ndarray:
    a, b = (mesh.faces.get(i) for i in pair)
    return np.zeros(0, int) if a is None or b is None else np.intersect1d(a, b)
