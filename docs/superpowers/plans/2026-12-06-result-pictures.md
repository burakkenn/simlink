# Sonuç Görüntüleri Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every "tamam" case saves ANSYS-like contour PNGs into its run folder, and the UI shows them in a "Görüntüler" card.

**Architecture:** A pure PyVista renderer (`simlink/pictures.py`) turns a 2D mesh + nodal values into a PNG (mirrored plate / revolved 3D specimen). Each template gets `save_pictures(mapdl, p, folder, index) -> dict[key, filename]` that pulls mesh/values from PyMAPDL and calls the renderer. The runner calls it after a successful fine solve; failures never cost the case. The API serves PNGs from the current job folder; a Svelte card shows them.

**Tech Stack:** Python 3, PyMAPDL 0.74, PyVista 0.49 (off-screen), FastAPI, Svelte 5, vitest, Playwright.

**Spec:** `docs/superpowers/specs/2026-12-06-result-pictures-design.md`

## Global Constraints
- File names: `case_{index:03d}_{key}.png`, keys `vonmises`, `deform`, `plastic`.
- Plate pictures: `vonmises`, `deform`. Tensile pictures: `vonmises`, `plastic`, `deform`.
- Labels (Turkish, shown in UI and as the colour-bar title): `vonmises` → "von Mises gerilmesi (MPa)", `plastic` → "Eşdeğer plastik şekil değiştirme (-)", `deform` → "Toplam yer değiştirme (mm)".
- Colour map: `jet`, 9 discrete bands (`n_colors=9`), white background, 1400×800 px.
- A picture error never changes a case's status, outputs or flags.
- Never modify MaterialFit. pyvista goes into `requirements.txt`.
- UI copy Turkish.

## Review Focus
- Picture endpoint path traversal (`../`, absolute names, other folders) → 404, never a file outside the job folder.
- A study of N cases with one picture failure → other cases still get pictures; failed one shows "Görüntü yok".
- Switching template while a finished run of the other template is shown → card hidden (follows `mine`).
- Stopped run → finished cases' pictures still shown.
- Two runs in a row → browser must not show the previous run's image (URL carries the folder name).

---

### Task 1: Pure renderer

**Files:**
- Create: `simlink/pictures.py`
- Test: `tests/test_pictures.py`
- Modify: `requirements.txt` (add `pyvista`)

**Interfaces:**
- Produces:
  - `LABELS: dict[str, str]` (Global Constraints labels).
  - `render(grid: pv.UnstructuredGrid, values: np.ndarray, path: Path, label: str, *, mirror: tuple[str, ...] = (), revolve: bool = False) -> None` — `values` is one value per grid point; mirror axes from `"x"`, `"y"` reflect about the plane through the origin (values attached as point data before reflecting); `revolve=True` mirrors about y first if `"y"` in mirror, then extracts the surface and `extrude_rotate` 270° about the y axis (cut-away so the inside shows), camera tilted (azimuth 30, elevation 20); otherwise `view_xy` with the camera fitted to the body.
  - `synthetic_grid(nx=20, ny=10, w=10.0, h=5.0) -> pv.UnstructuredGrid` — flat quad grid in XY (used by tests and the fake ANSYS).

- [ ] **Step 1: Write failing tests** — `test_render_writes_png` (synthetic grid, values = x coordinate, file exists, PNG magic `b"\x89PNG"`, size 1400×800 via PIL-free check of IHDR bytes 16–24), `test_render_mirror_and_revolve` (both variants write a PNG), `test_render_rejects_wrong_length` (values length ≠ n_points → `ValueError`).
- [ ] **Step 2:** `pytest tests/test_pictures.py -v` → FAIL (module missing).
- [ ] **Step 3:** Implement. Plotter `off_screen=True`, `smooth_shading=True` for revolve, scalar bar title = label, `n_colors=9`.
- [ ] **Step 4:** `pytest tests/test_pictures.py -v` → PASS.
- [ ] **Step 5:** Commit `feat: off-screen contour renderer`.

### Task 2: Template hooks (ANSYS side)

**Files:**
- Modify: `simlink/pictures.py`, `simlink/templates/plate.py`, `simlink/templates/tensile.py`
- Test: `tests/test_plate.py`, `tests/test_tensile.py` (new `@pytest.mark.mapdl` tests)

