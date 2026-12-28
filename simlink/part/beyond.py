"""Akmadan sonrası: the part that passed its yield, loaded with a plastic material, let go again, then loaded until it gives way.

Small displacements, one material curve for the whole part: the one of the tensile test, or none, and then it does not harden.
The answer lies beside the elastic result in its run folder."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from simlink import scene3d
from simlink.part.template import AWAY, PartTemplate, model_text
from simlink.templates.base import CaseError

NAME, SCENE = "akma_sonrasi.json", "akma_sonrasi_scene.json"
STRAIN = 0.05  # plastic strain that counts as too much, as EN 1993-1-5 Annex C has it for the principal strain
MOST = 4.0  # times the load; past it: "more than"
STEPS = 40  # load steps of the search
WARNINGS = 99_999_999  # of one solve, the most ANSYS takes: at its own 10,000 it closes, and a part near its collapse gives more
MAX_NODES = 120_000  # of the second mesh
FAR = 15  # times the elastic move under the load: the part has given way
THIN = 0.3  # of the yielded volume in elements that reach from skin to skin: one layer cannot tell how deep a wall has yielded
WALL = 0.6  # of the wall: the largest element that still leaves two layers in it
DEEP = 0.35, 0.4  # of the wall: the elements of the second mesh where a thin wall yielded on the first, the first of the two that is not too big
CENTRES = 800  # places with such elements: each adds 230 nodes or more, so with more of them the mesh is too big anyway
LOOSE = 3  # times the elastic move under the same load: where the strain limit is passed on the way to collapse
YIELDED = 1e-5  # plastic strain from which a place counts as yielded
# What the second mesh may change in the move and in the load that is carried, in what stays of the move, and in the yielded volume
CLOSE_U, CLOSE_LEFT, CLOSE_PART = 0.05, 0.10, 0.20
COLLAPSE, STRETCH = "collapse", "strain"
BREAKS, YIELDS, ELASTIC = "breaks", "yields", "elastic"
NOTHING = "Parça yükün en küçük adımında bile çözülemedi; akmadan sonrası hesaplanamadı."


@dataclass
class State:
    share: float  # of the load
    u: np.ndarray
    vm: np.ndarray
    ep: np.ndarray


@dataclass
class Loading:
    """What ANSYS gave: the converged states up to the load, the one after it was taken away, and, where it was searched,
    the share of the load the part still carries (None: more than was tried)."""
    states: list[State]
    left: State | None
    limit: float | None
    searched: bool
    by: str | None = None  # what sets the limit: COLLAPSE or STRETCH


def material_lines(m, sy: float, curve: list | None) -> None:
    if curve:
        rows = [(float(e), float(s)) for e, s in curve]
        m.tb("PLAS", 1, 1, len(rows), "MISO")
        for e, s in rows:
            m.tbpt("DEFI", e, s)
    else:
        m.tb("BISO", 1, 1, 2)
        m.tbdata(1, sy, 0)


def solve_path(m, work: Path, mesh, E: float, nu: float, sy: float, fixed: list[int], force: np.ndarray, curve, strain: float,
               watched: np.ndarray, u0: float, end: int | None, stop, tell) -> Loading:
    """One analysis: up to the load, off, on again, and, with `end`, further up until it gives way or `strain`
    is passed at one of the `watched` nodes. `u0`: the largest move under the load if nothing yielded, `end`: the node that makes it."""
    work.mkdir(parents=True, exist_ok=True)
    (work / "model.cdb").write_text(model_text(mesh, E, nu, fixed, force), encoding="ascii")
    m.clear()
    m.run(f"/NERR,,{WARNINGS}")
    m.input(str(work / "model.cdb"))
    m.prep7()
    if (m.mesh.n_node, m.mesh.n_elem) != (len(mesh.xyz), len(mesh.tets)):
        raise CaseError("Ağ ANSYS'e eksik aktarıldı; sonuç güvenilir olmazdı, hesap durduruldu.")
    material_lines(m, sy, curve)
    m.finish()

    def loads(share: float) -> None:
        f = work / "loads.inp"
        f.write_text("\n".join(f"F,{i + 1},F{a},{share * force[i, j]:.12g}" for j, a in enumerate("XYZ") for i in np.nonzero(force[:, j])[0].tolist()) + "\n",
                     encoding="ascii")
        m.input(str(f))

    def step(end: float, sub: tuple[int, int, int]) -> bool:
        stop()
        m.time(end)
        m.nsubst(*sub)
        m.solve()
        return int(m.get_value("ACTIVE", 0, "SOLU", "CNVG")) == 1

    def moved() -> float:
        return float(np.linalg.norm([m.get_value("NODE", end + 1, "U", a) for a in "XYZ"]))

    m.slashsolu()
    m.antype("STATIC")
    m.nlgeom("OFF")
    m.eresx("NO")  # the nodes get the values from inside the elements: no stress above the curve
    m.outres("ALL", "NONE")
    for item in ("NSOL", "STRS", "EPPL"):
        m.outres(item, "ALL")
    m.autots("ON")
    m.kbc(0)
    m.ncnv(2)  # a load that is not carried ends the analysis, not ANSYS
    # Without hardening it may "converge" at any distance: a move that no longer has to do with bending is a collapse too.
    away = max(FAR * u0, 0.02 * float(np.linalg.norm(np.ptp(mesh.xyz, axis=0))))
    whole, search, end_was = False, end is not None, 0.0
    ends: list[tuple[float, float, float]] = []  # (time, share at its start, share at its end) of every load step
    m.ignore_errors = True  # a load the part cannot carry ends in errors; whether it converged is asked
    try:
        tell("load")
        ends.append((1.0, 0.0, 1.0))
        went = held = step(1.0, (12, 60, 8))
        if held:
            tell("release")
            m.allsel()
            m.fdele("ALL", "ALL")
            ends.append((2.0, 1.0, 0.0))
            if not step(2.0, (1, 20, 1)):
                raise CaseError("Yük kaldırılırken çözüm yakınsamadı; akmadan sonrası gösterilmiyor.")
        if held and search:
            tell("limit")
            loads(1.0)
            ends.append((3.0, 0.0, 1.0))
            went, before = step(3.0, (1, 20, 1)), 1.0
            was, by_now = moved(), 0.25  # smaller steps the softer the part has become
            while went and before < MOST and was <= away and len(ends) < STEPS:
                share = min(before + by_now, MOST)
                loads(share)
                ends.append((len(ends) + 1.0, before, share))
                went = step(ends[-1][0], (1, 8, 1))
                now = moved() if went else was
                soft = (now - was) / (share - before) / u0 if u0 > 0 else 1.0
                was, before, by_now = now, share, 0.5 if soft < 1.3 else 0.25 if soft < 2 else 0.1 if soft < 4 else 0.03
            whole, end_was = went and before >= MOST, was
    finally:
        m.ignore_errors = False
    m.finish()

    def share_at(t: float) -> float:
        k = min(int(np.ceil(t - 1e-9)), len(ends)) - 1
        _, a, b = ends[k]
        return a + (b - a) * (t - k)

    m.post1()
    try:
        m.graphics("FULL")
        m.allsel()
        states, left, limit, by = [], None, 0.0, None

        def carried(share: float, u: np.ndarray, ep: np.ndarray) -> bool:
            """Counts this state, unless the part had given way in it or before."""
            nonlocal limit, by
            if len(u) != len(mesh.xyz) or not np.isfinite(u).all() or not np.isfinite(ep).all():
                raise CaseError("ANSYS bütün düğümlerin sonucunu vermedi; sonuç gösterilmiyor.")
            if by is None and (_size(u) > away or ep[watched].max() > strain):
                by = COLLAPSE if _size(u) > min(away, LOOSE * u0 * share) else STRETCH
            if by is None:
                limit = share
            return by is None

        for i in range(1, m.post_processing.nsets + 1):
            stop()
            m.set(nset=i)
            if int(m.get_value("ACTIVE", 0, "SET", "SBST")) == 999999:  # the one that did not converge
                continue
            t = float(m.get_value("ACTIVE", 0, "SET", "TIME"))
            ep = np.asarray(m.post_processing.nodal_plastic_eqv_strain(), float)
            if t > 2 + 1e-9:
                if t > 3 + 1e-9 and not carried(share_at(t), np.asarray(m.post_processing.nodal_displacement("ALL"), float), ep):
                    break
                continue
            s = State(share_at(t), np.asarray(m.post_processing.nodal_displacement("ALL"), float), np.asarray(m.post_processing.nodal_eqv_stress(), float), ep)
            if not all(len(a) == len(mesh.xyz) and np.isfinite(a).all() for a in (s.u, s.vm, s.ep)):
                raise CaseError("ANSYS bütün düğümlerin sonucunu vermedi; sonuç gösterilmiyor.")
            if t > 1 + 1e-9:
                left = s if t > 2 - 1e-9 else left
                continue
            if carried(s.share, s.u, ep):
                states.append(s)
    finally:
        m.finish()
    if not states:
        raise CaseError(NOTHING)
    if by is None and (not went or search and end_was > away):
        by = COLLAPSE
    return Loading(states, left, None if whole and by is None else limit, search or by is not None, by)  # a limit without `by`: at least that much


def yielded(mesh, ep: np.ndarray) -> float:
    """The share of the part's volume with a lasting strain, %."""
    c = mesh.tets[:, :4]
    x = mesh.xyz[c]
    v = np.abs(np.linalg.det(x[:, 1:] - x[:, :1]))
    return float(100 * (v * (ep[c] > YIELDED).mean(axis=1)).sum() / v.sum())  # an element counts by its yielded corners


