"""Other sizes for a STEP part, inside the Gmsh process (mesher.py): hole and shaft diameters, roundings, flat faces moved.

The file itself never changes: every size asked for is put on the part of the file again, always in the same order
(roundings that are in the way off, faces moved, holes, roundings on), so the order they were chosen in does not matter.
A key is "f7" (face 7 of the file: a diameter, a radius or how far a flat face moves out) or "e2-5-0" (the first edge
between faces 2 and 5: the radius of a new rounding). Faces keep the numbers they have in the file."""
from __future__ import annotations

import time
from dataclasses import dataclass, replace

import numpy as np

NEW_ROUND, NEW_CORNER = 10_000, 20_000  # numbers of faces the file does not have
NO_FIT = "Bu ölçü parçaya sığmıyor."
ROUND_ENDS = "Bu deliğin ağzı ya da dibi düz değil, çapı buradan değiştirilemiyor."
ODD_ROUND = "Bu yuvarlatma iki düz yüzeyin arasında değil, buradan değiştirilemiyor."
SLANTED = "Bu yüzeyin yanındaki yüzeyler ona dik değil, buradan kaydırılamıyor."
LEAST = 1e-6  # mm; a smaller change is none
ODD_FACE = "Bu yüzeyin ölçüsü buradan değiştirilemiyor."


class NoFit(ValueError):
    """Why a size cannot be had, in plain words."""


@dataclass
class Skin:
    """The surface a face lies on."""
    type: str
    at: np.ndarray  # a point of a plane or an axis
    dir: np.ndarray  # normal or axis
    r: float
    center: np.ndarray  # middle of the face
    out: np.ndarray | float | None = None  # where the outside is: a plane's outward normal; 1 on a shaft, -1 in a hole
    rest: tuple = ()  # what else tells free-form ones apart


def _unit(v):
    return np.asarray(v, float) / np.linalg.norm(v)


def surface(gmsh, t: int) -> tuple[str, np.ndarray, np.ndarray, float]:
    """Type, a point, normal or axis, radius. Moving and cutting leave planes and cylinders written as free-form
    surfaces, so one that has no name is measured."""
    m = gmsh.model
    what = m.getType(2, t)
    if what == "Cylinder":
        r = np.array(m.getEntityProperties(2, t)[1], float)
        return what, r[:3], _unit(r[3:6]), float(r[6])
    low, high = m.getParametrizationBounds(2, t)
    if what == "Plane":
        uv = [(a + b) / 2 for a, b in zip(low, high)]
        return what, np.array(m.getValue(2, t, uv)), _unit(m.getNormal(t, uv)), 0.0
    if what in ("Sphere", "Torus", "Cone"):
        return what, np.zeros(3), np.zeros(3), 0.0
    uv = np.array([(u, v) for u in np.linspace(low[0], high[0], 7) for v in np.linspace(low[1], high[1], 7)]).ravel()
    p, n = (np.array(q).reshape(-1, 3) for q in (m.getValue(2, t, uv), m.getNormal(t, uv)))
    size = np.linalg.norm(np.ptp(p, axis=0))
    if np.abs(n - n[0]).max() < 1e-6 and np.abs((p - p[0]) @ n[0]).max() < 1e-6 * size:
        return "Plane", p[0], _unit(n[0]), 0.0
    axis = np.linalg.svd(n)[2][2]
    if np.abs(n @ axis).max() < 1e-6:
        e = np.linalg.svd(axis[None])[2][1:]  # across the axis every point is one radius along its normal from the middle
        q, k = p @ e.T, n @ e.T
        a = np.column_stack([np.tile(np.eye(2), (len(q), 1)), k.ravel()])
        (x, y, r), *_ = np.linalg.lstsq(a, q.ravel(), rcond=None)
        if np.abs(a @ (x, y, r) - q.ravel()).max() < 1e-5 * size:
            return "Cylinder", x * e[0] + y * e[1], axis, abs(float(r))
    return what, np.zeros(3), np.zeros(3), 0.0


