"""A STEP part as an analysis template: runner.run_study drives its meshes and writes its run folder."""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from simlink import scene3d
from simlink.part import mesher
from simlink.part.loads import Load, Weight, nodal_forces, weight_forces
from simlink.templates.base import CaseError, ConvergenceError

MAX_NODES = 300_000
FIRST_SIZE = 1 / 25  # largest element of the first mesh, as a share of the part's diagonal
CURVATURE = 24  # its elements around a full turn
AWAY = 0.04  # what counts as beside a fixed face, as a share of the diagonal
REACH = 4  # how far around the highest stress the elements are halved, in elements of the mesh before
FINER = 1.25  # everywhere, per mesh; around the highest stress the elements are halved
BALANCE = 1e-3
TOO_FINE = "Parça bu hesap için çok ayrıntılı: ilk ağ {n} düğüm, sınır {limit}. Küçük ayrıntıları kaldırıp yeniden dene."


@dataclass(frozen=True)
class PartMaterial:
    E: float  # MPa
    nu: float
    sy: float | None = None  # yield stress, MPa
    rho: float | None = None  # g/cm³
    name: str = ""


@dataclass(frozen=True)
class Setup:
    material: PartMaterial
    fixed: list[int]
    loads: list[Load]
    weight: Weight | None = None

    def problem(self, part: mesher.Part) -> str | None:
        m = self.material
        if not (math.isfinite(m.E) and 1e3 <= m.E <= 1e6):
            return "E 1 ile 1000 GPa arasında olmalı."
        if not (math.isfinite(m.nu) and 0 <= m.nu < 0.5):
            return "ν 0 ile 0,5 arasında olmalı (0,5 hariç)."
        if any(v is not None and not (math.isfinite(v) and v > 0) for v in (m.sy, m.rho)):
            return "Akma ve yoğunluk sıfırdan büyük olmalı."
        if not self.fixed:
            return "Önce en az bir yüzeyi sabitle."
        if self.weight and not m.rho:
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
            if q.unit == "N" and q.dir == "n" and part.face(q.face).normal is None:
                return "Eğri bir yüzeye dik kuvvet verilemez; X, Y ya da Z yönünü seç."
        return None

    def to_json(self) -> dict:
        return asdict(self)

    @classmethod
    def from_json(cls, d: dict) -> Setup:
        return cls(PartMaterial(**d["material"]), list(d["fixed"]), [Load(**q) for q in d["loads"]],
                   Weight(**d["weight"]) if d.get("weight") else None)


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

    def __init__(self, step: Path, part: mesher.Part, setup: Setup, work: Path, stop=None):
        """`stop`: asked while Gmsh runs and between the steps; it says True or raises to end the run."""
        self.step, self.part, self.setup, self.work = Path(step), part, setup, Path(work)
        self.stop = stop or (lambda: False)
        self._meshes: dict[int, mesher.Mesh] = {}  # the last one only
        self._balls: list[tuple] = []  # (level it is for, x, y, z, radius, size)
        self._result: tuple | None = None

    # ------------------------------------------------------------ meshes
    def _mesh(self, level: int) -> mesher.Mesh:
        if level not in self._meshes:
            d, k = self.part.diagonal, FINER ** level
            balls = [b[1:] for b in self._balls if b[0] <= level]
            self._meshes = {level: mesher.mesh_part(self.step, self.work, d * self.first_size / k, round(self.curvature * k), balls, self.stop)}
        return self._meshes[level]

    def can_mesh(self, level: int) -> bool:
        """The next finer mesh can be made and is not too big; the runner stops at the last one otherwise."""
        try:
            return len(self._mesh(level).xyz) <= MAX_NODES
        except mesher.PartError:
            return False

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
        return None if n <= MAX_NODES else TOO_FINE.format(n=n, limit=MAX_NODES)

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
        return self.outputs(mesh, mesh_level, vm, u, reaction, force.sum(axis=0), size)

    def forces(self, mesh: mesher.Mesh) -> tuple[np.ndarray, float]:
        force, size = nodal_forces(mesh.xyz, mesh.faces, self.setup.loads, {f.id: f.normal for f in self.part.faces})
        if self.setup.weight:
            own, heavy = weight_forces(mesh.xyz, mesh.tets, self.setup.material.rho, self.setup.weight)
            force, size = force + own, size + heavy
        return force, size

    def outputs(self, mesh, level: int, vm, u, reaction, applied, size: float) -> dict:
        """The results of one mesh; also remembers where the next one must be finer."""
        off = float(np.linalg.norm(np.asarray(reaction) + applied))
        if not off <= BALANCE * size:
            raise CaseError(f"Tepki kuvvetleri yüke eşit çıkmadı (fark {off:.3g} N); sonuç güvenilir değil, gösterilmiyor.")
        corners = np.unique(mesh.tets[:, :4])
        held = np.unique(np.concatenate([mesh.faces[i].ravel() for i in self.setup.fixed]))
        near = cKDTree(mesh.xyz[held]).query(mesh.xyz[corners])[0] <= AWAY * self.part.diagonal
        s = np.asarray(vm, float)[corners]
        if not np.isfinite(s).all() or not np.isfinite(u).all():
            raise CaseError("ANSYS sayı olmayan bir sonuç döndürdü; sonuç gösterilmiyor.")
        far = ~near if (~near).any() else np.ones(len(s), bool)
        top = corners[far][np.argmax(s[far])]
        self._result = mesh, np.asarray(vm, float), np.asarray(u, float)
        mine = mesh.tets[(mesh.tets[:, :4] == top).any(axis=1), :4]
        here = mesh.xyz[mine[mine != top]] - mesh.xyz[top]
        self._balls = [b for b in self._balls if b[0] <= level]
        long = float(np.linalg.norm(here, axis=1).mean())
        self._balls.append((level + 1, *mesh.xyz[top], REACH * long, long / 2))
        return {"s_watch": float(s[far].max()), "s_edge": float(s[near].max()) if near.any() else None,
                "s_max": float(s.max()), "u_max": float(np.linalg.norm(u, axis=1).max()), "all_near": int(near.all()),
                "load_size": size, "nodes": len(mesh.xyz), "n_elem": len(mesh.tets)}

    def _ansys(self, m, mesh: mesher.Mesh, force: np.ndarray):
        mat, n = self.setup.material, len(mesh.xyz)
        self.work.mkdir(parents=True, exist_ok=True)
        model = self.work / "model.cdb"
        model.write_text(model_text(mesh, mat.E, mat.nu, self.setup.fixed, force), encoding="ascii")
        m.clear()
        m.input(str(model))
        m.prep7()
        if (m.mesh.n_node, m.mesh.n_elem) != (n, len(mesh.tets)):
            raise CaseError("Ağ ANSYS'e eksik aktarıldı; sonuç güvenilir olmazdı, hesap durduruldu.")
        m.finish()
        m.slashsolu()
        m.antype("STATIC")
        m.solve()
        m.finish()
        m.post1()
        try:
            m.set("LAST")
            m.graphics("FULL")  # nodal averages from every element, not only the visible ones
            m.allsel()
            vm = np.asarray(m.post_processing.nodal_eqv_stress(), float)
            u = np.asarray(m.post_processing.nodal_displacement("ALL"), float)
            m.nsel("S", "D", "U", -1, 1)
            reaction = [float(np.sum(m.get_array("NODE", "", "RF", f"F{a}"))) for a in "XYZ"]
            m.allsel()
        finally:
            m.finish()
        if len(vm) != n or len(u) != n:
            raise CaseError("ANSYS bütün düğümlerin sonucunu vermedi; sonuç gösterilmiyor.")
        return vm, u, reaction

    def plastic(self, m, mesh, force, curve, strain: float, watched, u0: float, end: int | None, tell):
        """The part beyond its yield (simlink/part/beyond.py)."""
        from simlink.part.beyond import solve_path
        mat = self.setup.material
        return solve_path(m, self.work, mesh, mat.E, mat.nu, mat.sy, self.setup.fixed, force, curve, strain, watched, u0, end, self.stop, tell)

    def save_scene(self, mapdl, p: dict, folder, index: int) -> str:
        mesh, vm, u = self._result
        name = scene3d.scene_name(index)
        scene3d.write(Path(folder) / name, mesh.xyz, {10: mesh.tets[:, :4]}, [(0, None)], lambda _: (u, {"vonmises": vm}),
                      kinds=("vonmises", "deform"), shape="solid")
        return name


