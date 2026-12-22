# SimLink Yeni Arayüz Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace SimLink's card layout with a floating 3D specimen that carries the real ANSYS result, every other feature one row away.

**Architecture:** After a solve, Python writes one extra file per case (`case_001_3d.json`): surface mesh plus displacements
and nodal values for up to 12 saved ANSYS steps. A framework-free three.js module (`web/src/stage/`) draws either the
parametric shape (before a solve) or that file (after). The Svelte stores, API calls and card logic stay; cards move into
panel pages around the stage.

**Tech Stack:** Python 3.14, PyMAPDL, PyVista, FastAPI; Svelte 5, TypeScript, Vite, three 0.180.0 (bundled, works offline), vitest, Playwright (msedge).

**Spec:** `docs/superpowers/specs/2026-12-22-yeni-arayuz-design.md` (previews in `img/2026-12-22-yeni-arayuz-*.png`, motion reference in `2026-12-22-yeni-arayuz-demo.html`)

## Global Constraints

- Branch `yeni-arayuz`; `master` stays usable. No push or merge without the user's explicit word. The repo is public.
- Only ANSYS values are ever coloured onto the specimen. Never port the demo's formulas (`F`, `u`, `kirsch`, `eng`).
- A failed 3D export never costs results or PNGs. Report output is unchanged.
- Store names and API routes that exist today keep their names and behaviour; numbers on screen equal today's.
- Every new Turkish string gets an entry in `i18n/en.json`. READMEs stay paired. CRLF files keep CRLF.
- Colours, bands, main sizes and copy: exactly as in the spec.
- Fake servers set `SIMLINK_OUT_ROOT`, so tests never write into the user's `Documents\SimLink\runs`.
- Checks after each task: `.venv/Scripts/python.exe -m pytest -q`; in `web/`: `npx vitest run`, `npx svelte-check --threshold error`,
  `npx vite build`; after UI tasks `npx playwright test --trace off --reporter=line`.
- Any screen not covered by the six previews is shown to the user as a PNG before it is coded.

## Review Focus

1. Old run without `_3d.json` opened from Geçmiş: PNG shows, no empty stage (Task 5).
2. Size changed after a solve: colours leave, result is not shown on the new shape (Task 5).
3. Sweep with several cases: the case picker switches curve, 3D and numbers together (Task 5).
4. WebGL unavailable or context lost: every control still works, PNG replaces the 3D result (Task 2).
5. Mesh refined after a solve: the browser must not keep the coarser mesh's 3D file (Task 1).

---

### Task 1: Real ANSYS result as 3D data

**Files:** Create `simlink/scene3d.py`, `tests/test_scene3d.py`. Modify `simlink/runner.py` (`CaseResult`, `_pictures` callers),
`simlink/templates/tensile.py`, `simlink/templates/plate.py`, `simlink/history.py`, `webapi/serialize.py`, `webapi/main.py`, `webapi/fake.py`, `web/src/lib/api.ts`.

**Interfaces — Produces:**
- `frame_sets(sets: list, curve: list, n: int = 12) -> list[tuple[int, int]]`: (curve index, result set) pairs, evenly spaced, always containing the force peak and the last kept point.
- `save(mapdl, sets, folder: Path, index: int, *, kinds, shape: Literal["revolve","solid","plane"], mirror=(), thickness=None) -> str | None`: file name, or None on any failure.
- File: `{"v":1,"shape","thickness","n_points","tris","edges","points","kinds","max":{kind: float},"frames":[{"i": curve index,"u","vonmises","plastic","deform"}]}`. Arrays are base64 little-endian float32 / uint32. `edges` = boundary segments of a 2D section, empty for `solid`.
- `CaseResult.scene: str | None`; JSON field `scene`; `GET /api/run/scene/{name}?run=&v=` (gzip, `no-store`, same folder check as `run_picture`).

