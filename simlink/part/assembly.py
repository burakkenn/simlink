"""A few parts in one file: which nodes they share, what holds them, and the results of each on its own."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from simlink.part import mesher

NAME = "parcalar.json"  # in the run folder: the results of every body on every mesh


@dataclass
class Own:
    """Every body with points of its own: where two are glued, each has its own stress."""
    node: np.ndarray  # (p,) the node a point lies on
    of: np.ndarray  # (p,) its body
    cells: np.ndarray  # (k, 10) the elements in these points


@dataclass
class Joined(mesher.Mesh):
    """A mesh whose bodies hang together only where they are glued."""
    own: Own | None = None
    touching: list = None  # (triangles of one side, of the other) of every pair that may part, each facing out of its body
    rims: dict = None  # body -> (r, 3) places on the edges of its joints


def own_of(mesh: mesher.Mesh) -> Own:
    if mesh.of is None:
        n = np.arange(len(mesh.xyz))
        return Own(n, np.ones(len(n), int), mesh.tets)
    n = len(mesh.xyz)
    keys, cells = np.unique(mesh.of[:, None].astype(np.int64) * n + mesh.tets, return_inverse=True)
    return Own(keys % n, keys // n, cells.reshape(mesh.tets.shape))


def _rim(tris: np.ndarray) -> np.ndarray:
    """The nodes on the edges that only one triangle has."""
    edges = np.sort(np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]]), axis=1)
    middle = np.concatenate([tris[:, 3], tris[:, 4], tris[:, 5]])
    _, first, count = np.unique(edges, axis=0, return_index=True, return_counts=True)
    one = first[count == 1]
    return np.unique(np.concatenate([edges[one].ravel(), middle[one]]))


def separate(mesh: mesher.Mesh, part: mesher.Part, loose: list) -> Joined:
    """Bodies share nodes in the file's mesh wherever they meet, also along a line. Here only glued surfaces keep that."""
    own, n = own_of(mesh), len(mesh.xyz)
    keys, free = own.of.astype(np.int64) * n + own.node, {tuple(p) for p in loose}

    def at(body: int, nodes: np.ndarray) -> np.ndarray:
        return np.searchsorted(keys, body * n + nodes)

    glue = [(at(a, np.unique(t)), at(b, np.unique(t))) for (a, b), t in mesh.seams.items() if (a, b) not in free]
    i, j = (np.concatenate([g[k] for g in glue]) if glue else np.empty(0, int) for k in (0, 1))
    _, new = connected_components(coo_matrix((np.ones(len(i)), (i, j)), shape=(len(keys),) * 2), directed=False)
    xyz = np.empty((new.max() + 1, 3))
    xyz[new] = mesh.xyz[own.node]
    tets = new[own.cells]
    faces = {k: new[at(part.face(k).body, t)] for k, t in mesh.faces.items()}
    rims = {b.id: [mesh.xyz[_rim(t)] for pair, t in mesh.seams.items() if b.id in pair] for b in part.bodies}
    touching = []
    for (a, b), t in mesh.seams.items():
        if (a, b) in free:
            sides = [new[at(k, mesher._outward(mesh.xyz, t, mesher._opposite(mesh.tets[mesh.of == k])))] for k in (a, b)]
            touching.append(tuple(sides))
    return Joined(xyz, tets, faces, mesh.of, mesh.seams, own=Own(new, own.of, own.cells), touching=touching,
                  rims={k: np.vstack(v) for k, v in rims.items() if v})


def floating(part: mesher.Part, fixed: list[int], loose: list) -> list[int]:
    """The bodies that no glued joint ties to a fixed face."""
    free, held = {tuple(p) for p in loose}, {part.face(i).body for i in fixed}
    ties = [(p.a, p.b) for p in part.pairs if (p.a, p.b) not in free]
    while True:
        more = {x for pair in ties if held & set(pair) for x in pair} - held
        if not more:
            return [b.id for b in part.bodies if b.id not in held]
        held |= more


def weakest(rows: list[dict], yields: list[float | None]) -> int:
    """The body nearest to its yield; without any yield the one with the highest stress."""
    known = [i for i, y in enumerate(yields) if y]
    return max(known, key=lambda i: rows[i]["s"] / yields[i]) if known else max(range(len(rows)), key=lambda i: rows[i]["s"])


def body_name(b: dict | mesher.Body) -> str:
    name, i = (b["name"], b["id"]) if isinstance(b, dict) else (b.name, b.id)
    return name or f"{i}. parça"


def groups(bodies: list[dict]) -> list[dict]:
    """Bodies of the same shape as one row: {"name", "ids"} (groupsOf in web/src/part/bodies.ts)."""
    out = []
    for b in bodies:
        if b["same"] != b["id"]:
            continue
        mine = [q for q in bodies if q["same"] == b["id"]]
        name = body_name(b)
        if len(mine) > 1:
            stems = {re.sub(r"[ _.:\-]*\(?\d+\)?$", "", q["name"]) for q in mine}
            name = stems.pop() or name if len(stems) == 1 else name
        out.append({"name": name, "ids": [q["id"] for q in mine]})
    return out


def write(folder: Path, levels: dict[int, list[dict]]) -> None:
    path = Path(folder) / NAME
    part = path.with_suffix(".part")
    part.write_text(json.dumps({"meshes": [levels[k] for k in sorted(levels)]}), encoding="utf-8")
    part.replace(path)


def read(folder: Path | str) -> list[list[dict]]:
    """The rows of every mesh, coarse to fine."""
    try:
        return json.loads((Path(folder) / NAME).read_text(encoding="utf-8"))["meshes"]
    except (OSError, ValueError, KeyError):
        return []
