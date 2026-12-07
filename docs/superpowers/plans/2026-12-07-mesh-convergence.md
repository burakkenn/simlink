# Otomatik Ağ Yakınsaması Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Each case refines its mesh until the main output changes ≤ 2 %, records every mesh, and the UI shows a mesh-convergence chart.

**Architecture:** `runner._solve_case` loops mesh levels 0..3; templates add `n_elem` to their outputs; `CaseResult` gains `mesh` (history) and `mesh_level`. Serialization carries both; a new `MeshCard.svelte` plots them.

**Tech Stack:** Python, PyMAPDL, FastAPI, Svelte 5, Plotly, vitest, Playwright.

**Spec:** `docs/superpowers/specs/2026-12-07-mesh-convergence-design.md` (preview `2026-12-07-mesh-convergence-preview.png`)

## Global Constraints
- `MESH_LIMIT_PCT = 2.0`, `MAX_LEVEL = 3` (4 meshes). User-facing numbering 1-based ("3. ağ").
- Flags exactly: `ağ yetersiz`, `ağ yakınsamadı`. UI copy Turkish. Never modify MaterialFit.

## Review Focus
- A finer mesh raises ConvergenceError → previous mesh chosen, pictures re-solved on the chosen mesh, status stays `tamam`.
- Main output 0/None at a level → loop stops at level 1 without dividing by zero.
- Stop pressed mid-case → still between cases only (no half-written mesh history).
- Plate sweep with 20 cases: MeshCard selector switches cases; table column per row.
- Old run folders / job status without `mesh` → UI does not crash (fields optional).

---

### Task 1: Runner loop
**Files:** `simlink/runner.py`; tests `tests/test_runner.py`.
- `CaseResult.mesh: list[dict]` (`{"level", "n_elem", "value"}`), `mesh_level: int | None`.
- `_solve_case`: levels 0..MAX_LEVEL as in spec; outputs = chosen level's outputs with `n_elem` popped; `mesh_change_pct` = last pair; on fallback set `res.resolve_level` so `run_study` re-solves that level before `_pictures`. `_write` adds `ag_adimi` (1-based).
- [ ] Tests with a stub template whose value per level is scripted: `test_stops_when_change_small` (10, 9, 8.9 → chosen 2, 3 entries), `test_max_level_flags` (10, 8, 6, 4 → level 3, flag ağ yetersiz), `test_finer_failure_falls_back` (level 2 raises → chosen 1, flag ağ yakınsamadı, template solved again at level 1 before pictures), `test_zero_output_stops_at_level_1`, `test_csv_has_ag_adimi`. Adjust existing runner tests (two solves → loop).
- [ ] RED → implement → full pytest → commit `feat: runner refines the mesh until the result settles`.

### Task 2: Templates report element count; serialization; fake
**Files:** `simlink/templates/plate.py`, `tensile.py` (notched inherits), `webapi/serialize.py`, `webapi/fake.py`; tests `test_plate.py`, `test_tensile.py`, `test_api.py`.
- Each `solve` sets `out["n_elem"] = int(m.get_value("ELEM", 0, "COUNT"))` after meshing. `case_json` adds `"mesh"`, `"mesh_level"`. Fake: `n_elem = 900 * 4 ** level`; notched/tensile fake value gets `×(1 + 0.03 / 4 ** level)` so fake runs converge at level 2 (3 points on the chart).
- [ ] Tests: `test_fake_run_has_mesh_history` (notched fake: 3 entries, mesh_level 2, n_elem increasing); mapdl `test_plate_reports_elements` (n_elem > 0, level 1 > level 0).
- [ ] RED → implement → pytest → commit `feat: element counts and mesh history in results`.

### Task 3: UI
**Files:** `web/src/lib/api.ts`, `view.ts`; new `web/src/components/MeshCard.svelte`; `RunCard.svelte`, `ResultsTable.svelte`, `App.svelte`; tests `view.test.ts`, `e2e/smoke.spec.ts`.
- `CaseRow.mesh?: {level:number; n_elem:number|null; value:number|null}[]`, `mesh_level?: number|null`.
- view.ts: `meshStep(row) -> string` ("3 ✓" settled, "4 !" flagged ağ yetersiz/yakınsamadı, "" none); `meshSummary(rows) -> string` ("Ağ: 3. adımda oturdu" for one row; "Ağ: hepsi oturdu (en çok 3. adım)" / "Ağ: 2 durumda yetersiz").
- MeshCard per preview: Plotly log-x, y = main output (F_max shown in kN), chosen point hollow marker labelled "n. ağ ✓ seçilen", table, summary sentence; `Durum` select when rows > 1 (reuse `caseLabel`).
- [ ] Tests: vitest `meshStep`, `meshSummary`; e2e: notched fake run → "Ağ yakınsaması" card with 3 table rows, RunCard text "Ağ: 3. adımda oturdu", results column "3 ✓"; plate sweep → select switches.
- [ ] RED → implement → vitest, build, e2e → commit `feat: Ağ yakınsaması card`.

### Task 4: Check
- [ ] Full suites; mapdl (VPN) notched AP50 r3.18 through `run_study` → record chosen level and time; screenshot real UI to user.
