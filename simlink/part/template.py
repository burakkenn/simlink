"""A STEP part as an analysis template: runner.run_study drives its meshes and writes its run folder."""
from __future__ import annotations

import json
import logging
import math
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from simlink import scene3d
from simlink.meshstats import change_pct
from simlink.part import assembly, corner, mesher
from simlink.part.loads import Load, Pin, Weight, nodal_forces, way_of, weight_forces
from simlink.part.verdict import BUCKLES, CALM
from simlink.templates.base import CaseError, ConvergenceError

MAX_NODES = 300_000
LOOSE_NODES = 150_000  # with surfaces that may part, which take several times as long
FRICTION = 0.15  # between those
MOST_SIZES = 20
FIRST_SIZE = 1 / 25  # largest element of the first mesh, as a share of the part's diagonal
CURVATURE = 24  # its elements around a full turn
AWAY = 0.04  # what counts as beside a fixed face, as a share of the diagonal
REACH = 4  # how far around the highest stress the elements are halved, in elements of the mesh before
FINER = 1.25  # everywhere, per mesh; around the highest stress the elements are halved
TIGHT = 1 / 4  # largest element where the highest stress stands right at that border, as a share of the way there: the stress rises steeply
RIVAL, RIVALS = 0.8, 2  # so are they around up to 2 other peaks of at least this share of it: on a coarse mesh the wrong one may look highest
BALANCE = 1e-3
MOST_TIMES = 1e6  # how far a buckling load is searched for; a light load is far from yield, and buckling may still come first
PLAIN_NODES, PLAIN_TURN = 40_000, 6  # buckling is of the whole part: a larger first mesh is made again without its fine roundings
BUCKLE_NODES = 120_000  # more takes many minutes
FLOATING = "{ad} hiçbir sabit yüzeye bağlı değil. Ona değen bir parçayla bağlantısını yapışık yap ya da onu da sabitle."
MOST_PLAY = 0.15  # of a pin, as a share of the hole
TOO_FINE = "Parça bu hesap için çok ayrıntılı: ilk ağ {n} düğüm, sınır {limit}. Küçük ayrıntıları kaldırıp yeniden dene."


@dataclass(frozen=True)
class PartMaterial:
    E: float  # MPa
    nu: float
    sy: float | None = None  # yield stress, MPa
    rho: float | None = None  # g/cm³
    name: str = ""


@dataclass(frozen=True)
class Sweep:
    """One size solved at several values, the others as in Setup.sizes."""
    keys: list[str]  # faces that are alike change together
    values: list[float]  # mm

    def problem(self) -> str | None:
        v = self.values
        if not (2 <= len(v) <= MOST_SIZES):
            return "Ölçü sayısı 2 ile 20 arasında olmalı."
        if not self.keys or not all(map(math.isfinite, v)) or any(b <= a for a, b in zip(v, v[1:])):
            return "Bitiş, başlangıçtan büyük olmalı."
        return None

    def sizes(self, base: dict[str, float], v: float) -> dict[str, float]:
        return {**base, **dict.fromkeys(self.keys, v)}