- [ ] Tests first: `test_frame_sets_keep_peak_and_end`; `test_frame_sets_short_curve_uses_all`; `test_frame_sets_skip_missing_sets` (None entries never chosen); `test_values_follow_node_numbers` (shuffled `ansys_node_num` gives values on the right points; missing node → None); `test_plane_mirror_keeps_values` (quarter → whole, max unchanged); `test_failed_export_keeps_result` (raising fake: status `tamam`, PNGs present, `scene is None`); API: other run's folder → 404; `test_refine_rewrites_scene`; history: with file → `scene` set, without → None.
- [ ] Run them, expect failures; implement. Reuse the node ordering in `pictures.from_mapdl`. Mirroring happens in Python; revolving and extruding in the browser. Plate exports one frame (linear).
- [ ] Fake ANSYS writes a scene of the right `shape` with 4 frames.
- [ ] Real ANSYS check (VPN on; ask the user first): notched AP50 r 3.18, round, flat, plate. `max.vonmises` of the last frame equals the PNG's bar top within 0.5 %. Record export time and file size; if above 20 s or 8 MB, lower the frame count for that template.
- [ ] Commit `feat: ANSYS result as 3D data`.

### Task 2: The stage (3D module)

**Files:** Create `web/src/stage/{stage,shapes,result,motion,shading}.ts`, `Stage.svelte`, and tests `shapes.test.ts`, `result.test.ts`, `motion.test.ts`. Modify `web/package.json` (`three` 0.180.0, `@types/three`).

**Interfaces — Consumes:** Task 1 file. **Produces:**
- `profile(key, params): {y: number[]; r: number[]}` for round and notched; `plateShape(params)`; `flatShape(params)`.
- `decodeScene(json): Scene3D`; `frameAt(scene, x: number): {a: number; b: number; f: number}` where x is a fractional curve index; frames are blended linearly.
- `class Stage { constructor(canvas); setSpecimens(list); select(key, mode: 'pick'|'sizes'|'result'); setParams(key, params); setResult(scene | null, kind); setLoad(x); setCut(on: boolean); destroy(); readonly ok: boolean }`.

- [ ] Tests first: notched profile has radius `d/2` at y=0 and `D/2` outside the notch; round profile reaches `Dg/2`; U-shaped notch when r is smaller than the depth; `frameAt` clamps and hits exact frames; spring settles and `calm` jumps straight to the target.
- [ ] Implement from the demo's float, drag, zoom, band shader and shadow. Result meshes: `revolve` = boundary edges turned 360°, or 270° plus two section faces when `setCut(true)` ("İçini göster"); `plane` = extruded by thickness; `solid` as is.
- [ ] `ok` is false when no WebGL context can be made or it is lost; `Stage.svelte` then renders its `fallback` snippet.
- [ ] Playwright on fake ANSYS: canvas is not blank, arrow keys turn the specimen, no console errors.
- [ ] Commit `feat: 3D stage`.

### Task 3: New look and "Seç"

**Files:** Modify `web/src/styles/tokens.css`, `base.css`, `App.svelte`, `TopStrip.svelte`, `lib/store.svelte.ts`. Create `web/src/components/PickScreen.svelte`.

**Interfaces — Produces:** `app.view: 'pick' | 'sizes' | 'result'`, `app.page: PageKey | null` with `PageKey = 'more'|'compare'|'crack'|'sweep'|'mesh'|'table'|'inverse'`; `app.openPage(k)`, `app.closePage()`. A finished run sets `view='result'`; `selectTemplate` keeps results of the same template.

- [ ] Store tests: run finishes → `result`; other template → `sizes`; Escape order: page → view → pick.
- [ ] Build the bar (Malzeme, Simülasyon, Geçmiş, TR/EN, theme, job status) and preview 1; specimens are real buttons with visible focus; Yuvarlak/Yassı calls `setModelShape`.
- [ ] e2e: pick each specimen by mouse and by keyboard; both themes. Commit `feat: pick screen`.

### Task 4: "Ölçüler" and its row pages