def straight(gmsh, e: int) -> bool:
    m = gmsh.model
    if m.getType(1, e) == "Line":
        return True
    (a,), (b,) = m.getParametrizationBounds(1, e)
    p = np.array(m.getValue(1, e, np.linspace(a, b, 7))).reshape(-1, 3)
    d = p - p[0]
    long = np.linalg.norm(d[-1])
    return bool(long > 0 and np.linalg.norm(np.cross(d, d[-1] / long), axis=1).max() < 1e-6 * long)


class Shape:
    def __init__(self, gmsh, step: str, faces: list[dict]):
        """`faces`: of the part in the file, as mesher.Face."""
        self.g, self.occ, self.model, self.step = gmsh, gmsh.model.occ, gmsh.model, step
        self.file = {f["id"]: f for f in faces}
        self.load()
        self.eps = 1e-5 * self.long
        way = self.facing()
        self.skins0 = {i: self.skin(f["tags"][0], way.get(f["tags"][0])) for i, f in self.file.items()}
        for i, f in self.file.items():
            if not self.skins0[i].rest:
                self.skins0[i].center = np.array(f["center"])
        self.skins = dict(self.skins0)
        self.edges0 = {}
        for (a, b), lines in self.lines(self.owners()).items():
            for k, line in enumerate(lines):
                self.edges0[f"e{a}-{b}-{k}"] = {**line, "pair": (a, b)}
        own = self.owners()
        self.apart = set()  # pieces of one surface that touch in the file and yet are two faces there: they stay two
        for _, e in self.model.getEntities(1):
            f = sorted({own[t] for t in self.around(e) if t in own})
            if len(f) == 2 and self.same(self.skins0[f[0]], self.skins0[f[1]]):
                self.apart.add(tuple(f))
        self.corners0 = []  # the corners of the file: place, flat faces that meet there
        for _, v in self.model.getEntities(0):
            f = {own.get(t) for e in self.model.getAdjacencies(0, v)[0] for t in self.around(e)} - {None}
            self.corners0.append((np.array(self.model.getValue(0, v, [])), sorted(i for i in f if self.skins[i].type == "Plane")))

    # ------------------------------------------------------------ the model as it is now
    def load(self) -> None:
        self.g.clear()
        self.occ.importShapes(self.step)
        self.occ.synchronize()
        self.volume = self.model.getEntities(3)[0][1]
        box = np.array(self.occ.getBoundingBox(3, self.volume))
        self.long = float(np.linalg.norm(box[3:] - box[:3]))

    def tags(self) -> list[int]:
        return sorted(self.facing())

    def facing(self) -> dict[int, int]:
        """The faces of the part -> 1 or -1, whether they look the way of their surface; a loose surface in the file is none of them."""
        return {abs(f): 1 if f > 0 else -1 for _, f in self.model.getBoundary([(3, self.model.getEntities(3)[0][1])], oriented=True)}

    def skin(self, t: int, way: int | None = None) -> Skin:
        what, at, d, r = surface(self.g, t)
        middle, out = np.array(self.occ.getCenterOfMass(2, t)), None
        if way and what in ("Plane", "Cylinder"):
            low, high = self.model.getParametrizationBounds(2, t)
            uv = [(a + b) / 2 for a, b in zip(low, high)]
            out = way * np.array(self.model.getNormal(t, uv))
            if what == "Cylinder":
                p = np.array(self.model.getValue(2, t, uv)) - at
                out = float(np.sign(out @ (p - p @ d * d)))
        return Skin(what, at, d, r, middle, out, () if what in ("Plane", "Cylinder") else (self.occ.getMass(2, t),))

    def same(self, a: Skin, b: Skin) -> bool:
        if a.type != b.type:
            return False
        if a.out is not None and b.out is not None and np.dot(a.out, b.out) <= 0:
            return False  # what was a pocket is a boss now
        if a.type == "Plane":
            return np.linalg.norm(np.cross(a.dir, b.dir)) < 1e-6 and abs((a.at - b.at) @ a.dir) < self.eps
        if a.type == "Cylinder":
            return (abs(a.r - b.r) < self.eps and np.linalg.norm(np.cross(a.dir, b.dir)) < 1e-6
                    and np.linalg.norm(np.cross(a.at - b.at, a.dir)) < self.eps)
        return np.linalg.norm(a.center - b.center) < 20 * self.eps and abs(a.rest[0] - b.rest[0]) < 1e-4 * (a.rest[0] + self.eps)

    def owners(self) -> dict[int, int]:
        """CAD face -> its number in the file, for those that lie on a surface of the file's."""
        out = {}
        for t, way in sorted(self.facing().items()):
            s = self.skin(t, way)
            who = [i for i, q in self.skins.items() if q is not None and self.same(s, q)]
            if who:
                out[t] = min(who, key=lambda i: np.linalg.norm(self.skins[i].center - s.center))
        return out

    def two(self):
        """Says of two CAD faces whether they are two faces of the file's although they lie on one surface."""
        own = self.owners() if self.apart else {}
        return lambda a, b: tuple(sorted((own.get(a, 0), own.get(b, 0)))) in self.apart

    def sides(self, t: int) -> list[int]:
        """The edges of a face."""
        return [int(e) for e in self.model.getAdjacencies(2, t)[1]]

    def around(self, e: int) -> list[int]:
        return [int(f) for f in self.model.getAdjacencies(1, e)[0]]

    def ends(self, e: int) -> np.ndarray | None:
        p = self.model.getBoundary([(1, e)], oriented=False)
        return np.array([self.model.getValue(0, k, []) for _, k in p]) if len(p) == 2 else None

    def lines(self, own: dict[int, int]) -> dict[tuple[int, int], list[dict]]:
        """The straight edges where two flat faces meet at an angle; pieces that follow each other are one."""
        out: dict = {}
        for _, e in self.model.getEntities(1):
            f = self.around(e)
            if len(f) != 2 or any(own.get(t) is None or self.skins[own[t]].type != "Plane" for t in f) or not straight(self.g, e):
                continue
            a, b = sorted(own[t] for t in f)
            p = self.ends(e)
            if a == b or p is None or np.linalg.norm(np.cross(self.skins[a].dir, self.skins[b].dir)) < 0.05:
                continue
            out.setdefault((a, b), []).append({"tags": [e], "ends": p})
        for pair, pieces in out.items():
            whole: list[dict] = []
            for q in pieces:
                while (at := next((w for w in whole if min(np.linalg.norm(x - y) for x in w["ends"] for y in q["ends"]) < self.eps), None)) is not None:
                    whole.remove(at)  # one pair of planes has one line: what touches is in a row
                    p = np.vstack([at["ends"], q["ends"]])
                    d = p @ _unit(p[1] - p[0])
                    q = {"tags": at["tags"] + q["tags"], "ends": p[[int(d.argmin()), int(d.argmax())]]}
                whole.append(q)
            out[pair] = sorted(whole, key=lambda w: tuple(np.round(w["ends"].mean(axis=0) / self.eps / 10).tolist()))
        return dict(sorted(out.items()))

    # ------------------------------------------------------------ putting the sizes on
    def put(self, sizes: dict[str, float]) -> None:
        self.load()
        self.skins, self.bare = dict(self.skins0), {}  # number of a rounding taken away -> the faces beside it
        self.made: dict[int, tuple[tuple[int, int], float, np.ndarray]] = {}  # number -> faces beside it, radius, middle of its edge
        moves, turns, rounds, edges = {}, {}, {}, {}
        for key, v in sorted(sizes.items()):
            v = float(v)
            f = self.file.get(int(key[1:])) if key[:1] == "f" and key[1:].isdigit() else None
            if not np.isfinite(v):
                raise NoFit(NO_FIT)
            if key in self.edges0:
                if v < 0:
                    raise NoFit(NO_FIT)
                if v > LEAST:
                    edges[key] = v
                continue
            if f is None:
                raise NoFit(ODD_FACE)
            if f["kind"] == "plane":
                if abs(v) > LEAST:
                    moves[f["id"]] = v
            elif f["kind"] in ("hole", "cylinder"):
                if v <= 0:
                    raise NoFit(NO_FIT)
                if abs(v - f["dims"][0]) > LEAST:
                    turns[f["id"]] = v / 2
            elif f["kind"] in ("inner", "outer"):
                if v < 0:
                    raise NoFit(NO_FIT)
                if abs(v - f["dims"][0]) > LEAST:
                    rounds[f["id"]] = v
            else:
                raise NoFit(ODD_FACE)
        if any(self.skins0[i].type != "Cylinder" for i in (*turns, *rounds)):
            raise NoFit(ODD_FACE)
        again = self._take_off(moves, rounds)
        for i, d in sorted(moves.items(), key=lambda q: (q[1] < 0, q[0])):  # first what adds, whatever was asked first
            self._move(i, d)
        for i, r in turns.items():
            self._turn(i, r)
        rounded = {i: (pair, rounds.get(i, r)) for i, (pair, r) in again.items()}
        self.bare = {i: pair for i, (pair, r) in rounded.items() if r == 0}
        self._round(rounded, edges)

    def _apply(self, what, *args):
        try:
            out = what(*args)
            self.occ.synchronize()
        except NoFit:
            raise
        except Exception as exc:
            raise NoFit(NO_FIT) from exc
        left = self.model.getEntities(3)
        if len(left) != 1:
            raise NoFit(NO_FIT)
        self.volume = left[0][1]
        return out

    def _take_off(self, moves, rounds) -> dict[int, tuple[tuple[int, int], float]]:
        """Roundings that change or stand beside a face that moves: number -> (the flat faces beside it, radius)."""
        own = self.owners()
        tag_of: dict[int, list[int]] = {}
        for t, i in own.items():
            tag_of.setdefault(i, []).append(t)
        near = {i: {own.get(f) for t in ts for e in self.sides(t) for f in self.around(e)} - {i, None} for i, ts in tag_of.items()}

        def blend(i):
            return self.file[i]["kind"] in ("inner", "outer")

        def corner(i):
            return self.skins0[i].type in ("Sphere", "Torus", "BSplineSurface", "BSpline surface")

        take = set(rounds)
        for m in moves:
            take |= {i for i in near.get(m, ()) if blend(i) and abs(self.skins0[i].dir @ self.skins0[m].dir) < 1e-6}
        while True:
            more = {j for i in take for j in near[i] if (blend(i) and corner(j)) or (corner(i) and blend(j))} - take
            if not more:
                break
            take |= more
        if any(corner(i) and not (blend(j) or corner(j) or self.skins0[j].type == "Plane") for i in take for j in near[i]):
            raise NoFit(ODD_ROUND)  # not the patch where roundings meet, which comes back by itself, but one around a shaft or a hole: it would be gone
        if not take:
            return {}
        out = {}
        for i in take:
            if not blend(i):
                continue
            pair = set()
            for t in tag_of[i]:
                for e in self.sides(t):
                    if straight(self.g, e):
                        pair |= {own.get(f) for f in self.around(e)} - {i}
            if len(pair) != 2 or None in pair or any(self.skins0[j].type != "Plane" for j in pair):
                raise NoFit(ODD_ROUND)
            a, b = sorted(pair)
            if np.linalg.norm(np.cross(self.skins0[a].dir, self.skins0[b].dir)) < 0.05:
                raise NoFit(ODD_ROUND)
            out[i] = (a, b), self.file[i]["dims"][0]
        self._apply(self.occ.defeature, [self.volume], [t for i in take for t in tag_of[i]])
        for i in take:
            self.skins[i] = None
        return out

    def _move(self, i: int, d: float) -> None:
        n = _unit(self.file[i]["normal"])
        own = self.owners()
        mine = [t for t, k in own.items() if k == i]
        if not mine:
            raise NoFit(NO_FIT)
        for t in mine:
            for e in self.sides(t):
                for f in self.around(e):
                    s = self.skin(f)
                    if f in mine:
                        continue
                    if not (s.type == "Plane" and abs(s.dir @ n) < 1e-6 or s.type == "Cylinder" and abs(s.dir @ n) > 1 - 1e-6):
                        raise NoFit(SLANTED)

        def go():
            slab = [q for q in self.occ.extrude([(2, t) for t in mine], *(n * d)) if q[0] == 3]
            (self.occ.fuse if d > 0 else self.occ.cut)([(3, self.volume)], slab)

        self._apply(go)
        s = self.skins[i]
        self.skins[i] = replace(s, at=s.at + n * d, center=s.center + n * d)

    def _turn(self, i: int, r: float) -> None:
        """Another diameter: a tube is added or taken away between the old surface and the new one."""
        own, s = self.owners(), self.skins[i]
        mine = [t for t, k in own.items() if k == i]
        along = []
        for t in mine:
            for e in self.sides(t):
                for f in self.around(e):
                    q = self.skin(f)
                    if f in mine:
                        continue
                    if q.type != "Plane" or abs(q.dir @ s.dir) < 1 - 1e-6:
                        raise NoFit(ROUND_ENDS)
                    along.append(float((q.at - s.at) @ s.dir))
        if len(set(np.round(np.array(along) / self.eps / 10).tolist())) != 2:
            raise NoFit(ROUND_ENDS)
        low, high = min(along), max(along)
        foot, axis = s.at + low * s.dir, (high - low) * s.dir
        add = (r < s.r) == (self.file[i]["kind"] == "hole")

        def go():
            tube = self.occ.cut([(3, self.occ.addCylinder(*foot, *axis, max(r, s.r)))], [(3, self.occ.addCylinder(*foot, *axis, min(r, s.r)))])[0]
            (self.occ.fuse if add else self.occ.cut)([(3, self.volume)], tube)

        self._apply(go)
        self.skins[i] = replace(s, r=r)

    def _round(self, again, edges) -> None:
        """All at once, so that they meet properly in the corners."""
        want = [(i, pair, r, self.skins0[i].center) for i, (pair, r) in again.items() if r > 0]
        for key, r in edges.items():
            a, b, _ = (int(k) for k in key[1:].split("-"))
            want.append((NEW_ROUND + list(self.edges0).index(key), (a, b), r, self.edges0[key]["ends"].mean(axis=0)))
        if not want:
            return
        lines, tags, radii = self.lines(self.owners()), [], []
        for i, pair, r, middle in want:
            found = min(lines.get(pair, []), key=lambda w: _off(w["ends"], self._shifted(pair, middle)), default=None)
            if found is None or set(found["tags"]) & set(tags):
                raise NoFit(NO_FIT)
            tags += found["tags"]
            radii += [r] * len(found["tags"])
            self.made[i] = pair, r, found["ends"].mean(axis=0)
        self._apply(self.occ.fillet, [self.volume], tags, radii)

    def _shifted(self, pair, p):
        for i in pair:
            p = p + ((self.skins[i].at - self.skins0[i].at) @ self.skins[i].dir) * self.skins[i].dir
        return p

    # ------------------------------------------------------------ what came out
    def numbers(self, groups: list[list[int]]) -> list[int]:
        """The number of every face of the model, given as groups of CAD faces; says so if the part is no longer the same one."""
        own, out = self.owners(), []
        self.named: dict[int, str] = {}  # new faces -> the key they came with
        names, free = list(self.edges0), [(k, self._shifted(f, p)) for k, (p, f) in enumerate(self.corners0)]
        for tags in groups:
            i = own.get(tags[0])
            if i is None:
                s, beside = self.skin(tags[0]), {own.get(f) for t in tags for e in self.sides(t) for f in self.around(e)}
                like = [k for k, (_, r, _) in self.made.items() if s.type != "Cylinder" or abs(r - s.r) < self.eps]
                if not like or s.type == "Plane":
                    raise NoFit(NO_FIT)
                near = min(like, key=lambda k: np.linalg.norm(self.made[k][2] - s.center))
                if s.type == "Cylinder":
                    fits = [k for k in like if set(self.made[k][0]) <= beside and k not in out]
                    i = min(fits, key=lambda k: np.linalg.norm(self.made[k][2] - s.center), default=None)
                    if i is None:  # a rounding runs on where its edge does so without a corner
                        i = next((n for k, name in enumerate(names) if (n := NEW_ROUND + k) not in out and n not in self.made
                                  and set(self.edges0[name]["pair"]) <= beside), None)
                else:
                    if not free:
                        raise NoFit(NO_FIT)
                    # the number of the file's corner it lies at, so that it stays the same when others come and go
                    at = min(free, key=lambda q: (round(float(np.linalg.norm(q[1] - s.center)) / self.eps / 10), q[0]))
                    free = [q for q in free if q[0] != at[0]]
                    i = NEW_CORNER + at[0]
                if i is not None and i >= NEW_ROUND:
                    lead = i if i in self.made else near
                    self.named[i] = names[lead - NEW_ROUND] if lead >= NEW_ROUND else f"f{lead}"
            if i is None or i in out:
                raise NoFit(NO_FIT)  # a face that fell in two, or one nobody asked for
            out.append(i)
        gone = {i for i in self.file if self.skins[i] is None}
        if (set(self.file) - gone) - set(out) or set(self.made) - set(out):
            raise NoFit(NO_FIT)  # a face was swallowed
        return out

    def marks(self) -> list[dict]:
        """The edges that can be rounded, and those where a rounding was taken away."""
        out, used = [], set()
        for pair, lines in self.lines(self.owners()).items():
            for w in lines:
                middle = w["ends"].mean(axis=0)
                keys = [(f"f{i}", self._shifted(pair, self.skins0[i].center)) for i, p in self.bare.items() if p == pair]
                keys += [(k, self._shifted(pair, q["ends"].mean(axis=0))) for k, q in self.edges0.items() if k.startswith(f"e{pair[0]}-{pair[1]}-")]
                key = min((k for k in keys if k[0] not in used), key=lambda k: np.linalg.norm(k[1] - middle), default=None)
                if key:
                    used.add(key[0])
                    out.append({"key": key[0], "ends": w["ends"].tolist()})
        return out