@dataclass(frozen=True)
class Setup:
    material: PartMaterial
    fixed: list[int]
    loads: list[Load]
    weight: Weight | None = None
    materials: list[PartMaterial] = field(default_factory=list)  # of every body of an assembly; `material` is the first
    loose: list[list[int]] = field(default_factory=list)  # pairs of bodies that may part; the others are glued
    sizes: dict[str, float] = field(default_factory=dict)  # other than in the file (resize.py)
    sweep: Sweep | None = None

    def of(self, body: int) -> PartMaterial:
        return self.materials[body - 1] if self.materials else self.material

    def problem(self, part: mesher.Part) -> str | None:
        if len(self.materials) != (len(part.bodies) if part.many else 0) or any(p not in [[q.a, q.b] for q in part.pairs] for p in self.loose):
            return "Seçilen parçalar bu dosyayla uyuşmuyor; dosyayı yeniden aç."
        for m in self.materials or [self.material]:
            if not (math.isfinite(m.E) and 1e3 <= m.E <= 1e6):
                return "E 1 ile 1000 GPa arasında olmalı."
            if not (math.isfinite(m.nu) and 0 <= m.nu < 0.5):
                return "ν 0 ile 0,5 arasında olmalı (0,5 hariç)."
            if any(v is not None and not (math.isfinite(v) and v > 0) for v in (m.sy, m.rho)):
                return "Akma ve yoğunluk sıfırdan büyük olmalı."
        if not self.fixed:
            return "Önce en az bir yüzeyi sabitle."
        if self.weight and not all(m.rho for m in self.materials or [self.material]):
            return "Kendi ağırlığı için malzemenin yoğunluğunu gir."
        if not self.loads and not self.weight:
            return "Bir yüzeye yük uygula."
        loaded = [q.face for q in self.loads]
        if any(part.face(i) is None for i in (*self.fixed, *loaded)):
            return "Seçilen yüzeylerden biri bu parçada yok; yüzeyleri yeniden seç."
        if set(self.fixed) & set(loaded) or len(set(loaded)) < len(loaded):
            return "Bir yüzey hem sabit hem yüklü olamaz, iki kez de yüklenemez."
        for q in self.loads:
            if not (math.isfinite(q.value) and q.value > 0):
                return "Yük için sıfırdan büyük bir sayı yaz."
            if q.unit == "MPa" and q.dir != "n":
                return "Basınç her zaman yüzeye diktir."
            if q.dir == "v" and not (q.way and len(q.way) == 3 and all(map(math.isfinite, q.way)) and math.hypot(*q.way) > 1e-6):
                return "Yükün yönü eksik; yönü yeniden seç."
            if q.play is not None:
                face = part.face(q.face)
                if q.unit != "N" or face.kind != "hole":
                    return "Pim boşluğu yalnızca bir deliğe verilen kuvvette girilir."
                if not (math.isfinite(q.play) and 0 <= q.play <= MOST_PLAY * face.dims[0]):
                    return "Pim boşluğu 0 ile delik çapının %15'i arasında olmalı."
            if q.unit == "N" and q.dir == "n" and part.face(q.face).normal is None:
                return "Eğri bir yüzeye dik kuvvet verilemez; X, Y ya da Z yönünü seç."
        away = assembly.floating(part, self.fixed, self.loose) if part.many else []
        if away:
            return FLOATING.format(ad=assembly.body_name(part.bodies[away[0] - 1]))
        return None

    def to_json(self) -> dict:
        return asdict(self)

    @classmethod
    def from_json(cls, d: dict) -> Setup:
        return cls(PartMaterial(**d["material"]), list(d["fixed"]), [Load(**{"pin": False, **q}) for q in d["loads"]],
                   Weight(**d["weight"]) if d.get("weight") else None,
                   [PartMaterial(**m) for m in d.get("materials", [])], [list(p) for p in d.get("loose", [])], dict(d.get("sizes", {})), Sweep(**d["sweep"]) if d.get("sweep") else None)


def at_border(cells: np.ndarray, at: np.ndarray, off: np.ndarray, reach: float, far) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """`off`: how far the points `at` are from the fixed face, as `far` says of any places.
    Where the edges of the elements cross the border of what counts as beside it: (point inside, point outside, share of the way from
    one to the other). The stress may rise steeply there; the points outside alone would show less than there is right at the border.
    An edge that starts at the fixed face, or within a quarter of the way from it, may carry the false peak there across the border: not to be believed before the mesh is finer."""
    edges = np.unique(np.sort(np.concatenate([cells[:, [i, j]] for i in range(4) for j in range(i)]), axis=1), axis=0)
    a, b = edges[(off[edges] <= reach).sum(axis=1) == 1].T
    a, b = np.where(off[a] <= reach, a, b), np.where(off[a] <= reach, b, a)
    low, high = np.zeros(len(a)), np.ones(len(a))
    for _ in range(12 if len(a) else 0):  # the distance does not grow evenly along an edge that is not square to the face
        w = (low + high) / 2
        inside = far(at[a] + w[:, None] * (at[b] - at[a])) <= reach
        low, high = np.where(inside, w, low), np.where(inside, high, w)
    return a, b, (low + high) / 2