**Interfaces:**
- Consumes: Task 1 `render`, `LABELS`.
- Produces:
  - `pictures.from_mapdl(mapdl, kind: str) -> tuple[pv.UnstructuredGrid, np.ndarray]` — inside POST1 with the wanted set active; grid = `mapdl.mesh.grid.copy()`; values mapped to grid points through `grid["ansys_node_num"]` and `mapdl.mesh.nnum` (`np.searchsorted`). `vonmises` → `nodal_eqv_stress()`, `plastic` → `nodal_plastic_eqv_strain()`, `deform` → norm of `nodal_displacement("ALL")`, and the grid points are moved by the displacement (plate: scaled so the largest move is 5 % of the largest body size; tensile: true scale).
  - `PlateTemplate.save_pictures(mapdl, p, folder: Path, index: int) -> dict[str, str]` — POST1, `SET,LAST`, mirror `("x","y")`.
  - `TensileTemplate.save_pictures(...)` — same, mirror `("y",)`, `revolve=True`, active set = `self.picture_set` (set number of the last point kept by `_outputs`; `_post` records the set number of every curve point).
  - Both return `{key: filename}` for pictures written; each picture in its own try, a failing one is skipped.

- [ ] **Step 1:** Tests `test_plate_pictures` / `test_tensile_pictures` (mapdl marker): solve fine level, call `save_pictures(m, p, tmp_path, 1)`, assert returned keys equal the Global Constraints lists and each file exists > 10 kB. Non-ANSYS test `test_tensile_picture_set_is_last_kept_point` with a fake curve/sets list through `_outputs`.
- [ ] **Step 2:** Run → FAIL (attribute missing).
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** `SIMLINK_MAPDL=1 pytest -m mapdl tests/test_plate.py tests/test_tensile.py -v` (VPN) → PASS; look at the PNGs.
- [ ] **Step 5:** Commit `feat: templates save contour pictures`.

### Task 3: Runner, fake ANSYS, API

**Files:**
- Modify: `simlink/runner.py`, `webapi/serialize.py`, `webapi/fake.py`, `webapi/main.py`
- Test: `tests/test_runner.py`, `tests/test_api.py`

**Interfaces:**
- Consumes: `save_pictures` from Task 2.
- Produces:
  - `CaseResult.pictures: dict[str, str] = {}`; runner calls `template.save_pictures(mapdl, p, folder, i)` right after `_solve_case` returns status "tamam" (if the template has it); any exception → `{}`.
  - `case_json` adds `"pictures"`.
  - `FakeSolve.save_pictures` renders `synthetic_grid` values for the template's keys (plate 2, tensile 3) — no ANSYS.
  - `GET /api/run/picture/{name}` → PNG from current job folder; `name` must match `^case_\d{3}_[a-z]+\.png$` and exist, else 404 `ApiError(..., "run", 404)`.

- [ ] **Step 1:** Tests: `test_pictures_saved_for_ok_cases_only` (stub template with `save_pictures` recording calls: called for "tamam", not for "geçersiz"/"yakınsamadı"), `test_picture_failure_keeps_case` (stub raises → status "tamam", pictures `{}`), `test_fake_run_serves_pictures` (API fake run of 2 plate cases → each row has 2 pictures, GET returns `image/png`), `test_picture_endpoint_rejects_bad_names` (`..%2Fresults.csv`, `results.csv`, `case_001_x.png` missing → 404).
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement; add `pictures: Record<string,string>` to `CaseRow` in `web/src/lib/api.ts`.
- [ ] **Step 4:** `pytest -q` → all pass.
- [ ] **Step 5:** Commit `feat: runner keeps pictures, API serves them`.

### Task 4: "Görüntüler" card

**Files:**
- Create: `web/src/components/PicturesCard.svelte`
- Modify: `web/src/lib/view.ts`, `web/src/lib/api.ts`, `web/src/App.svelte`
- Test: `web/src/lib/view.test.ts`, `web/e2e/smoke.spec.ts`

**Interfaces:**
- Produces:
  - `pictureUrl(folder: string, name: string): string` → `/api/run/picture/${name}?run=${encodeURIComponent(folder)}`.
  - `caseLabel(rows: CaseRow[], i: number): string` → `"Durum ${i+1}"` plus ` — k=v` for every param that differs between rows (e.g. `Durum 2 — d=15`); single row → `"Durum 1"`.
  - `PICTURE_LABELS` same text as backend `LABELS` without the unit.
- Card: in App left column after ChartPanel, shown when `rows.some(r => Object.keys(r.pictures ?? {}).length)`. Select (one option per row, rows without pictures disabled), tab buttons per key the selected row has, `<img alt=label>`; click opens an overlay (`role="dialog"`, Esc/click closes) with the full image. Default selection: first row with pictures.

- [ ] **Step 1:** vitest tests for `pictureUrl`, `caseLabel`; e2e: plate sweep test asserts `img[alt^="von Mises"]` visible and natural width > 0; tensile test asserts 3 tabs.
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement; `npm run build`.
- [ ] **Step 4:** `npm test`, `npm run e2e` → PASS.
- [ ] **Step 5:** Commit `feat: Görüntüler card`.

### Task 5: Real-ANSYS check
- [ ] Start SimLink with real ANSYS (VPN), run a 3-case plate sweep and the tensile sample; screenshot the card; send to user. Full `pytest` + `SIMLINK_MAPDL=1 pytest -m mapdl`.
