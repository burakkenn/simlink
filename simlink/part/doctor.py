"""Parça doktoru: small changes of a solved part, each solved in ANSYS, so that the page can say which one makes it
stronger and where it can get lighter. doktor.json in the run folder, with a file for every change beside it.

A change is one or more keys of resize.py with new sizes. Faces that are fixed or loaded are never changed: something
else sits there."""
from __future__ import annotations

import base64
import json
import math
import os
import shutil
import time
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

import numpy as np

from simlink import runner
from simlink.part import mesher, verdict
from simlink.part.sketch import sketch, view_of
from simlink.part.template import Setup, balls_name
from simlink.templates.base import CaseError, ConvergenceError

NAME = "doktor.json"
MOST_ADD, MOST_TAKE = 6, 5
HELPS = 0.95  # of the stress before; less of a change could be the mesh
LIGHTER = 0.985  # of the volume before


def shape_name(i: int) -> str:
    return f"doktor_{i:03d}.json"


def scene_name(i: int) -> str:
    return f"doktor_{i:03d}_sahne.json"


def problem(setup: Setup) -> str | None:
    """Why it cannot be done; web/src/part/store.svelte.ts (doctorFits) asks the same."""
    if setup.materials or setup.sweep or not setup.material.sy:
        return "Parça doktoru tek parçalı dosyada, akma gerilmesi girilmiş bir malzemeyle ve ölçü aralığı kapalıyken çalışır."
    return None


@dataclass
class Change:
    """One size of the part. what: round | edge (a new rounding) | wall | extent | hole | shaft"""
    what: str
    keys: list[str]
    face: int  # where it is shown; of an edge: one of the faces beside it
    old: float  # mm: radius, diameter or how far the two faces are apart
    new: float
    put: float  # what the keys get
    axis: list[float] | None = None  # square to the faces of a wall or an extent, along everything round
    other: int | None = None  # the face across
    base: float = 0.0  # what the keys had


@dataclass
class Try:
    changes: list[Change]
    sizes: dict[str, float] = field(default_factory=dict)
    volume: float = 0.0
    s: float = 0.0
    u: float = 0.0
    say: dict = field(default_factory=dict)
    seconds: float = 0.0

    @property
    def keys(self) -> set[str]:
        return {k for c in self.changes for k in c.keys}


def nice(v: float) -> float:
    """Near `v`, as someone would write it."""
    if v <= 0:
        return 0.0
    ten = 10.0 ** math.floor(math.log10(v))
    step = ten * (0.5 if v / ten < 5 else 1)
    return round(max(step, round(v / step) * step), 6)