class PartTemplate:
    key = "part"
    title = "Kendi parçan"
    explanation_md = ""
    params: list = []
    main_output = "s_watch"
    local_outputs = [("u_max", "En çok yer değiştirme", "mm")]
    mesh_dim = 3
    tolerance = 1.0
    reference_label = ""
    first_size, curvature = FIRST_SIZE, CURVATURE
    buckling = True  # False: only the stress is asked for
    kept_outputs = ("buckle", "buckle_ok")  # found once, on the first mesh: up to about 2 % high for a thin blade, 0.2 % for a column

    def __init__(self, step: Path, part: mesher.Part, setup: Setup, work: Path, stop=None):
        """`stop`: asked while Gmsh runs and between the steps; it says True or raises to end the run."""
        self.step, self.part, self.setup, self.work = Path(step), part, setup, Path(work)
        self.stop = stop or (lambda: False)
        self._meshes: dict[int, mesher.Mesh] = {}  # the last one only
        self._balls: list[tuple] = []  # (level it is for, x, y, z, radius, size)
        self._result: tuple | None = None
        self._rows: dict[int, list[dict]] = {}  # level -> the results of every body
        self._buckle: dict | None = None
        self._corners: dict[tuple[int, int], bool] | None = None
        self.most = LOOSE_NODES if setup.loose else MAX_NODES

    # ------------------------------------------------------------ meshes
    def _mesh(self, level: int) -> mesher.Mesh:
        if level not in self._meshes:
            d, k = self.part.diagonal, FINER ** level
            balls = [b[1:] for b in self._balls if b[0] <= level] + self._leaned_on(k)
            self._meshes = {level: self._made(d * self.first_size / k, round(self.curvature * k), balls)}
        return self._meshes[level]

    def _leaned_on(self, k: float) -> list[tuple]:
        """Places with smaller elements along the lines on which pins with play lean: the mesh is not to miss how narrow they are."""
        out = []
        for q in self.setup.loads:
            if not (q.play and q.pin and q.face in self.holes):
                continue
            face = self.part.face(q.face)
            a, b, c = self.part.points[self.part.tris[self.part.tri_face == q.face]].transpose(1, 0, 2)
            p = np.stack([a, b, c, (a + b) / 2, (b + c) / 2, (c + a) / 2], 1)
            pin, force = Pin.of(p), q.sign * q.value * way_of(q.dir, q.way, face.normal)
            got = pin.lean(p, force, q.play, self.holes[q.face])
            if got is None:
                continue
            along = p.reshape(-1, 3) @ pin.axis
            low, high = float(along.min()), float(along.max())
            wide = max(got[1] * got[0].half, (high - low) / 160)  # half of it; the limit keeps the mesh payable
            size, reach = wide / 3 / k, 1.5 * wide
            if size >= 2 * math.pi * got[1] / (self.curvature * k):
                continue
            across = force - (force @ pin.axis) * pin.axis
            middle = got[2] + got[1] * across / np.linalg.norm(across)
            n = max(1, math.ceil((high - low) / reach))
            out += [(*(middle + (low + (i + 0.5) * (high - low) / n - middle @ pin.axis) * pin.axis), reach, size) for i in range(n)]
        return out

    def _made(self, size: float, turn: int, balls: list) -> mesher.Mesh:
        mesh = mesher.mesh_part(self.step, self.work, size, turn, balls, self.stop, self.part.faces if self.part.put else None)
        return assembly.separate(mesh, self.part, self.setup.loose) if self.part.many else mesh

    def can_mesh(self, level: int) -> bool:
        """The next finer mesh can be made and is not too big; the runner stops at the last one otherwise."""
        try:
            return len(self._mesh(level).xyz) <= self.most
        except mesher.PartError:
            return False

    def moved_pct(self) -> float | None:
        """Of an assembly, % by which the stresses that decide moved from the last mesh to this one, each held against the same body's:
        on the next mesh another body may be the weakest, and its stress next to the first one's would say nothing."""
        if not self.part.many or len(self._rows) < 2:
            return None
        was, now = (self._rows[k] for k in sorted(self._rows)[-2:])
        yields = [self.setup.of(b + 1).sy for b in range(len(now))]
        lead = assembly.weakest(now, yields)
        each = [change_pct(a["s"], b["s"]) for i, (a, b, sy) in enumerate(zip(was, now, yields)) if i == lead or sy and b["s"] >= CALM * sy]
        return max((c for c in each if c is not None), default=None)

    @staticmethod
    def room_for_more(mesh: list[dict]) -> bool:
        """A guess for the button "Ağı bir adım daha sıklaştır": SOLID187 has about 1.5 nodes per element."""
        n = [m["n_elem"] for m in mesh if m.get("n_elem")]
        return bool(n) and 1.5 * n[-1] * (n[-1] / n[-2] if len(n) > 1 else 2) <= MAX_NODES

    # ------------------------------------------------------------ Template
    def validate(self, p: dict) -> str | None:
        """Also makes the first mesh: what is wrong with the part is known before ANSYS opens."""
        bad = self.setup.problem(self.part)
        if bad:
            return bad
        try:
            n = len(self._mesh(0).xyz)
        except mesher.PartError as exc:
            return str(exc)
        return None if n <= self.most else TOO_FINE.format(n=n, limit=self.most)

    def reference(self, p: dict) -> float | None:
        return None

    def extra_inputs(self) -> dict:
        return {"part": self.setup.to_json()}

    def solve(self, mapdl, p: dict, mesh_level: int) -> dict:
        self.stop()
        if mesh_level and not self.can_mesh(mesh_level):
            raise ConvergenceError("Daha sık ağ örülemedi ya da çok büyük.")
        mesh = self._mesh(mesh_level)
        force, size = self.forces(mesh)
        self.stop()
        vm, u, reaction = self._ansys(mapdl, mesh, force)
        out = self.outputs(mesh, mesh_level, vm, u, reaction, force.sum(axis=0), size)
        if self.buckling and not mesh_level:
            self._buckle = self._buckles(mapdl, mesh, self._yields_at(out))
        return out | (self._buckle or {})

    def _yields_at(self, out: dict) -> float | None:
        """Times the load, on this mesh; None: a yield stress is missing or there is no stress."""
        rows = self._rows[0] if self.part.many else [{"s": out["s_watch"]}]
        each = [(self.setup.of(i).sy, r["s"]) for i, r in enumerate(rows, 1)]
        return min((sy / s for sy, s in each if s > 0), default=None) if all(sy for sy, _ in each) else None

    def _buckles(self, m, mesh: mesher.Mesh, yields: float | None) -> dict:
        """"buckle": times the load at which the part gives way sideways (linear), None: not before it yields;
        "buckle_ok": 0 where that could not be found out, and the page says so."""
        if self.part.many and mesh.touching:
            return {"buckle": None, "buckle_ok": 0}
        self.stop()
        try:
            if len(mesh.xyz) > PLAIN_NODES:
                mesh = self._made(self.part.diagonal * self.first_size, PLAIN_TURN, [])
                if len(mesh.xyz) > BUCKLE_NODES:
                    return {"buckle": None, "buckle_ok": 0}
                self._ansys(m, mesh, self.forces(mesh)[0])
                self.stop()
            v = self._buckle_load(m, mesh, min(max(BUCKLES, 2 * (yields or 0)), MOST_TIMES))  # 2: a finer mesh may show less stress
        except Exception as exc:  # noqa: BLE001 - the stresses stand without it
            if "MapdlExitedError" in type(exc).__name__:
                raise
            logging.exception("buckling")
            return {"buckle": None, "buckle_ok": 0}
        return {"buckle": v, "buckle_ok": 1}

    def _buckle_load(self, m, mesh: mesher.Mesh, top: float) -> float | None:
        """The lowest one between 0 and `top`, for the model that _ansys has just solved. A negative one would be the load turned round."""
        try:
            m.slashsolu()
            m.antype("BUCKLE")
            m.run(f"BUCOPT,LANB,1,0,{top:.6g},RANGE")
            m.solve()
            m.finish()
            m.post1()
            if not int(m.get_value("ACTIVE", 0, "SET", "NSET")):
                return None
            m.set(1, 1)
            v = float(m.get_value("ACTIVE", 0, "SET", "FREQ"))
        finally:
            m.finish()
        if not (math.isfinite(v) and v > 0):
            raise CaseError(f"buckling load {v}")
        return v

    @property
    def holes(self) -> dict[int, float]:
        """The round holes, with the E of what they are in."""
        return {f.id: self.setup.of(f.body).E for f in self.part.faces if f.kind == "hole"}

    def forces(self, mesh: mesher.Mesh) -> tuple[np.ndarray, float]:
        force, size = nodal_forces(mesh.xyz, mesh.faces, self.setup.loads, {f.id: f.normal for f in self.part.faces}, self.holes)
        if self.setup.weight:
            for body in ([b.id for b in self.part.bodies] if self.part.many else [1]):
                own, heavy = weight_forces(mesh.xyz, mesh.tets if mesh.of is None else mesh.tets[mesh.of == body], self.setup.of(body).rho, self.setup.weight)
                force, size = force + own, size + heavy
        return force, size

    def outputs(self, mesh, level: int, vm, u, reaction, applied, size: float) -> dict:
        """The results of one mesh; also remembers where the next one must be finer. `vm`: at the points of `own`."""
        off = float(np.linalg.norm(np.asarray(reaction) + applied))
        if not off <= BALANCE * size:
            raise CaseError(f"Tepki kuvvetleri yüke eşit çıkmadı (fark {off:.3g} N); sonuç güvenilir değil, gösterilmiyor.")
        own = getattr(mesh, "own", None) or assembly.own_of(mesh)
        corners, at = np.unique(own.cells[:, :4]), mesh.xyz[own.node]
        held = np.unique(np.concatenate([mesh.faces[i].ravel() for i in self.setup.fixed]))
        s = np.asarray(vm, float)[corners]
        if not np.isfinite(s).all() or not np.isfinite(u).all():
            raise CaseError("ANSYS sayı olmayan bir sonuç döndürdü; sonuç gösterilmiyor.")
        rows, tops, steep, seen, cells = [], [], [], np.zeros(len(corners), bool), np.searchsorted(corners, own.cells[:, :4])
        for body in ([b.id for b in self.part.bodies] if self.part.many else [1]):
            mine, reach = own.of[corners] == body, AWAY * self.part.diagonal
            if self.part.many:
                reach = AWAY * float(np.linalg.norm(np.ptp(at[corners[mine]], axis=0)))
            mine_held = np.intersect1d(own.node[own.of == body], held)  # a fixed face of a neighbour says nothing about this one
            trees = [cKDTree(p) for p in ([mesh.xyz[mine_held]] if len(mine_held) else []) + ([mesh.rims[body]] if self.part.many and body in mesh.rims else [])]

            def away(p, trees=trees):
                return np.min([q.query(p)[0] for q in trees], axis=0) if trees else np.full(len(p), np.inf)

            off = np.full(len(corners), np.inf)
            off[mine] = away(at[corners[mine]])
            near = off[mine] <= reach
            far, s_ = ~near if (~near).any() else np.ones(len(near), bool), s[mine]
            seen[mine] = far
            best, node = float(s_[far].max()), corners[mine][far][np.argmax(s_[far])]
            a, b, w = at_border(cells[mine[cells[:, 0]]], at[corners], off, reach, away)
            if len(a):
                on, sure = s[a] + w * (s[b] - s[a]), off[a] >= reach / 4
                i, k = np.argmax(on), np.argmax(np.where(sure, on, -np.inf))
                for q in {i, k} if sure[k] else {i}:  # one that is not to be believed yet must not hide the one that counts
                    way = at[corners[b[q]]] - at[corners[a[q]]]
                    steep.append((float(on[q]), at[corners[a[q]]] + w[q] * way, reach, float(np.linalg.norm(way)), body - 1))
                if sure[k] and on[k] > best:
                    best, node = float(on[k]), corners[b[k]]
            tops.append(node)
            rows.append({"s": best, "edge": float(s_[near].max()) if near.any() else None, "all_near": int(near.all())})
        lead = assembly.weakest(rows, [self.setup.of(b + 1).sy for b in range(len(rows))])
        top, edges = tops[lead], [r["edge"] for r in rows if r["edge"] is not None]
        if self.part.many:
            self._rows[level] = rows
        self._result = mesh, np.asarray(vm, float), np.asarray(u, float)
        self._balls = [b for b in self._balls if b[0] <= level]
        self._balls += [(level + 1, *ball) for ball in self._finer_at(own, corners, at, s, seen, lead, top, rows[lead]["s"], steep)]
        return {**self._beside_corners(mesh, own, corners, at, s, held, seen, lead), "s_watch": rows[lead]["s"], "s_edge": max(edges, default=None),
                "s_max": float(s.max()), "u_max": float(np.linalg.norm(u, axis=1).max()), "all_near": rows[lead]["all_near"],
                "load_size": size, "nodes": len(mesh.xyz), "n_elem": len(mesh.tets)}

    def _finer_at(self, own, corners, at, s, seen, lead: int, top: int, most: float, steep=()) -> list[tuple]:
        """Where the next mesh gets halved elements, (x, y, z, radius, size): the other peaks among `seen` that come near the highest stress `most`, then `top` itself.
        `steep`: the highest stress right at the border beside a fixed face, one or two per body: (stress, place, how far from the face, length of the element edge it was read on, body from 0).
        Where it comes near `most` and the edge is too long for the way there, the elements get as small as it needs at once."""
        def ball(node: int) -> tuple:
            mine = own.cells[(own.cells[:, :4] == node).any(axis=1), :4]
            long = float(np.linalg.norm(at[mine[mine != node]] - at[node], axis=1).mean())
            return (*at[node], REACH * long, long / 2)

        yields = np.array([self.setup.of(b).sy or 0 for b in range(1, int(own.of.max()) + 1)], float)
        share = np.divide(1, yields, out=np.zeros(len(yields)), where=yields > 0) if yields.any() else np.ones(len(yields))  # as `weakest` compares them: how near to its yield; without any yield the stresses
        body = own.of[corners] - 1
        s, most, seen = s * share[body], most * share[lead], seen & (share[body] > 0)
        value = np.where(seen, s, -np.inf)
        cells = np.searchsorted(corners, own.cells[:, :4])
        around = np.full(len(value), -np.inf)
        np.maximum.at(around, cells, value[cells].max(axis=1)[:, None])
        peaks = np.flatnonzero(seen & (value >= around) & (value >= RIVAL * most))
        balls = [ball(top)]
        for i in peaks[np.argsort(-value[peaks], kind="stable")]:
            if len(balls) > RIVALS:
                break
            q = ball(corners[i])
            if all(np.linalg.norm(np.subtract(q[:3], b[:3])) > b[3] or q[4] < 0.7 * b[4] for b in balls):  # not where another one makes it as fine already
                balls.append(q)
        for on, place, reach, long, b in steep:
            if share[b] and on * share[b] >= RIVAL * most and long > 1.5 * TIGHT * reach:  # an edge may be somewhat longer than the size asked for
                balls.append((*place, 2 * reach, TIGHT * reach))
        return balls[1:] + balls[:1]

    def _beside_corners(self, mesh, own, corners, at, s, held, seen, lead: int) -> dict:
        """"s_corner": the highest stress around an inner corner without a rounding, away from the fixed faces (`seen`); None: there is none.
        In an assembly it is told as the stress that would be as near to the yield in the body `lead`, whose stress it is held against.
        "corner_flat": both of its sides are flat, so that Parça doktoru can round it."""
        if self._corners is None:
            self._corners = corner.inner(self.part)
        reach, best = AWAY * self.part.diagonal, (None, None)
        fixed, yields = cKDTree(mesh.xyz[held]), [self.setup.of(b.id).sy for b in self.part.bodies] if self.part.many else [None]
        s = s * np.array([yields[lead] / sy if all(yields) else 1.0 for sy in yields])[own.of[corners] - 1]
        for pair, flat in self._corners.items():
            on = corner.nodes(mesh, pair)
            on = on[fixed.query(mesh.xyz[on])[0] > reach] if len(on) else on
            if len(on):
                mine = own.of[corners] == self.part.face(pair[0]).body if self.part.many else np.ones(len(corners), bool)
                near = mine & seen & (cKDTree(mesh.xyz[on]).query(at[corners], distance_upper_bound=reach)[0] <= reach)
                v = float(s[near].max()) if near.any() else 0.0
                if best[0] is None or v > best[0]:
                    best = v, int(flat)
        return {"s_corner": best[0], "corner_flat": best[1]}

    def directions(self, m, mesh: mesher.Mesh, forces: list[np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
        """Several loads on one mesh of one body: stress components (k, n, 6: X, Y, Z, XY, YZ, XZ) and displacements (k, n, 3)."""
        n, mat = len(mesh.xyz), self.setup.material
        self.work.mkdir(parents=True, exist_ok=True)
        model = self.work / "model.cdb"
        model.write_text(model_text(mesh, mat.E, mat.nu, self.setup.fixed, forces[0]), encoding="ascii")
        m.clear()
        m.input(str(model))
        m.prep7()
        if (m.mesh.n_node, m.mesh.n_elem) != (n, len(mesh.tets)):
            raise CaseError("Ağ ANSYS'e eksik aktarıldı; sonuç güvenilir olmazdı, hesap durduruldu.")
        m.finish()
        m.slashsolu()
        m.antype("STATIC")
        m.solve()
        for force in forces[1:]:  # only the load changes: the matrix is not made again
            self.stop()
            model.write_text("\n".join(["FDELE,ALL,ALL", *force_lines(force)]) + "\n", encoding="ascii")
            m.input(str(model))
            m.solve()
        m.finish()
        m.post1()
        stress, moved = [], []
        try:
            for k, force in enumerate(forces, 1):
                m.set(k)
                m.graphics("FULL")
                m.allsel()
                stress.append(np.stack([np.asarray(m.post_processing.nodal_component_stress(c), float) for c in ("X", "Y", "Z", "XY", "YZ", "XZ")], 1))
                moved.append(np.asarray(m.post_processing.nodal_displacement("ALL"), float))
                m.nsel("S", "D", "U", -1, 1)
                reaction = np.array([float(np.sum(m.get_array("NODE", "", "RF", f"F{a}"))) for a in "XYZ"])
                m.allsel()
                off, size = float(np.linalg.norm(reaction + force.sum(axis=0))), float(np.linalg.norm(force, axis=1).sum())  # some of a pin only press the hole apart
                if not off <= BALANCE * size:
                    raise CaseError(f"Tepki kuvvetleri yüke eşit çıkmadı (fark {off:.3g} N); sonuç güvenilir değil, gösterilmiyor.")
        finally:
            m.finish()
        if any(s.shape != (n, 6) for s in stress) or any(u.shape != (n, 3) for u in moved):
            raise CaseError("ANSYS bütün düğümlerin sonucunu vermedi; sonuç gösterilmiyor.")
        return np.stack(stress), np.stack(moved)

    def _ansys(self, m, mesh: mesher.Mesh, force: np.ndarray):
        mat, n = self.setup.material, len(mesh.xyz)
        self.work.mkdir(parents=True, exist_ok=True)
        model = self.work / "model.cdb"
        many, own = self.part.many, getattr(mesh, "own", None)
        touching = mesh.touching if many else []
        model.write_text(model_text(mesh, mat.E, mat.nu, self.setup.fixed, force, [(q.E, q.nu) for q in self.setup.materials], touching), encoding="ascii")
        m.clear()
        m.input(str(model))
        m.prep7()
        if (m.mesh.n_node, m.mesh.n_elem) != (n, len(mesh.tets) + sum(len(a) + len(b) for a, b in touching)):
            raise CaseError("Ağ ANSYS'e eksik aktarıldı; sonuç güvenilir olmazdı, hesap durduruldu.")
        m.finish()
        m.slashsolu()
        m.antype("STATIC")
        if self.buckling and self._buckle is None and not touching:
            m.pstres("ON")  # for _buckle_load; the results stay the same
        if touching:
            m.autots("ON")
            m.nsubst(5, 50, 2)
            m.ncnv(2)  # bodies that fly apart end the analysis, not ANSYS
        m.ignore_errors = bool(touching)  # they end in errors, not only in "not converged"
        try:
            m.solve()
        finally:
            m.ignore_errors = False
        if touching and not m.solution.converged:
            m.finish()
            raise ConvergenceError("Ayrılabilir yüzeyler bu yükte dengeye oturmadı. Bağlantılardan birini yapışık yapıp yeniden deneyebilirsin. Ama o zaman parçalar kaynaklı gibi hesaplanır, sonuç değişir.")
        m.finish()
        m.post1()
        try:
            m.set("LAST")
            m.graphics("FULL")  # nodal averages from every element, not only the visible ones
            m.allsel()
            vm = self._stresses(m, own) if many else np.asarray(m.post_processing.nodal_eqv_stress(), float)
            u = np.asarray(m.post_processing.nodal_displacement("ALL"), float)
            m.nsel("S", "D", "U", -1, 1)
            reaction = [float(np.sum(m.get_array("NODE", "", "RF", f"F{a}"))) for a in "XYZ"]
            m.allsel()
        finally:
            m.finish()
        if len(vm) != (len(own.node) if many else n) or len(u) != n:
            raise CaseError("ANSYS bütün düğümlerin sonucunu vermedi; sonuç gösterilmiyor.")
        return vm, u, reaction

    @staticmethod
    def _stresses(m, own: assembly.Own) -> np.ndarray:
        """Of every body from its own elements: where two materials meet, a mean of both would be neither."""
        vm = np.full(len(own.node), np.nan)
        for body in np.unique(own.of):
            m.esel("S", "MAT", "", int(body))
            m.nsle("S")
            nodes, v = np.asarray(m.mesh.nnum) - 1, np.asarray(m.post_processing.nodal_eqv_stress(), float)
            of_node = np.full(len(own.node), np.nan)
            of_node[nodes] = v if len(v) == len(nodes) else v[nodes]
            mine = own.of == body
            vm[mine] = of_node[own.node[mine]]
        m.allsel()
        return vm

    def plastic(self, m, mesh, force, curve, strain: float, watched, u0: float, end: int | None, tell):
        """The part beyond its yield (simlink/part/beyond.py)."""
        from simlink.part.beyond import solve_path
        mat = self.setup.material
        return solve_path(m, self.work, mesh, mat.E, mat.nu, mat.sy, self.setup.fixed, force, curve, strain, watched, u0, end, self.stop, tell)

    def save_scene(self, mapdl, p: dict, folder, index: int) -> str:
        mesh, vm, u = self._result
        name, many = scene3d.scene_name(index), self.part.many
        own = mesh.own if many else assembly.own_of(mesh)
        if many:
            assembly.write(Path(folder), self._rows)
        else:
            (Path(folder) / balls_name(index)).write_text(json.dumps(self._balls), encoding="utf-8")
        scene3d.write(Path(folder) / name, mesh.xyz[own.node], {10: own.cells[:, :4]}, [(0, None)], lambda _: (u[own.node], {"vonmises": vm}),
                      kinds=("vonmises", "deform"), shape="solid", group=own.of if many else None)
        return name


def balls_name(index: int) -> str:
    """Where the mesh of case `index` was made finer: with it the same mesh can be made again."""
    return f"ag_{index:03d}.json"


class SweepTemplate:
    """The same part at several sizes: every case has a PartTemplate of its own, found by p["size"]."""
    main_output, local_outputs, mesh_dim, tolerance = PartTemplate.main_output, PartTemplate.local_outputs, PartTemplate.mesh_dim, PartTemplate.tolerance
    kept_outputs = PartTemplate.kept_outputs
    key, room_for_more = PartTemplate.key, staticmethod(PartTemplate.room_for_more)

    def __init__(self, setup: Setup, each: dict[float, PartTemplate]):
        self.setup, self.each, self._now = setup, each, None

    def _of(self, p: dict) -> PartTemplate:
        t = self.each[p["size"]]
        if self._now is not t:
            if self._now is not None:  # a mesh of 100 000 nodes for every size would fill the memory
                self._now._meshes, self._now._result = {}, None
            self._now = t
        return t

    def validate(self, p: dict) -> str | None:
        t = self.each[p["size"]]
        return t.setup.problem(t.part)

    def can_mesh(self, level: int) -> bool:
        return self._now.can_mesh(level)

    def reference(self, p: dict) -> float | None:
        return None

    def extra_inputs(self) -> dict:
        return {"part": self.setup.to_json()}

    def solve(self, mapdl, p: dict, mesh_level: int) -> dict:
        t = self._of(p)
        bad = None if mesh_level else t.validate(p)  # makes the first mesh; one size that cannot be meshed leaves the others
        if bad:
            raise CaseError(bad)
        return t.solve(mapdl, p, mesh_level)

    def save_scene(self, mapdl, p: dict, folder, index: int) -> str:
        return self._of(p).save_scene(mapdl, p, folder, index)


def force_lines(force: np.ndarray) -> list[str]:
    return [f"F,{i + 1},F{a},{force[i, j]:.12g}" for j, a in enumerate("XYZ") for i in np.nonzero(force[:, j])[0].tolist()]


def model_text(mesh: mesher.Mesh, E: float, nu: float, fixed: list[int], force: np.ndarray, materials=(), touching=()) -> str:
    """The whole model as MAPDL input: SOLID187, the mesh, zero displacement on the fixed faces, nodal forces.
    `materials`: (E, ν) of every body of an assembly; `touching`: the surfaces that may part (assembly.Joined)."""
    n, k = len(mesh.xyz), len(mesh.tets)

    def num(v):  # e21.13e3
        a = f"{v:.13E}"
        return (a[:-2] + "0" + a[-2:] if a[-4] == "E" else a).rjust(21)

    out = ["/PREP7", "ET,1,187", *(f"MP,{what},{i},{v:.10g}" for i, q in enumerate(materials or [(E, nu)], 1) for what, v in zip(("EX", "PRXY"), q)), f"NBLOCK,6,SOLID,{n},{n}", "(3i9,6e21.13e3)"]
    out += [f"{i:9d}{0:9d}{0:9d}{num(x)}{num(y)}{num(z)}" for i, (x, y, z) in enumerate(mesh.xyz.tolist(), 1)]
    out += ["N,R5.3,LOC,-1,", f"EBLOCK,19,SOLID,{k},{k}", "(19i9)"]
    head = "".join(f"{v:9d}" for v in (1, 1, 1, 0, 0, 0, 0, 10, 0))
    for i, (e, body) in enumerate(zip((mesh.tets + 1).tolist(), [1] * k if mesh.of is None else mesh.of.tolist()), 1):
        out.append(f"{body:9d}" + head + f"{i:9d}" + "".join(f"{v:9d}" for v in e[:8]))
        out.append("".join(f"{v:9d}" for v in e[8:]))
    out.append("       -1")
    if touching:  # flexible contact on one side, its target on the other; no gap and no overlap at the start
        rub = len(materials) + 1
        out += ["ET,2,170", "ET,3,174", "KEYOPT,3,9,1", "KEYOPT,3,10,2", f"MP,MU,{rub},{FRICTION}", f"MAT,{rub}"]
        for i, (a, b) in enumerate(touching, 1):
            out += [f"R,{i}", f"REAL,{i}", "TYPE,2", "TSHAP,TRI6"]
            out += ["E," + ",".join(map(str, t)) for t in (a + 1).tolist()]
            out.append("TYPE,3")
            out += [f"E,{p},{q},{r},{r},{pq},{qr},{r},{rp}" for p, q, r, pq, qr, rp in (b + 1).tolist()]
    held = np.unique(np.concatenate([mesh.faces[i].ravel() for i in fixed]))
    out += [f"D,{i + 1},ALL,0" for i in held.tolist()]
    out += force_lines(force)
    return "\n".join([*out, "FINISH"]) + "\n"
