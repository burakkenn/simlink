# Numune Bilgisi Ön-Doldurma Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Specimen info entered once in the material card fills the template parameter boxes, each box labelled with where its value came from.

**Architecture:** `simlink/specimen.py` holds the specimen dataclass and the per-template mapping (`prefill`). `/api/material` takes the specimen, computes A₀, and answers with `fills`/`missing` per template. The Svelte store applies fills to every box not marked "elle", ParamsCard shows the labels, and `/api/run` passes the sources into `inputs.json`.

**Tech Stack:** Python, FastAPI/pydantic, Svelte 5, vitest, Playwright.

**Spec:** `docs/superpowers/specs/2026-12-06-specimen-prefill-design.md`

## Global Constraints
- Label texts exactly: `testten`, `varsayılan — testte yok`, `varsayılan — test yassı`, `elle`.
- Sample defaults: shape `round`, D = 10, L0 = 50.
- Tensile specimen params: `D`, `L0`, `Lc`, `R`, `Dg` (not `defect`). Plate material params: `E`, `nu`.
- Never modify MaterialFit. UI copy Turkish.

## Review Focus
- User edits D, then changes the specimen's D → user value stays ("elle").
- Switching source test→csv clears "testten" labels of specimen params but keeps E/ν fills from the new material.
- Flat specimen with force–extension: A₀ = width × thickness reaches MaterialFit; tensile D marked "varsayılan — test yassı".
- Material fails to build (bad columns) → no fills applied, old labels cleared.
- A swept plate param (E swept) still runs; `param_sources` still written.

---

### Task 1: Specimen model and mapping

**Files:** Create `simlink/specimen.py`; Test `tests/test_specimen.py`.

**Interfaces — Produces:**
- `@dataclass Specimen(shape: Literal["round","flat"]="round", D: float|None=None, width: float|None=None, thickness: float|None=None, L0: float|None=None, Lc: float|None=None, R: float|None=None, Dg: float|None=None)` with `area() -> float|None` (π D²/4 or width·thickness; None if incomplete) and `validate() -> str|None` (Turkish message for non-positive numbers).
- `MISSING = "varsayılan — testte yok"`, `FLAT = "varsayılan — test yassı"`.
- `prefill(template_key: str, specimen: Specimen|None, E: float|None, nu: float|None) -> tuple[dict[str, float], dict[str, str]]` → (fills, missing reasons).
  - tensile: D (round only, else missing FLAT), L0, Lc, R, Dg from specimen; any `None` → MISSING. `specimen=None` → no fills, no missing.
  - plate: `E`, `nu` when given; nothing missing.

- [ ] Tests: `test_area_round_and_flat` (D=10 → 78.54 ±0.01; 20×5 → 100; flat without thickness → None), `test_validate_rejects_non_positive`, `test_prefill_tensile_round` (D=10, L0=50 → fills {D:10, L0:50}, missing {Lc,R,Dg: MISSING}), `test_prefill_tensile_flat` (D missing FLAT), `test_prefill_plate_material` (E, nu filled), `test_prefill_no_specimen` (csv source: tensile ({}, {})).
- [ ] Run → FAIL; implement; run → PASS; commit `feat: specimen info and template prefill mapping`.

### Task 2: API

**Files:** Modify `webapi/main.py`, `webapi/serialize.py`, `simlink/runner.py`; Test `tests/test_api.py`, `tests/test_runner.py`.

**Interfaces:**
- `MaterialIn`: drop `A0`; add `specimen: SpecimenIn | None` (pydantic mirror of Specimen); `L0` moves into specimen. For `force_extension`, A₀ = `specimen.area()`, L₀ = `specimen.L0` passed to `material_from_test`; specimen validation error → ApiError field `"material"`.
- `/api/material` response = `material_json(m)` + `"fills": {key: {...}}`, `"missing": {key: {...}}` for keys `plate`, `tensile`.
- `describe()` `defaults` becomes `{"specimen": {"shape":"round","D":10,"L0":50}}` for the sample, `{"specimen": None}` otherwise.
- `StudyIn` gains `sources: dict[str, str] = {}`; `run_study(..., meta: dict|None=None)` writes `meta` into inputs.json under `param_sources` (only the current template's params).

- [ ] Tests: `test_material_sample_fills_tensile` (sample + specimen → fills.tensile == {D:10, L0:50}, missing has Lc/R/Dg, fills.plate has E), `test_material_flat_specimen_area` (flat 10×7.85 force mode builds; tensile D missing FLAT), `test_material_bad_specimen_422` (D=-1), `test_csv_material_fills_only_E_nu`, `test_run_writes_param_sources` (fake run with `sources` → inputs.json `param_sources`), runner `test_meta_written_to_inputs`.
- [ ] Update existing tests that send `A0`/`L0` at top level.
- [ ] Run → FAIL; implement; full `pytest -q` → PASS; commit `feat: material API takes specimen info and returns template fills`.

### Task 3: UI

**Files:** Modify `web/src/lib/api.ts`, `web/src/lib/store.svelte.ts`, `web/src/components/MaterialCard.svelte`, `web/src/components/ParamsCard.svelte`, `web/src/lib/view.ts`; Test `web/src/lib/store.test.ts` or `view.test.ts`, `web/e2e/smoke.spec.ts`.

**Interfaces:**
- store: `spec = $state<SpecInputs>({shape:'round', D:null, width:null, thickness:null, L0:null, Lc:null, R:null, Dg:null})`; `origins = $state<Record<string, Record<string,'test'|'elle'>>>({})`; `missing` from last material answer.
- `applyFills(fills, missing)`: for each template/param not `elle` → set base value, origin `test`; params with origin `test` not in new fills → origin removed. Failed/cleared material → `applyFills({}, {})`.
- `setParam` marks origin `elle`. `req()` sends `sources` = label text per param of the current template.
- `paramBadge(origin, missing): {text, warn} | null` in view.ts.
- MaterialCard: "Numune bilgisi" (shape seg buttons Yuvarlak/Yassı; D or genişlik+kalınlık; computed A₀ shown; L₀; collapsible "Diğer ölçüler (isteğe bağlı)" with Lc, R, Dg), only for `source === 'test'`.

- [ ] Tests: vitest `paramBadge` cases; store test `applyFills keeps elle values`; e2e tensile: sample → D box 10 with "testten", R box "varsayılan — testte yok"; edit D → "elle"; plate tab E shows "testten".
- [ ] Run → FAIL; implement; `npm test`, `npm run build`, `npm run e2e` → PASS; commit `feat: Numune bilgisi section and source labels`.

### Task 4: Check
- [ ] Full pytest, vitest, e2e; look at the UI in the browser (fake mode), screenshot to user.