class Shape:
    """What the triangles of a part say about its faces."""

    def __init__(self, part: mesher.Part):
        self.part, self.p = part, np.asarray(part.points, float)[np.asarray(part.tris, int)]
        self.of = np.asarray(part.tri_face, int)
        self.cross = np.cross(self.p[:, 1] - self.p[:, 0], self.p[:, 2] - self.p[:, 0])
        self.eps = 1e-5 * part.diagonal

    def across(self, f: mesher.Face) -> tuple[float, int] | None:
        """How far a flat face is from the parallel one behind it, and which that is; None where there is no single one."""
        mine, n = self.p[self.of == f.id], np.array(f.normal)
        w = np.array([[1, 1, 1], [4, 1, 1], [1, 4, 1], [1, 1, 4]], float)
        at = np.einsum("ij,kjl->kil", w / w.sum(axis=1, keepdims=True), mine).reshape(-1, 3)[:200]
        hits: dict[int, int] = {}
        far: dict[int, float] = {}
        a, e1, e2 = self.p[:, 0], self.p[:, 1] - self.p[:, 0], self.p[:, 2] - self.p[:, 0]
        h = np.cross(-n, e2)
        det = np.einsum("ij,ij->i", e1, h)
        ok = np.abs(det) > 1e-12 * self.part.diagonal ** 2
        inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
        for q in at:
            s = q - n * self.eps - a
            x = np.einsum("ij,ij->i", s, h) * inv
            c = np.cross(s, e1)
            y, t = (c @ -n) * inv, np.einsum("ij,ij->i", e2, c) * inv
            t = np.where(ok & (x > -1e-9) & (y > -1e-9) & (x + y < 1 + 1e-9) & (t > 0), t, np.inf)
            i = int(t.argmin())
            if np.isfinite(t[i]):
                face = int(self.of[i])
                hits[face] = hits.get(face, 0) + 1
                far[face] = round(float(t[i]) + self.eps, 4)
        if not hits:
            return None
        best = max(hits, key=hits.get)
        g = self.part.face(best)
        if hits[best] < 0.5 * len(at) or g.normal is None or n @ np.array(g.normal) > -1 + 1e-6:
            return None
        return far[best], best

    def axis(self, face: int) -> np.ndarray:
        """Along a round face."""
        c = self.cross[self.of == face]
        return np.linalg.eigh(c.T @ c)[1][:, 0]  # also for a face of two triangles

    def corner(self, e: dict) -> tuple[mesher.Face, mesher.Face] | None:
        """The two flat faces of a sharp edge that points into the part (an inner corner); None: it is not one."""
        a, b = (self.part.face(int(k)) for k in e["key"][1:].split("-")[:2]) if e["key"].startswith("e") else (None, None)
        if a is None or b is None or a.normal is None or b.normal is None:
            return None
        p, q = np.array(e["ends"], float)
        long = max(np.linalg.norm(q - p), 1e-300)
        way = (q - p) / long
        near = self.p[self.of == b.id] - p
        along = near @ way  # on the edge itself: another one can lie further along the same line
        on = (np.linalg.norm(near - along[..., None] * way, axis=2) < 10 * self.eps) & (along > -10 * self.eps) & (along < long + 10 * self.eps)
        beside = near[on.sum(axis=1) == 2]
        return (a, b) if len(beside) and (beside @ np.array(a.normal)).max() > 10 * self.eps else None

    def distance(self, at: np.ndarray, faces) -> float:
        """From a place to the nearest corner or middle of the faces' triangles, near enough to put them in order."""
        p = self.p[np.isin(self.of, list(faces))]
        return float(np.linalg.norm(np.concatenate([p.reshape(-1, 3), p.mean(axis=1)]) - at, axis=1).min()) if len(p) else math.inf

    def nearest(self, at: np.ndarray) -> int:
        """The face a place on the surface lies on: the one whose plane is closest among the triangles around it."""
        n = self.cross / np.maximum(np.linalg.norm(self.cross, axis=1), 1e-300)[:, None]
        off = np.abs(np.einsum("ij,ij->i", at - self.p[:, 0], n))
        flat = at - (np.einsum("ij,ij->i", at - self.p[:, 0], n))[:, None] * n
        out = np.zeros(len(n))
        for k in range(3):  # how far outside of the triangle
            a, b = self.p[:, k], self.p[:, (k + 1) % 3]
            side = np.cross(b - a, n)
            side /= np.maximum(np.linalg.norm(side, axis=1), 1e-300)[:, None]
            out = np.maximum(out, np.einsum("ij,ij->i", flat - a, side))
        return int(self.of[int((off + out).argmin())])


def _alike(part: mesher.Part, f: mesher.Face) -> list[mesher.Face]:
    """As likeOf on the page."""
    return [g for g in part.faces if g.kind == f.kind and abs(g.dims[0] - f.dims[0]) < 1e-3 and abs(g.area - f.area) < 0.01 * f.area]