def model_text(mesh: mesher.Mesh, E: float, nu: float, fixed: list[int], force: np.ndarray) -> str:
    """The whole model as MAPDL input: SOLID187, the mesh, zero displacement on the fixed faces, nodal forces."""
    n, k = len(mesh.xyz), len(mesh.tets)

    def num(v):  # e21.13e3
        a = f"{v:.13E}"
        return (a[:-2] + "0" + a[-2:] if a[-4] == "E" else a).rjust(21)

    out = ["/PREP7", "ET,1,187", f"MP,EX,1,{E:.10g}", f"MP,PRXY,1,{nu:.10g}", f"NBLOCK,6,SOLID,{n},{n}", "(3i9,6e21.13e3)"]
    out += [f"{i:9d}{0:9d}{0:9d}{num(x)}{num(y)}{num(z)}" for i, (x, y, z) in enumerate(mesh.xyz.tolist(), 1)]
    out += ["N,R5.3,LOC,-1,", f"EBLOCK,19,SOLID,{k},{k}", "(19i9)"]
    head = "".join(f"{v:9d}" for v in (1, 1, 1, 1, 0, 0, 0, 0, 10, 0))
    for i, e in enumerate((mesh.tets + 1).tolist(), 1):
        out.append(head + f"{i:9d}" + "".join(f"{v:9d}" for v in e[:8]))
        out.append("".join(f"{v:9d}" for v in e[8:]))
    out.append("       -1")
    held = np.unique(np.concatenate([mesh.faces[i].ravel() for i in fixed]))
    out += [f"D,{i + 1},ALL,0" for i in held.tolist()]
    out += [f"F,{i + 1},F{a},{force[i, j]:.12g}" for j, a in enumerate("XYZ") for i in np.nonzero(force[:, j])[0].tolist()]
    return "\n".join([*out, "FINISH"]) + "\n"