def one_layer(mesh, where: np.ndarray) -> float:
    """The share, by volume, of the elements with a corner in `where` (nodes) that have all their corners on the surface of the part."""
    c = mesh.tets[:, :4]
    sides, count = np.unique(np.sort(np.concatenate([c[:, k] for k in ([0, 1, 2], [0, 1, 3], [1, 2, 3], [0, 2, 3])]), axis=1), axis=0, return_counts=True)
    skin = np.zeros(len(mesh.xyz), bool)
    skin[sides[count == 1]] = True
    x = mesh.xyz[c]
    v = np.abs(np.linalg.det(x[:, 1:] - x[:, :1])) * where[c].any(axis=1)
    return float((v * skin[c].all(axis=1)).sum() / v.sum()) if v.any() else 0.0


def _size(u: np.ndarray) -> float:
    return float(np.linalg.norm(u, axis=1).max())


def numbers(mesh, path: Loading, watched: np.ndarray) -> dict:
    last = path.states[-1]
    return {"share": last.share, "u_max": _size(last.u), "u_left": None if path.left is None else _size(path.left.u),
            "strain": float(last.ep.max()), "strain_away": float(last.ep[watched].max()), "yielded_pct": yielded(mesh, last.ep), "nodes": len(mesh.xyz), "carried": path.limit,
            "one_layer": one_layer(mesh, last.ep > YIELDED)}