def _off(ends: np.ndarray, p: np.ndarray) -> float:
    """How far a place is from a stretch of line."""
    d = ends[1] - ends[0]
    return float(np.linalg.norm(p - ends[0] - np.clip((p - ends[0]) @ d / (d @ d), 0, 1) * d))


def fits(shape: Shape, sizes: dict[str, float], groups) -> bool:
    try:
        shape.put(sizes)
        shape.numbers(groups(shape.tags()))
        return True
    except NoFit:
        return False


def reach(shape: Shape, sizes: dict[str, float], keys: list[str], groups, seconds=4.0) -> tuple[float, float]:
    """How far a slider for these keys goes, the others as in `sizes`: as far as the part stays whole, at most a good
    part of its size. Tried out, not worked out."""
    face = shape.file.get(int(keys[0][1:])) if keys[0][0] == "f" else None
    now = sizes.get(keys[0], face["dims"][0] if face and face["kind"] != "plane" else 0.0)
    step = next(s for s in (0.5, 0.1, 0.02, 0.004, 0) if s < shape.long / 60)
    far = step * np.floor(shape.long / 4 / step) if step else shape.long / 4
    if face and face["kind"] == "plane":
        low, high = min(now, -far), max(now, far)
    elif face and face["kind"] in ("hole", "cylinder"):
        low, high = min(now, step or now), max(now, min(2 * far, 4 * face["dims"][0]))
    else:
        low, high = 0.0, max(now, far)

    def good_at(v):
        return fits(shape, {**sizes, **dict.fromkeys(keys, v)}, groups)

    def last(far):
        end = time.monotonic() + seconds / 2
        if far == now or good_at(far):
            return far
        good, bad = now, far
        while abs(bad - good) > step and time.monotonic() < end:
            mid = (good + bad) / 2
            good, bad = (mid, bad) if good_at(mid) else (good, mid)
        if not step:
            return good
        k = np.floor(abs(good - now) / step + 1e-6)
        return now + np.sign(far - now) * max(0, k) * step

    return float(last(low)), float(last(high))