**Files:** Create `web/src/components/{SizesPanel,SizeSlider,RowLink,PanelPage}.svelte`, `lib/mainSizes.ts`. Modify `ParamsCard`, `CompareCard`, `FractureCard`, `SweepCard`, `MaterialSummary`, `RunCard` to lose their card frame and heading.

**Interfaces — Produces:** `MAIN_SIZES: Record<TemplateKey, string[]>` (spec values); `sliderRange(spec, value): [number, number]` (template limits narrowed to 0.4–2.5 × the default, widened to include the current value); `rowState(key, app): string` for the short text on the right of a row.

- [ ] Tests first: `sliderRange` contains an out-of-range typed value; every template parameter is either main or in "Diğer ölçüler"; `rowState` for off, on, loaded tests and errors.
- [ ] An error inside a closed row shows on the row in red and Çöz explains it, as today.
- [ ] Çöz, Durdur, progress, VPN note and the "malzeme yok" message keep today's rules and copy.
- [ ] e2e: today's params, sweep, compare and fracture scenarios pass through the rows. Commit `feat: sizes panel`.

### Task 5: "Sonuç" on the specimen

**Files:** Create `web/src/components/{ResultPanel,ResultCurve,KindSwitch}.svelte`, `lib/verdict.ts`. Modify `ChartPanel`, `MeshCard`, `ResultsTable`, `InverseCard`, `PicturesCard` (fallback only).

**Interfaces — Consumes:** `Stage.setResult/setLoad`, `CaseRow.scene`. **Produces:** `verdict(row, templateKey): string`, one sentence from existing outputs, e.g. `Tepe kuvvet 24,13 kN. Test ortalamasından %0,75 farklı.`

- [ ] Tests first: `verdict` with and without a reference, with a partial curve and with flags (a flagged result never reads as fine).
- [ ] The scrubber moves over curve points; colours come from the nearest saved ANSYS frames; the scale's top is `max[kind]`.
- [ ] The full Plotly chart stays available from the curve ("Grafiği büyüt"), with test curves, crack marks and the Geçmiş overlay.
- [ ] Changing a size or material clears colours and goes back to the plain shape; "Sonuca dön" reappears only when inputs match the solved ones.
- [ ] e2e: Review Focus 1–3; plate shows "uzama büyütülerek gösterilir"; refine button and report still work. Commit `feat: result screen`.
- [ ] Show the user real screenshots here and wait for their word before Task 6.

### Task 6: Geçmiş drawer

**Files:** Modify `HistoryCard.svelte`; create `Silhouette.svelte`.

- [ ] List as in preview 5; focus moves into the drawer and back; Aç and Karşılaştır keep today's rules (same template only, no refine on old runs).
- [ ] e2e: open an old run without 3D (PNG), open one with 3D, compare, "Son çözüme dön". Commit `feat: history drawer`.

### Task 7: Malzeme

**Files:** Modify `web/src/material/MaterialStep.svelte`, its `TopStrip`, `ChartPanel`, `RangeControl`, `Results`, `Specimens`, `SpecimenInfo`, `AnsysBox`; create `material/lib/rangeDrag.ts`.

**Interfaces — Produces:** `dragRange(range, handle: 'lo'|'hi', stress: number, max: number): [number, number]` (never crosses, whole MPa).

- [ ] Tests first: handles never cross; the value clamps to the data; keyboard ±1 and Shift ±10 as today.
- [ ] Layout as in preview 6. The empty state (dropping a file, sample data, recent works) is not in the previews: show the user a PNG first.
- [ ] e2e: today's material scenarios pass; results are identical before and after. Commit `feat: material screen`.

### Task 8: Finish

- [ ] Remove unused styles and components; `i18n` test green; both READMEs and their pictures updated.
- [ ] Real ANSYS, all four templates end to end; numbers equal the last recorded ones (plate Kt 2.716–2.172, AP50 24.13 kN).
- [ ] Performance on the user's PC: stage stays above 50 fps with a real flat result; no drawing while the window is hidden.
- [ ] Whole-branch review, then ask the user about merging and pushing.