def judge(limit: float | None, strain: float) -> str:
    if limit is not None and limit < 1 - 1e-6:
        return BREAKS
    return YIELDS if strain > YIELDED else ELASTIC


def close(a: dict, b: dict) -> bool:
    """The second mesh says the same as the first."""
    def near(x, y, by, small=0.0):
        return (x is None) == (y is None) and (x is None or bool(abs(y - x) <= max(by * abs(y), small)))
    return near(a["u_max"], b["u_max"], CLOSE_U) and near(a["u_left"], b["u_left"], CLOSE_LEFT, 0.001 * b["u_max"]) \
        and near(a["yielded_pct"], b["yielded_pct"], CLOSE_PART, 0.5) and near(a["carried"], b["carried"], CLOSE_U)


def solve(template: PartTemplate, m, folder: Path, curve: list | None, tell=lambda stage: None) -> dict:
    """Two meshes, the second finer around the highest stress, both with two layers of elements through a thin wall that yields, the second with more of them where it yields. What the part carries at most is searched on both and the lower
    one counts: on the first alone it came out 6 % too high in a bracket (validation/random)."""
    t, setup = template, template.setup
    p = {"E": setup.material.E, "nu": setup.material.nu}
    curve = [list(map(float, r)) for r in curve] if curve and float(curve[-1][0]) > 0 else None  # its yield alone says nothing about what comes after
    strain = min(STRAIN, curve[-1][0]) if curve else STRAIN
    bad = t.validate(p)
    if bad:
        raise CaseError(bad)
    tell("load")
    u0 = t.solve(m, p, 0)["u_max"]  # elastic: also where the second mesh has to be finer
    end_at = t._result[0].xyz[np.argmax(np.linalg.norm(t._result[2], axis=1))]
    was = t.first_size
    if one_layer(t._result[0], t._result[1] > setup.material.sy) > THIN:
        _two_layers(t)
    found, meshes = [], []
    for level in (0, 1):
        t.stop()
        if level and t.first_size < was:
            _deeper(t, was, found[0][0].xyz[found[0][1].states[-1].ep > YIELDED])
        if level and not (t.can_mesh(1) and len(t._mesh(1).xyz) <= MAX_NODES):
            break
        mesh = t._mesh(level)
        force, _ = t.forces(mesh)
        held = np.unique(np.concatenate([mesh.faces[i].ravel() for i in setup.fixed]))
        corners = np.zeros(len(mesh.xyz), bool)
        corners[np.unique(mesh.tets[:, :4])] = True
        away = cKDTree(mesh.xyz[held]).query(mesh.xyz)[0] > AWAY * t.part.diagonal
        watched = np.nonzero(corners & away if (corners & away).any() else corners)[0]
        path = t.plastic(m, mesh, force, curve, strain, watched, u0, int(np.argmin(np.linalg.norm(mesh.xyz - end_at, axis=1))), tell)
        if path.limit is not None and path.limit < 1:
            path.left = None
        for s in (*path.states, *([path.left] if path.left else [])):
            s.ep = np.where(corners, s.ep, 0.0)  # as ANSYS does for the stress: midside nodes have none
        found.append((mesh, path, numbers(mesh, path, watched)))
        meshes.append(found[-1][2])
    mesh, path, said = found[-1]
    first = found[0][1]
    limit, by = first.limit, first.by
    if path is not first and path.by is not None and path.limit is not None and (limit is None or path.limit < limit):
        limit, by = path.limit, path.by
    elif path is not first and limit is None and path.limit is not None:
        limit = path.limit  # the first carried all that was tried, the second is only known to carry this much
    if limit is not None and limit < 1 <= (np.inf if path.limit is None else path.limit):
        mesh, path, said = found[0]  # the one that gave way is told about and shown
    out = {"code": judge(limit, said["strain"]), "limit": limit, "limit_by": by, "limit_tried": MOST, **said,
           "settled": len(meshes) > 1 and close(*meshes) and max(q["one_layer"] for q in meshes) <= THIN, "curve": bool(curve), "strain_limit": strain,
           "edge": said["strain"] > strain and said["strain_away"] <= strain,  # beside a fixed face, where no limit is taken from
           "large": said["u_max"] > t.part.volume / t.part.area, "meshes": meshes}
    keep = _frames(path.states)
    frames = [*[(max(1, round(100 * s.share)), s) for s in keep], *([(200, path.left)] if path.left else [])]
    out["top"] = top = frames[len(keep) - 1][0]
    folder = Path(folder)
    scene3d.write(folder / SCENE, mesh.xyz, {10: mesh.tets[:, :4]}, [(i, k) for k, (i, _) in enumerate(frames)],
                  lambda k: (frames[k][1].u, {"vonmises": frames[k][1].vm, "plastic": 100 * frames[k][1].ep}),
                  kinds=("vonmises", "plastic", "deform"), shape="solid", curve=[[float(i), float(i if i <= top else 0)] for i in range(201)])  # the full load is its peak: never left out
    part = folder / (NAME + ".part")
    part.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(part, folder / NAME)
    return out