def ideas(part: mesher.Part, setup: Setup, edges: list[dict], hot: np.ndarray, keep=()) -> list[Change]:
    """The changes worth a solve, those that add material first. `keep`: kinds (Change.what) that stay as they are."""
    shape, had = Shape(part), setup.sizes
    taken = set(setup.fixed) | {q.face for q in setup.loads}
    add: list[tuple[float, Change]] = []
    take: list[tuple[float, Change]] = []
    walls: dict[int, float] = {}  # face -> thickness
    planes = {f.id: q for f in part.faces if f.kind == "plane" and (q := shape.across(f))}
    longest = max(part.size)

    def plane(f, t: float, other: int, keys: list[str], ids: list[int], what: str, by: float) -> None:
        by = nice(by)
        base = had.get(keys[0], 0.0)
        c = Change(what, keys, f.id, t, t, base, list(f.normal), other, base)
        n = len(keys)
        if what == "wall" or t <= 0.5 * longest:
            add.append((shape.distance(hot, ids), replace(c, new=t + n * by, put=base + by)))
        if t - n * by > 0.3 * t:
            take.append((-by * sum(part.face(i).area for i in ids), replace(c, new=t - n * by, put=base - by)))

    def short(i: int) -> float:
        return min(part.face(i).dims)

    for i, (t, o) in planes.items():
        if t < 0.501 * min(short(i), short(o)):
            walls[i], walls[o] = min(walls.get(i, t), t), min(walls.get(o, t), t)
    done: set[int] = set()
    for i, (t, o) in planes.items():
        f, free = part.face(i), [k for k in (i, o) if k not in taken and k not in done]
        if i in done or not free:
            continue
        if i in walls:
            if o in walls:
                done |= {i, o}
                f = min((part.face(k) for k in free), key=lambda g: (round(g.area, 3), g.id))  # the inner one: the outside stays
                plane(f, t, o if f.id == i else i, [f"f{f.id}"], [f.id], "wall", 0.25 * t)
        elif i not in taken:
            both = o not in taken and o not in walls and planes.get(o, (0, 0))[1] == i
            done |= {i, o} if both else {i}
            ids = [i, o] if both else [i]
            if both and had.get(f"f{i}", 0.0) != had.get(f"f{o}", 0.0):
                continue
            plane(f, t, o, [f"f{k}" for k in ids], ids, "extent", 0.12 * t / len(ids))
    seen: set[int] = set()
    for f in part.faces:
        if f.id in taken or f.id in seen or f.kind not in ("inner", "hole", "cylinder") or f.id >= 10_000:
            continue
        group = [g for g in _alike(part, f) if g.id not in taken and g.id < 10_000]
        seen |= {g.id for g in group}
        near = min(group, key=lambda g: shape.distance(hot, [g.id]))
        d, far = f.dims[0], shape.distance(hot, [g.id for g in group])
        what = {"inner": "round", "hole": "hole", "cylinder": "shaft"}[f.kind]
        c = Change(what, [f"f{g.id}" for g in group], near.id, d, d, d, shape.axis(near.id).tolist(), None, d)
        area = sum(g.area for g in group)
        for k in {"round": (1.6,), "hole": (0.75,), "shaft": (1.15, 0.85)}[what]:
            v = nice(k * d)
            if abs(v - d) < 1e-6 or (v > d) != (k > 1):
                continue
            (take if what == "shaft" and k < 1 else add).append((-area * abs(v - d) if what == "shaft" and k < 1 else far, replace(c, new=v, put=v)))
    for e in edges:  # sharp inner corners
        pair = None if e["key"] in had else shape.corner(e)
        if pair is None or {f.id for f in pair} & taken:
            continue
        (a, b), ends = pair, np.array(e["ends"], float)
        r = nice(min([0.5 * walls[k] for k in (a.id, b.id) if k in walls] + [0.05 * part.diagonal]))
        far = float(np.linalg.norm(np.linspace(ends[0], ends[1], 21) - hot, axis=1).min())
        add.append((far, Change("edge", [e["key"]], a.id, 0.0, r, r, ((ends[1] - ends[0]) / np.linalg.norm(ends[1] - ends[0])).tolist(), None, 0.0)))
    add, take = ([q for q in rows if q[1].what not in keep] for rows in (add, take))
    return [c for _, c in sorted(add, key=lambda q: q[0])[:MOST_ADD]] + [c for _, c in sorted(take, key=lambda q: q[0])[:MOST_TAKE]]


def together(singles: list[Try], before: Try) -> list[list[Change]]:
    """What is worth trying at once, from what each did alone."""
    good = sorted((q for q in singles if q.s < HELPS * before.s), key=lambda q: q.s)
    light = sorted((q for q in singles if q.volume < LIGHTER * before.volume),
                   key=lambda q: (max(q.s / before.s - 1, 0) + 0.005) / (1 - q.volume / before.volume))
    cheap = min(good, key=lambda q: max(q.volume - before.volume, 1e-3 * before.volume) / (before.s - q.s), default=None)
    out: list[list[Try]] = []

    def join(*rows):
        rows = [q for q in rows if q is not None]
        used: set[str] = set()
        for q in rows:
            if used & q.keys:
                return
            used |= q.keys
        if any(c.other is not None and f"f{c.other}" in used - set(c.keys) for q in rows for c in q.changes):
            return  # the face across moves too: the sizes would not be what is said
        if len(rows) > 1 and not any({id(a) for a in rows} == {id(b) for b in w} for w in out):
            out.append(rows)

    grow = [q for q in good if q.volume >= before.volume]
    join(next(iter(grow), None), next((q for q in grow[1:] if not q.keys & grow[0].keys), None))
    fit = [q for q in light if cheap is None or not q.keys & cheap.keys]
    join(cheap, next(iter(fit), None))
    join(cheap, *[q for k, q in enumerate(fit[:2]) if not k or not q.keys & fit[0].keys])
    return [[c for q in rows for c in q.changes] for rows in out]


