# Çentikli Çekme Şablonu Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A third template "Çentikli çekme" whose force–elongation curve is compared with uploaded notched test curves (AP50 data shipped as files), and the "Örnek veri" button removed everywhere.

**Architecture:** `NotchedTemplate` subclasses `TensileTemplate` (same material, solver steps, pictures; own geometry, gauge, stop rule, outputs). A new `/api/compare` reads uploaded force–elongation files plus notch sizes and answers with curves and `fills`/`missing` for the `notched` template; the run stores the test curves with the job so the chart draws them. The Svelte store gains a `cmp` state and a `CompareCard`.

**Tech Stack:** Python, PyMAPDL, FastAPI/pydantic, Svelte 5, Plotly, vitest, Playwright.

**Spec:** `docs/superpowers/specs/2026-12-06-notched-tensile-design.md` (preview: `2026-12-06-notched-preview.png`)

## Global Constraints
- Template key `notched`, title `Çentikli çekme`. Params (name, label, unit, default, min, max):
  `D` "Dış çap D" mm 12.7 4 40 · `d` "Çentik dibi çapı d" mm 6.35 2 30 · `r` "Çentik yarıçapı r" mm 3.18 0.2 20 ·
  `Le` "Ölçüm boyu" mm 25.4 5 100 · `Lc` "İnce bölge boyu Lc" mm 76.2 10 250 · `R` "Geçiş yarıçapı R" mm 6.35 1 50 ·
  `Dg` "Tutucu çapı Dg" mm 25.4 7 60 · `pull` "Çekme miktarı (uzama)" mm 1.0 0.05 20.
- Label texts unchanged: `testten`, `varsayılan — testte yok`, `elle`.
- Test file columns in the repo data: `uzama_mm,kuvvet_N`. Chart shows kN.
- No "Örnek veri" anywhere: no button, no `/api/material/sample`, no `is_sample`, no `defaults` in LoadInfo.
- Never modify MaterialFit. UI copy Turkish.

## Review Focus
- Test files with different lengths / unsorted elongation / a header-only file → readable Turkish error, no crash.
- User edits a notch box ("elle"), then changes the compare card's r → the user value stays.
- Material reloaded after compare fills → notched boxes keep their "testten" values (material fills must not wipe compare fills, and vice versa).
- Run while the tensile job's chart is shown, then switch tabs → each tab shows only its own curves.
- U notch (r < h) and shallow notch (r > h) both build a valid area (no ANSYS boolean failure).

---

### Task 1: AP50 data files

**Files:** Create `docs/veri/AP50/olustur.py` (digitized points → CSVs, run once), the CSVs, `docs/veri/AP50/BENİOKU.md`; Test `tests/test_ap50_data.py`.