def _wall(t: PartTemplate) -> float:
    return 2 * t.part.volume / t.part.area


def _deeper(t: PartTemplate, was: float, places: np.ndarray) -> None:
    """The second mesh: smaller elements around the `places` that yielded, and elsewhere as large as for the stress (`was`). Too big: finer everywhere as usual."""
    thin, balls, wall = t.first_size, t._balls, _wall(t)
    centres, left, tree = [], np.ones(len(places), bool), cKDTree(places) if len(places) else None
    for i in range(len(places)):
        if left[i]:
            centres.append(places[i])
            left[tree.query_ball_point(places[i], wall)] = False
    t.first_size = was
    for share in DEEP if 0 < len(centres) <= CENTRES else ():
        t._balls = [*balls, *((1, *map(float, c), 1.5 * wall, share * wall) for c in centres)]
        t._meshes.clear()
        if t.can_mesh(1) and len(t._mesh(1).xyz) <= MAX_NODES:
            return
    t.first_size, t._balls = thin, balls
    t._meshes.clear()


def _two_layers(t: PartTemplate) -> None:
    """Smaller elements everywhere, unless that mesh is too big: then it stays as it was, and the result says that it is rough."""
    was = t.first_size
    t.first_size = min(was, WALL * _wall(t) / t.part.diagonal)
    t._meshes.clear()
    if not (t.can_mesh(0) and len(t._mesh(0).xyz) <= MAX_NODES):
        t.first_size = was
        t._meshes.clear()


def _frames(states: list[State], most: int = 7) -> list[State]:
    """The last one and some before it, at different whole per cents: enough for the slider."""
    by = {round(100 * s.share): s for s in states}
    keys = sorted(by)
    pick = sorted({keys[round(i)] for i in np.linspace(0, len(keys) - 1, min(most, len(keys)))})
    return [by[k] for k in pick]


def read(folder: Path) -> dict | None:
    try:
        return json.loads((Path(folder) / NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def curve_of(material, setup_material) -> list | None:
    """The hardening table of the loaded tensile test, when the part's E, ν and yield are its own (typed to six digits)."""
    m = setup_material
    if material is None or m.sy is None or not material.table.iloc[-1, 0] > 0 or not all(abs(a - b) <= 1e-5 * abs(b) for a, b in ((m.E, material.E), (m.nu, material.nu), (m.sy, float(material.table.iloc[0, 1])))):
        return None
    return [[float(e), float(s)] for e, s in material.table.to_numpy()[:, :2]]
