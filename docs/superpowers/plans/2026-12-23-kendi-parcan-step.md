# Kendi parçan (STEP) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans (native, in this session). Steps use checkbox syntax.

**Goal:** open a STEP part, tap faces to fix and load it, solve it in ANSYS, and show the stresses on the part.

**Architecture:** `simlink/part` reads and meshes with Gmsh in a separate process and solves with MAPDL behind the existing `Template` interface, so `runner` drives the meshes and the run folder. The part has its own job, API routes, page store and 3D stage; the specimens' store and stage never see a part.

**Tech Stack:** Gmsh 5, NumPy/SciPy, PyMAPDL, FastAPI, Svelte 5, three 0.180.

**Spec:** `docs/superpowers/specs/2026-12-23-kendi-parcan-step-design.md`

## Changes to the spec found while reading the code
- The part gets its own job and routes (`/api/part/run`, `/stop`, `/refine`, `/scene`, `/runs/open`) in place of the shared ones: the specimens' page treats every run on the shared routes as one of its four templates. Only one of the jobs may run at a time.
- Pressure is integrated over the curved 6-node triangles here and applied as nodal forces, in place of SURF154: the same consistent load, testable without ANSYS and with one path for force and pressure.
- Two halves of one hole (many CAD programs split cylinders) are one face to tap.

## Global Constraints
- `gmsh>=5.0,<6`, imported only in `simlink/part/mesher.py`; SimLink opens without it.
- Units mm, N, MPa. Stress only from corner nodes. At most 300 000 nodes, four meshes, change limit 2 %.
- Watched value: largest von Mises farther than 4 % of the diagonal from the fixed faces. First size: diagonal / 25.
- Verdict sentences exactly as in the spec's table. Texts Turkish in the code, English in `i18n/en.json`.
- Tests write nothing to the user's folders; no picture is opened in the main chat; `master` stays usable.

## Review Focus
1. A split hole selected by one tap loads or fixes both halves (Task 1).
2. A file in inches comes out in mm (Task 1).
3. Pressure inside a closed hole has no resultant and still passes the balance check (Task 2).
4. Another STEP file opened after a selection drops the old faces and result (Task 6).
5. Durdur during meshing or between meshes ends the run and leaves SimLink usable (Task 4).

### Task 1: reading and meshing
**Files:** `simlink/part/__init__.py`, `simlink/part/mesher.py`, `tests/test_part_mesher.py`, `requirements.txt`, `pyproject.toml`
**Produces:** `read_part(step: Path, work: Path, stop=None) -> Part`; `mesh_part(step, work, size, curvature, balls, stop=None) -> Mesh`; `PartError(ValueError)`; `Part(size, volume, area, faces, points, tris, tri_face)`, `Face(id, tags, kind, label, area, normal|None, radius|None, center)`; `Mesh(xyz, tets, faces: dict[int, ndarray n×6])`, faces turned outward, ids grouped as in `Part`.
- [ ] Tests: bracket has the right volume, a Ø9 hole labelled `Delik Ø9 mm`, plane sizes; inch file ×25.4; split cylinder is one face; two solids, a surface-only file, a text file and an oversized file raise `PartError`; mesh: every tet positive, face normals integrate to zero, face areas match; `stop` ends the process.
- [ ] Implement, run, commit.

### Task 2: loads, verdict, template
**Files:** `simlink/part/loads.py`, `simlink/part/verdict.py`, `simlink/part/template.py`, `simlink/runner.py`, `tests/test_part_loads.py`, `tests/test_part_template.py`
**Produces:** `nodal_forces(mesh, loads) -> (n×3, magnitude)`; `judge(row, yield_) -> code`; `Setup(material, fixed, loads)`; `PartTemplate(step, part, setup, name, digest)`; optional `template.can_mesh(level) -> bool` read by `runner`.
- [ ] Tests: total force exact, pressure on a plane = p × A, in a hole ≈ 0 with magnitude p × A; every line of the verdict table; a too big next mesh stops with `ağ yetersiz`; validation messages.
- [ ] Implement, run, commit.

### Task 3: real ANSYS
**Files:** `validation/part_check.py`, `tests/test_part_mapdl.py` (marker `mapdl`)
- [ ] Plate, beam, R3 corner, sharp corner, pressure and hole pressure, with the limits of the spec; commit.

### Task 4: API, history, stand-in
**Files:** `webapi/part.py`, `webapi/main.py`, `webapi/jobs.py`, `webapi/fake.py`, `webapi/settings.py`, `simlink/history.py`, `tests/test_part_api.py`
**Produces:** routes above; `POST /api/part/open` → `{id, name, size, volume, faces, points, tris, tri_face}`; setting `bay: "own" | "ready"`; `StopRequested` becomes a `BaseException`, so the per-case catch lets it through.
- [ ] Tests: open → run → scene → history → reopen; busy in both directions; stop; missing Gmsh; changed file; commit.

### Task 5: 3D
**Files:** `web/src/part/sign.ts`, `letters.ts`, `partStage.ts`, `PartStage.svelte`, tests
- [ ] The file with the raised letters; the part with tinted faces, arrows, tags, result colours; hit test by face; commit.

### Task 6: screens
**Files:** `web/src/part/api.ts`, `store.svelte.ts`, `words.ts`, `PartScreen.svelte`, `SetupPanel.svelte`, `MaterialPage.svelte`, `PartResult.svelte`, `PartMesh.svelte`; `App.svelte`, `TopStrip.svelte`, `HistoryCard.svelte`, `i18n/en.json`, tests
- [ ] As approved in the preview; the bay not chosen is entirely off the screen; commit.

### Task 7: browser tests
**Files:** `web/e2e/part.spec.ts`
- [ ] Open, tap, load, material, solve, result, back, history, off-screen bays, phone width; all old tests pass; commit.

### Task 8: finish
- [ ] Codex check, whole-branch review, both READMEs and photos, merge to master, push, tell the user.