- Material: TR145 App. A (ksi → MPa ×6.89476): plastic strain/true stress (0, 50) (0.02, 65) (0.036, 71) (0.053, 84) (0.078, 90) (0.103, 94) (0.813, 154). Header = MaterialFit `COLS`.
- Curves (inch → mm ×25.4, kips → N ×4448.22) for r = 0.06"/0.125"/0.25" → file tags `r1.52`, `r3.18`, `r6.35`; two tests + `abaqus` each, read from Fig. 4.9 a/b/c.
- [ ] Tests: `test_material_csv_loads` (`material_from_csv(..., E=200000, nu=0.3)` ok, first stress ≈ 344.7), `test_curves_shape` (9 files, columns `uzama_mm,kuvvet_N`, x non-decreasing, start at 0), `test_peaks` (r3.18 test peaks 23–25.5 kN; r1.52 ≈ 27–28; r6.35 tests 19.5–22.5).
- [ ] Run → FAIL; run `olustur.py`; write BENİOKU (source, units, ±2 % reading, Fig 4.9a stray dash at 0.026" ignored, specimen sizes); run → PASS; commit `docs: AP50 notched test data from TR145`.

### Task 2: Remove "Örnek veri"

**Files:** `webapi/main.py`, `web/src/lib/api.ts`, `web/src/lib/store.svelte.ts`, `web/src/components/MaterialCard.svelte`; tests `tests/test_api.py`, `web/src/lib/store.test.ts`, `web/e2e/smoke.spec.ts`.

- Delete `MF_SAMPLE`, `SAMPLE_SPECIMEN`, `/api/material/sample`, `is_sample`, `defaults` (describe returns `file_id,name,columns,guess`). Store `#loaded` always resets `spec` to `EMPTY_SPEC`; `loadSample` removed. MaterialCard: no button; empty message `Bir dosya yükle.`
- API tests upload the MaterialFit sample file through `/api/material/load` (helper `_upload(client, path)`); e2e uses `setInputFiles` with `../../materialfit/samples/ornek_celik.csv` and enters D = 10, L₀ = 50.
- [ ] Test `test_sample_route_gone` (POST `/api/material/sample` → 404/405); store test for spec reset without `defaults`; run → FAIL; implement; `pytest -q`, `npm test`, `npm run e2e` → PASS; commit `feat: remove Örnek veri; data comes only from the user's files`.

### Task 3: Notched template core (no ANSYS)

**Files:** Create `simlink/templates/notched.py`; modify `simlink/specimen.py`; tests `tests/test_notched.py`, `tests/test_specimen.py`.

**Produces:**
- `class NotchedTemplate(TensileTemplate)`: `key="notched"`, `title="Çentikli çekme"`, params as Global Constraints, `main_output="F_max"`, `reference_output="F_elastic"`, `tolerance=0.05`, `__init__(material, tests: list[dict] | None = None)` where a test is `{"name": str, "points": [[mm, N], ...]}`.
- `validate(p)`: d < D; r > 0; notch half-width `w = r if r <= h else sqrt(r² − (r − h)²)` with `h=(D−d)/2`, need `Le/2 > w`; `Lc/2 ≥ Le/2 + D/6`; `Dg > D`; `pull > 0`. Turkish messages.
- `notch_radius_at(z, p) -> float` (section radius at height z from the notch centre); `reference(p)` = `E·ΔL / ∫₀^{Le/2} 2 dz/(π ρ(z)²)` with ΔL = `0.5·rp/E·Le`, numeric integral (≥ 400 points).
- `pull_from_tests(tests) -> float | None`: per curve the largest elongation whose force ≥ 0.9 × that curve's peak; max over curves.
- `_outputs(p, curve)`: cut the curve at gauge elongation ≥ `pull` (interpolated last point), outputs `F_max`, `F_elastic`, `dl_at_Fmax`, `curve`, and with tests `peak_diff_pct`, `test_peak_min`, `test_peak_max` (N). Returns `(out, reached)`; `reached` = curve got to `pull`.
- `specimen.py`: `@dataclass Notch(D, d, r, Le: float | None)`, `NOTCH_FILLS = ("D","d","r","Le")`, `NOTCH_DEFAULTED = ("Lc","R","Dg")`; `prefill_notched(notch, pull) -> (fills, missing)` — given sizes + `pull` (if not None) to fills, `Lc/R/Dg` → `MISSING`; `notch=None` and `pull=None` → `({}, {})`.
- [ ] Tests: params/defaults; validate (U notch r=1.52 ok, Le too short for r=6.35 fails, d ≥ D fails); `test_reference_matches_bar` (r→tiny limit ≈ uniform-bar `E·A_d·ΔL/Le` for a notch-free d=D case within 1 %); `pull_from_tests` on a synthetic curve; `_outputs` cuts at pull and computes `peak_diff_pct`; `prefill_notched` cases.
- [ ] Run → FAIL; implement; run → PASS; commit `feat: notched tensile template (geometry rules, reference, comparison)`.

### Task 4: Notched model in ANSYS

**Files:** `simlink/templates/notched.py`; test `tests/test_notched.py` (`@pytest.mark.mapdl`).

- `_build(m, p, level)`: like tensile, but no defect; reduced section `[0, D/2]×[0, Lc/2]`, subtract `cyl4(d/2 + r, 0, r)` and, when r < h, `rectng(d/2 + r, D/2, 0, r)`; keypoint on the axis at `Le/2` (split line or hard point) for the gauge; fillet + grip as tensile with `D` in place of the gauge diameter; `esize = min(D/12, r/4)/2**level`, free mesh. Returns `(hc, ytop)`.
- `_post`: gauge node on the axis at `Le/2`, ΔL = 2·UY; force from top reactions (reuse tensile's `_post` with the gauge y as argument — refactor `TensileTemplate._post(m, p, ytop, y_gauge)`).
- `solve`: tensile steps with `u2 = 1.2·pull + 2·rp/E·ytop` (grip moves more than the gauge); stop rule = `_outputs` cut at `pull`.
- `save_pictures`: inherited.
- [ ] `test_ap50_r318_matches_tests` (mapdl): AP50 material + r3.18 tests → `test_peak_min·0.95 ≤ F_max ≤ test_peak_max·1.05`, `F_elastic` within 5 % of reference, pictures saved. Also `test_u_notch_builds` (r=1.52, mesh only, area count > 0).
- [ ] Run with İTÜ VPN; if VPN is down, record a ledger ruling and run it before the final review. Commit `feat: notched model in ANSYS`.

### Task 5: API

**Files:** `webapi/main.py`, `webapi/fake.py`, `webapi/serialize.py` (if needed); test `tests/test_api.py`.

- `NotchIn(D, d, r, Le: float | None)`; `CompareIn(files: list[str], x_col: str, y_col: str, notch: NotchIn | None)`. `POST /api/compare` → `{"curves": [{"name", "points"}], "pull": float|None, "fills": {"notched": …}, "missing": {"notched": …}}`; stores curves in `app.state.compare`. Reading: `materials` loader (`load_table`) → two float columns, rows with NaN dropped, sorted check (`uzama` must not decrease) → Turkish `ApiError(field="compare")`.
- `/api/templates` lists plate, tensile, notched. `template_for("notched")` → `NotchedTemplate(material, app.state.compare)`. `StudyIn.template` includes `notched`; notched runs one case. Run `extra = {"test_curves": app.state.compare}` for notched (tensile keeps `test_curve`).
- `material_answer` covers keys `plate`, `tensile` only (notched has no material boxes).
- Fake: `FakeSolve` notched branch: curve from the hardening table (`F = σ_eng·π d²/4·1.3`, `ΔL = e·Le·0.25`) then `_outputs`.
- [ ] Tests: `test_compare_reads_ap50` (3 files → 3 curves, fills D/d/r/Le/pull, missing Lc/R/Dg), `test_compare_bad_file_422` (text column), `test_run_notched_fake` (job rows have `peak_diff_pct`, status `test_curves` has 2 entries), `test_templates_lists_three`.
- [ ] Run → FAIL; implement; `pytest -q` → PASS; commit `feat: compare API and notched template in the server`.

### Task 6: UI

**Files:** `web/src/lib/api.ts`, `store.svelte.ts`, `view.ts`; components `TopStrip`, `App`, `RunCard`, `ChartPanel`, new `CompareCard.svelte`; tests `store.test.ts`, `view.test.ts`, `web/e2e/smoke.spec.ts`.

- Template key union `'plate' | 'tensile' | 'notched'`; tab names via `TEMPLATE_NAMES` in view.ts (`Delikli plaka`, `Çekme numunesi`, `Çentikli çekme`), used by TopStrip and RunCard.
- `applyFills(fills, missing, keys = Object.keys(fills))` touches only `keys`; material → `['plate','tensile']`, compare → `['notched']`.
- Store `cmp = {files: LoadInfo[], x_col, y_col, notch: {D,d,r,Le}}`, `cmpCurves`; `addCompareFile(f)`, `removeCompareFile(i)`, `setNotch(k, v)` → debounced `api.setCompare`, stale-answer guard like `#matSeq`; failure → `applyFills({}, {}, ['notched'])` and error field `compare`.
- CompareCard per preview: "Test eğrisi yükle" (multiple), file chips with ×, Uzama (mm) / Kuvvet (N) selects, notch sketch (inline SVG) + 4 boxes, hint text. App shows MaterialCard for tensile and notched, CompareCard for notched; RunCard `needMaterial` for both.
- ChartPanel notched: x = uzama (mm), y = kuvvet (kN); each test dashed (series-2, series-3, then muted); ANSYS solid; caption `ANSYS tepe kuvveti test ortalamasından %x farklı (testler: a–b kN)`.
- [ ] Tests: store `compare fills do not touch tensile boxes` and `material fills do not touch notched boxes`; view `TEMPLATE_NAMES`; e2e notched (fake): upload `AP50_malzeme.csv` (CSV source, E 200000), upload the two r3.18 tests, type notch sizes → D box "testten", Lc "varsayılan — testte yok"; Çöz → chart visible with 3 traces.
- [ ] Run → FAIL; implement; `npm test`, `npm run build`, `npm run e2e` → PASS; commit `feat: Çentikli çekme tab with Karşılaştırma testi card`.

### Task 7: Check
- [ ] Full pytest (+ mapdl with VPN), vitest, e2e; open the real UI, run AP50 r3.18 with ANSYS, screenshot the result to the user.