def _pack(v: np.ndarray | None) -> str | None:
    return None if v is None else base64.b64encode(np.ascontiguousarray(v, dtype="<f4").tobytes()).decode("ascii")


def _spots(c: Change, old: mesher.Part, new: mesher.Part, solids: list[np.ndarray], made: dict[str, str]) -> list[list[float]]:
    """Where its label points; empty: at its face. A new rounding: on it. Otherwise places on the side of the slab that a moved face leaves or makes: there one sees how thick it is."""
    if c.what == "edge":
        ids = [int(i) for i, k in made.items() if k in c.keys]
        return np.round(np.asarray(new.points, float)[np.asarray(new.tris, int)[np.isin(new.tri_face, ids)]].mean(axis=1)[::7][:12], 4).tolist()
    if c.what not in ("wall", "extent") or not solids:
        return []
    n = np.array(c.axis)
    a, b = sorted(float(np.array(q.face(c.face).center) @ n) for q in (old, new))
    p = np.concatenate(solids).astype(float)
    cross, at, room = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), p.mean(axis=1), 1e-4 * old.diagonal
    size = np.linalg.norm(cross, axis=1)
    m = cross / np.maximum(size, 1e-300)[:, None]
    side = (np.abs(m @ n) < 1e-3) & (at @ n > a - room) & (at @ n < b + room)
    best = np.nonzero(side)[0][np.argsort(-size[side])]
    out = []
    for i in best:  # spread out, not twelve on one end
        if all(np.linalg.norm(at[i] - at[j]) > 0.08 * old.diagonal for j in out):
            out.append(i)
        if len(out) == 12:
            break
    return np.round(at[out] + m[out] * 2e-4 * old.diagonal, 4).tolist()


class Doctor:
    def __init__(self, folder: Path, work: Path, step: Path, part: mesher.Part, setup: Setup, row: dict, put, compare, make, as_json, tell, stop, keep=()):
        """`put(sizes, step)`: the part with other sizes (mesher.Bench.put); `compare`: mesher.Bench.compare;
        `make(step, part, setup, work, stop)`: its template; `row`: the result on screen."""
        self.folder, self.work, self.step, self.part, self.setup, self.row = Path(folder), Path(work), Path(step), part, setup, row
        self.put, self.compare, self.make, self.as_json, self.tell, self.stop = put, compare, make, as_json, tell, stop
        self.kept = sorted(set(keep))
        self.tries: list[Try] = []
        self.left_out = 0
        self.start = time.monotonic()
        o = row["outputs"]
        self.before = Try([], dict(setup.sizes), part.volume, o["s_watch"], o["u_max"], row.get("say") or {})
        self.work.mkdir(parents=True, exist_ok=True)

    def hot(self) -> np.ndarray:
        """Where the watched stress is highest."""
        try:
            return np.array(json.loads((self.folder / balls_name(1)).read_text(encoding="utf-8"))[-1][1:4], float)
        except (OSError, ValueError, IndexError, TypeError) as exc:
            raise CaseError("Bu çalışma eski bir sürümde çözülmüş. Parçayı bir kez daha çözüp yeniden dene.") from exc

    def run(self, m) -> None:
        self.tell("doctor 0 0")
        bad = problem(self.setup)
        if bad:
            raise CaseError(bad)
        hot = self.hot()
        more = self.put(dict(self.setup.sizes), self.work / "once.step")[1]
        self.weak = self._weak(hot, more["edges"])
        first = ideas(self.part, self.setup, more["edges"], hot, self.kept)
        if not first:
            raise CaseError("Bu parçada denenecek bir ölçü bulunamadı: serbest yüzeylerin hiçbiri buradan değiştirilemiyor.")
        for i, c in enumerate(first, 1):
            self.tell(f"doctor {i} {len(first)}")
            self._try(m, [c])
        both = together(self.tries, self.before)
        for i, changes in enumerate(both, len(first) + 1):
            self.tell(f"doctor {i} {len(first) + len(both)}")
            self._try(m, changes)

    def _weak(self, hot, edges) -> dict:
        shape = Shape(self.part)
        f = self.part.face(shape.nearest(hot))
        sharp = any(shape.corner(e) and float(np.linalg.norm(np.linspace(*np.array(e["ends"]), 41) - hot, axis=1).min()) < 0.02 * self.part.diagonal
                    for e in edges)
        t = shape.across(f) if f.kind == "plane" else None
        return {"face": asdict(f), "sharp": sharp, "wall": t[0] if t and t[0] < 0.5 * min(f.dims) else None}

    def _form(self, changes: list[Change], step: Path):
        """The part with these changes; one that does not fit is tried half as large."""
        for half in (1.0, 0.5):
            now = [replace(c, new=c.old + half * (c.new - c.old), put=c.base + half * (c.put - c.base)) for c in changes]
            if half < 1 and (len(changes) > 1 or changes[0].what == "edge" and now[0].new <= 0):
                return None
            sizes = {**self.setup.sizes, **{k: round(c.put, 6) for c in now for k in c.keys}}
            try:
                part, more = self.put(sizes, step)
            except mesher.PartError:
                continue
            if all(part.face(q) is not None for q in (*self.setup.fixed, *(q.face for q in self.setup.loads))):
                return now, sizes, part, more
        return None

    def _try(self, m, changes: list[Change]) -> None:
        i = len(self.tries) + 1
        step, t0 = self.work / f"try_{i:03d}.step", time.monotonic()
        self.stop()
        found = self._form(changes, step)
        if found is None:
            self.left_out += 1
            return
        changes, sizes, part, more = found
        setup = replace(self.setup, sizes=sizes)
        t = self.make(step, part, setup, self.work, self.stop)
        try:
            bad = t.validate({})
            if bad:
                raise CaseError(bad)
            res = runner._solve_case(t, m, {"E": setup.material.E, "nu": setup.material.nu})
            if res.status != "tamam":
                raise CaseError(res.message)
        except (CaseError, ConvergenceError):
            self.left_out += 1
            return
        o = res.outputs
        say = verdict.summary(o, [q["value"] for q in res.mesh if q["value"] is not None], setup.material.sy, 2 * part.volume / part.area)
        t.save_scene(m, {}, self.work, 1)
        os.replace(self.work / "case_001_scene.json", self.work / scene_name(i))
        self._keep_shape(i, changes, step, part, more)
        self.tries.append(Try(changes, sizes, part.volume, o["s_watch"], o["u_max"], say, time.monotonic() - t0))

    def _keep_shape(self, i: int, changes: list[Change], step: Path, part, more) -> None:
        look, u, v = view_of(changes, self.part)
        try:
            seen = self.compare(self.step, step, look, u, v)
        except mesher.PartError:
            seen = {}
        solids = [seen[k] for k in ("add", "gone") if k in seen]
        draw = sketch(changes, self.part, part, more["made"], self.hot(), seen, look, u, v) if seen.get("old") and seen.get("new") else None
        out = {"view": self.as_json(part), "add": _pack(seen.get("add")), "gone": _pack(seen.get("gone")), "draw": draw,
               "spots": [_spots(c, self.part, part, solids, more["made"]) for c in changes]}
        (self.work / shape_name(i)).write_text(json.dumps(out, allow_nan=False), encoding="utf-8")

    def keep(self, whole: bool) -> dict:
        """`whole`: False when it was stopped half way."""
        def row(q: Try) -> dict:
            return {"changes": [asdict(c) for c in q.changes], "sizes": q.sizes, "volume": q.volume, "s": q.s, "u": q.u,
                    **{k: q.say.get(k) for k in ("code", "factor", "settled", "edge_higher", "buckle")}}

        out = {"v": 1, "stamp": int(time.time()), "yield": self.setup.material.sy, "weak": self.weak, "before": row(self.before),
               "tries": [row(q) for q in self.tries], "left_out": self.left_out, "whole": whole, "keep": self.kept, "seconds": round(time.monotonic() - self.start)}
        names = [name(i) for i in range(1, len(self.tries) + 1) for name in (shape_name, scene_name)]
        for name in names:  # all of it is in the folder before anything of the time before goes
            shutil.move(self.work / name, self.folder / (name + ".part"))
        half = self.folder / (NAME + ".part")
        half.write_text(json.dumps(out, allow_nan=False), encoding="utf-8")
        for old in self.folder.glob("doktor_[0-9][0-9][0-9]*.json"):
            if old.name not in names:
                old.unlink()
        for name in (*names, NAME):
            os.replace(self.folder / (name + ".part"), self.folder / name)
        return head(out)


def head(d: dict) -> dict:
    return {"stamp": int(d["stamp"]), "n": len(d["tries"]), "s": float(d["before"]["s"])}


def read(folder: Path | str) -> dict | None:
    """What the status says of it; None: it was never made."""
    path = Path(folder) / NAME
    try:
        return head(json.loads(path.read_text(encoding="utf-8"))) if path.exists() else None
    except (OSError, ValueError, KeyError, TypeError):
        return None
