# Yassı çekme numunesi Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Solve a flat (sheet, ASTM E8 type) tensile specimen with its own 3D 1/8 ANSYS model, chosen in the "Çekme numunesi" tab, with test comparison, pictures, report and ters çözüm working for it.

**Architecture:** A new template key `flat` (`FlatTensileTemplate`, subclass of `TensileTemplate`) overrides model building, curve reading, cross-section, validation and pictures; the solve loop, curve trimming, `run_to` and test comparison are inherited. The UI keeps one "Çekme numunesi" tab: a Yuvarlak/Yassı switch in "Geometri ve yük" flips the template key between `tensile` and `flat`. The test's shape (material card) and the model's shape are separate settings; the model follows the test when the test's shape changes.

**Tech Stack:** Python 3 / PyMAPDL (ANSYS 2026 R1), FastAPI, PyVista, Svelte 5 + vitest, Playwright (msedge).

**Spec:** `docs/superpowers/specs/2026-12-09-flat-specimen-design.md` (preview `2026-12-09-flat-specimen-preview.png`)

## Global Constraints

- Never modify MaterialFit (`C:\claude_code\materialfit`); its `validation/raw/al6061/T_020_A_1_001_022_03.csv` is only read.
- All UI text Turkish, matching the preview: kutular "Ölçü bölgesi genişliği W", "Kalınlık t", "Ölçü boyu L0", "İnce bölge boyu Lc", "Geçiş yarıçapı R", "Tutucu genişliği Wg", "Orta kusur (genişlik azalması)".
- Flat defaults (ASTM E8 sheet): W 12.5 · t 3 · L0 50 · Lc 57 · R 12.5 · Wg 20 · defect 0.001 (mm, defect −).
- Labels: `FLAT = "varsayılan — test yassı"` (exists), new `ROUND = "varsayılan — test yuvarlak"`.
- Report slug `yassi`, title "Yassı çekme numunesi"; run folders end `_flat`.
- Real-ANSYS tests carry `@pytest.mark.mapdl` (need `SIMLINK_MAPDL=1` + İTÜ VPN).
- Fake servers for screenshots/e2e set `SIMLINK_OUT_ROOT` to a scratch folder (never Documents\SimLink\runs).
- Ask the user before any push or merge.

## Review Focus

1. Test shape ≠ model shape (round test, flat model and vice versa): shape-specific boxes stay at defaults with the ROUND/FLAT label, common boxes (L0, Lc, R) still fill; the material is never rebuilt by a model-shape click.
2. Switching Yuvarlak→Yassı→Yuvarlak keeps the values typed in each (bases are per template key).
3. Being on Çentikli/Plaka and changing the test shape does not change the tab; the "Çekme numunesi" button later opens the followed shape.
4. Ters çözüm after a flat solve uses the flat template and W·t (not πD²/4) for its force curve.
5. A flat run folder (`…_flat`) gives a report named `simlink_rapor_yassi_…` with the tensile-type sections (material, test comparison).

---

### Task 1: Prefill for the flat model, shape-specific boxes

**Files:**
- Modify: `simlink/specimen.py` (add `ROUND`, `FLAT_SPECIMEN`, extend `prefill`)
- Modify: `webapi/main.py:96` (`material_answer` loops over `("plate", "tensile", "flat")`)
- Test: `tests/test_specimen.py`, `tests/test_api.py`

**Interfaces:**
- Produces: `prefill("flat", spec, E, nu)` → fills/missing over names `W, t, L0, Lc, R, Wg`; material answer has `fills["flat"]`, `missing["flat"]`.

- [ ] **Step 1: Write the failing tests** (`tests/test_specimen.py`; replace `test_prefill_tensile_flat`)

```python
def test_prefill_tensile_flat():  # flat test, round model: D and Dg are shape-specific
    fills, missing = prefill("tensile", Specimen(shape="flat", width=20, thickness=5, L0=80, R=12, Dg=30), E=None, nu=None)
    assert fills == {"L0": 80, "R": 12}
    assert missing == {"D": FLAT, "Lc": MISSING, "Dg": FLAT}

def test_prefill_flat_flat():
    fills, missing = prefill("flat", Specimen(shape="flat", width=12.7, thickness=3.175, L0=50.8, Lc=63.5, Dg=20), E=None, nu=None)
    assert fills == {"W": 12.7, "t": 3.175, "L0": 50.8, "Lc": 63.5, "Wg": 20}
    assert missing == {"R": MISSING}

def test_prefill_flat_round_test():
    fills, missing = prefill("flat", Specimen(D=10, L0=50, Dg=20), E=None, nu=None)
    assert fills == {"L0": 50}
    assert missing == {"W": ROUND, "t": ROUND, "Wg": ROUND, "Lc": MISSING, "R": MISSING}

def test_prefill_flat_no_specimen():
    assert prefill("flat", None, E=1.0, nu=0.3) == ({}, {})
```

In `tests/test_api.py` add `test_material_answer_has_flat`: load the sample as force–extension with a flat specimen (width 12.7, thickness 3.175, L0 50.8) and assert `r["fills"]["flat"] == {"W": 12.7, "t": 3.175, "L0": 50.8}` and `r["missing"]["tensile"]["D"] == "varsayılan — test yassı"`.

- [ ] **Step 2: Run** `.venv/Scripts/python -m pytest tests/test_specimen.py tests/test_api.py -q` — Expected: the new tests FAIL (`ROUND` import / KeyError "flat").

- [ ] **Step 3: Implement.** `FLAT_SPECIMEN = (("W", "width"), ("t", "thickness"), ("L0", "L0"), ("Lc", "Lc"), ("R", "R"), ("Wg", "Dg"))` (box name, Specimen field; `Dg` holds the grip size of either shape). Shape-specific boxes: round model `D, Dg`; flat model `W, t, Wg`. A shape-specific box whose test shape differs gets `FLAT` (round model) / `ROUND` (flat model); otherwise `MISSING` if the value is None.

- [ ] **Step 4: Run** the same command — Expected: PASS.

- [ ] **Step 5: Commit** `feat: prefill the flat model; grip size is shape-specific`

---

### Task 2: Solid (3D) pictures

**Files:**
- Modify: `simlink/pictures.py` (`render(..., solid: bool = False)`, `_mirrored` accepts `"z"`)
- Test: `tests/test_pictures.py`

**Interfaces:**
- Produces: `render(grid, values, path, label, mirror=("x","y","z"), solid=True)`; `save_all(..., mirror=..., solid=True)` passes it through `**layout`.

- [ ] **Step 1: Failing tests.** `test_mirror_z_doubles_points`: `_mirrored(box, ("z",))` on a `pv.Box`-derived unstructured grid at z∈[0,1] has bounds z −1…1. `test_render_solid(tmp_path)`: a small `pv.ImageData(dimensions=(5,9,3)).cast_to_unstructured_grid()` with `ansys_node_num`, `render(..., mirror=("x","y","z"), solid=True)` writes a PNG of size `SIZE`.
- [ ] **Step 2: Run** `.venv/Scripts/python -m pytest tests/test_pictures.py -q` — Expected: FAIL.
- [ ] **Step 3: Implement.** `"z"` → normal (0,0,1). `solid=True`: after mirroring, `extract_surface`, lay down with `rotate_z(-90)` like `revolve`, smooth/ambient shading as `revolve`, camera `elevation = TILT` so the thickness shows.
- [ ] **Step 4: Run** — Expected: PASS.
- [ ] **Step 5: Commit** `feat: pictures of a solid 1/8 model mirrored to the full specimen`

---

### Task 3: `FlatTensileTemplate` (3D 1/8 model)

**Files:**
- Create: `simlink/templates/flat.py`
- Modify: `webapi/fake.py` (flat goes the `_tensile` path; fake pictures use `{"mirror": ("x","y","z"), "solid": True}` for `flat`)
- Test: `tests/test_flat.py` (new)

**Interfaces:**
- Consumes: `TensileTemplate` (`solve`, `_steps`, `_outputs`, `_finish`, `compare_to_test`, `picture_set_for`), `pictures.save_all(..., solid=True)`.
- Produces: `class FlatTensileTemplate(TensileTemplate)` with `key = "flat"`, `title = "Yassı çekme numunesi"`, `params` (names `W, t, L0, Lc, R, Wg, defect`), `_a0(p) = W·t`, `make_flat(material, run_to=None) -> FlatTensileTemplate`, `MODEL_NOTE` not needed in Python.

- [ ] **Step 1: Failing tests** (`tests/test_flat.py`, reuse `_mat()` as in `test_tensile.py`):

```python
TPL = make_flat(_mat()); BASE = {p.name: p.default for p in TPL.params}

def test_params():
    assert BASE == {"W": 12.5, "t": 3, "L0": 50, "Lc": 57, "R": 12.5, "Wg": 20, "defect": 0.001}
    assert TPL.key == "flat" and TPL.main_output == "F_max" and TPL.title == "Yassı çekme numunesi"

def test_area_and_reference():
    assert TPL._a0(BASE) == 37.5
    assert TPL.reference(BASE) == pytest.approx(elastic_force(200000.0, 37.5, TPL._dl_ref(BASE), 50))

def test_validate():
    assert TPL.validate(BASE) is None
    assert "Wg" in TPL.validate({**BASE, "Wg": 12})
    assert "Lc" in TPL.validate({**BASE, "Lc": 40})
    assert TPL.validate({**BASE, "t": 0})

def test_explanation_says_3d():
    assert "sekizde" in TPL.explanation_md and "SOLID" in TPL.explanation_md

def test_fake_solve_uses_flat_area():  # FakeSolve(make_flat(...)).solve(None, BASE, 0): F_max ≈ uts × 37.5 × stiff
def test_fake_run_to_reaches_target():  # mirror of the tensile test with make_flat(..., run_to=0.12)
```

Real ANSYS (`@pytest.mark.mapdl`): `test_flat_real_elastic_and_peak` — `_mat()` defaults, level 0: `abs(F_elastic − reference)/reference < 0.02`, curve ends past the peak (`F[-1] < 0.99·max`), elapsed seconds printed. `test_flat_real_pictures(tmp_path)` — after that solve, `save_pictures` writes three PNGs.

- [ ] **Step 2: Run** `.venv/Scripts/python -m pytest tests/test_flat.py -q` — Expected: FAIL (module missing).

- [ ] **Step 3: Implement** `simlink/templates/flat.py`:
  - `validate`: all sizes > 0; `Lc ≥ L0` and `Lc − L0 ≥ W/6` (same messages as round with W); `Wg > W` ("tutucu genişliği Wg, ölçü genişliği W'den büyük olmalı"); defect 0…0.01.
  - `_build(m, p, level)`: same planform as the round `_build` in the XY plane with `r → W/2`, `rg → Wg/2`, `r0 = W/2·(1−defect)`, `ytop = Lc/2 + max(R, (Wg−W)/2) + Wg`; extrude the areas by `t/2` in Z (`VEXT` / `VOFFST`), glue. Element: solid hex (SOLID186 or SOLID185 enhanced strain — builder's choice, record it as a ruling), MISO table and NLGEOM like round. Element size `h = t / 2 / 3 / sqrt(2) ** level` (≥ 3 layers in the half thickness at level 0; √2 per level because a 3D halving costs ~8×). Symmetry: `x=0 UX`, `y=0 UY`, `z=0 UZ`. Returns `(hc, ytop)`.
  - `_post`: extensometer node at `(0, L0/2, 0)`; force = 4 × Σ RF FY on `y = ytop`; same set/sbst loop as round.
  - `save_pictures`: like round but `mirror=("x","y","z"), solid=True`.
  - `EXPLANATION` (Turkish, same headings as round): 3D sekizde bir, üç simetri düzlemi, katı elemanlar, ortada genişlikte %0.1 kusur, NLGEOM, deplasman kontrolü, ekstensometre L0, kontrol F = E·W·t·ΔL/L0.
- [ ] **Step 4: Run** unit tests — Expected: PASS. Then, with VPN: `SIMLINK_MAPDL=1 .venv/Scripts/python -m pytest tests/test_flat.py -m mapdl -s -q` — Expected: PASS, prints solve time.
- [ ] **Step 5: Commit** `feat: FlatTensileTemplate, 3D 1/8 flat specimen`

---

### Task 4: Backend wiring (API, ters çözüm, report)

**Files:**
- Modify: `webapi/main.py` (`StudyIn.template` Literal adds `"flat"`; `template_for` builds `make_flat`; `/api/templates` lists flat after tensile; `run()` stores `test_curve` for `tensile` and `flat`; `/api/calibrate` accepts a done `tensile` or `flat` run and passes its key)
- Modify: `webapi/calib.py` (`start(..., key="tensile")`; trial template from key; `_fd(eng, p, a0)` uses the template's `_a0(p)`)
- Modify: `simlink/report.py` (`TEMPLATES["flat"]`, `TEMPLATE_SLUG["flat"] = "yassi"`, tensile sections for `key in ("tensile", "flat")`)
- Test: `tests/test_api.py`, `tests/test_calib_api.py`, `tests/test_report.py`

**Interfaces:**
- Consumes: `make_flat` (Task 3), `prefill("flat")` (Task 1).
- Produces: `TENSILE_KEYS = ("tensile", "flat")` in `webapi/main.py` and `simlink/report.py` (import one from the other or from `simlink/templates/flat.py`); `CalibJob.start(material, p, level, folder, mapdl_factory, key: str = "tensile")`.

- [ ] **Step 1: Failing tests.**
  - `test_api.py::test_flat_run_keeps_test_curve`: fake run of `template="flat"` with a flat-specimen material → folder name ends `_flat`, `inputs.json` meta has `test_curve`, row outputs have `max_diff_pct`.
  - `test_api.py::test_templates_lists_flat`: keys `["plate", "tensile", "flat", "notched"]`.
  - `test_calib_api.py::test_calibrate_after_flat_run_uses_flat_area`: after a fake flat run, start calibrate, wait done; the status force curve's first nonzero point equals `eng_stress × W·t / 1000` (not πD²/4).
  - `test_report.py::test_flat_report`: a `_flat` folder built like `_tensile_run` → `file_stem` is `simlink_rapor_yassi_<stamp>`, title contains "Yassı çekme numunesi", headings include "Testle karşılaştırma".
- [ ] **Step 2: Run** `.venv/Scripts/python -m pytest tests -q` — Expected: the new tests FAIL, the rest pass.
- [ ] **Step 3: Implement** as listed in Files.
- [ ] **Step 4: Run** `.venv/Scripts/python -m pytest tests -q` — Expected: all pass (mapdl skipped).
- [ ] **Step 5: Commit** `feat: flat template in the API, ters çözüm and report`

---

### Task 5: Frontend — shape switch, flat boxes, texts

**Files:**
- Modify: `web/src/lib/api.ts` (`TemplateKey` adds `'flat'`)
- Modify: `web/src/lib/view.ts` (`TEMPLATE_NAMES.flat = 'Yassı çekme'`; `isTensile(key) = key === 'tensile' || key === 'flat'`; `FLAT_SOLVE_NOTE`, `inverseTimeText(key)`)
- Modify: `web/src/lib/store.svelte.ts` (`MATERIAL_KEYS` adds `'flat'`; `tensileKey` state; `setModelShape`; test shape → model shape)
- Modify: `web/src/lib/save.ts` (`SLUG.flat = 'yassi'`)
- Modify: `web/src/components/TopStrip.svelte`, `ParamsCard.svelte`, `MaterialCard.svelte`, `InverseCard.svelte`, `ChartPanel.svelte`, `App.svelte`
- Test: `web/src/lib/store.test.ts`, `web/src/lib/view.test.ts`, `web/src/lib/save.test.ts`

**Interfaces:**
- Produces (store): `tensileKey: 'tensile' | 'flat'` (`$state`, default `'tensile'`); `get modelShape(): 'round' | 'flat'`; `setModelShape(s: 'round' | 'flat')` — sets `tensileKey`, and if `isTensile(templateKey)` calls `selectTemplate(tensileKey)`; `setSpec('shape', v)` also calls `setModelShape(v)`; `#loaded` (new file, spec reset to round) calls `setModelShape('round')`. Model shape never touches `spec`.

- [ ] **Step 1: Failing tests** (store.test.ts, with the existing fake api helpers):
  - `model shape switch keeps each shape's typed values`: on tensile, `setParam('D', 9)`; `setModelShape('flat')` → `templateKey === 'flat'`; `setParam('W', 10)`; back to round → `base.D === 9`; flat again → `base.W === 10`.
  - `test shape change moves the model, model click does not move the test`: `setSpec('shape','flat')` → `templateKey === 'flat'`; `setModelShape('round')` → `spec.shape === 'flat'` still.
  - `test shape change on another tab only remembers`: `selectTemplate('notched')`; `setSpec('shape','flat')` → `templateKey === 'notched'`, `tensileKey === 'flat'`.
  - `new file sets the model back to round`.
  - view.test.ts: `isTensile`, `TEMPLATE_NAMES.flat`; save.test.ts: `reportStem('20261209-101010_flat') === 'simlink_rapor_yassi_20261209-101010'`.
- [ ] **Step 2: Run** `cd web && npx vitest run` — Expected: new tests FAIL.
- [ ] **Step 3: Implement.**
  - TopStrip: no button for `flat`; the tensile button is `on` when `isTensile(templateKey)` and opens `app.tensileKey`.
  - ParamsCard: when `isTensile`, a `seg` (same markup/class as MaterialCard's) "Yuvarlak / Yassı" beside the h2, `aria-label="Model şekli"`; when `flat`, under the grid: "**Model:** yassı numunenin 3B sekizde biri (katı elemanlar). Çözüm yaklaşık 10–15 dakika sürer; yuvarlakta ~1 dakika." (number replaced in Task 7).
  - MaterialCard: grip label `round ? 'Tutucu çapı Dg (mm)' : 'Tutucu genişliği (mm)'`; Workbench hint condition uses `isTensile`.
  - App / ChartPanel / InverseCard: `'tensile'` checks become `isTensile(...)`; InverseCard intro time sentence from `inverseTimeText(templateKey)`: round "Yaklaşık 10–20 dakika sürer.", flat "Yassı numunede her deneme uzun sürdüğü için yaklaşık 2–3 saat sürer." (replaced in Task 7).
- [ ] **Step 4: Run** `cd web && npx vitest run && npx svelte-check && npm run build` — Expected: all pass, no type errors.
- [ ] **Step 5: Commit** `feat: Yuvarlak/Yassı model switch and flat boxes in the UI`

---

### Task 6: e2e

**Files:**
- Modify: `web/e2e/smoke.spec.ts`

- [ ] **Step 1: Write** `test('flat: test shape moves the model, flat boxes, solve, report name', ...)`: Çekme numunesi → load `ornek_celik.csv` → material card Yassı, width 12.7, thickness 3.175, L0 50.8 → Geometri card shows "Ölçü bölgesi genişliği W" with value 12.7 and badge "testten", the model note is visible → Geometri card Yuvarlak → material card still shows Yassı and the D box carries "varsayılan — test yassı" → back to Yassı → Çöz → "Bitti" → three pictures → ters çözüm card text contains "Yassı numunede".
- [ ] **Step 2: Run** `cd web && npx playwright test` — Expected: all 6 pass (fake server per the existing e2e config).
- [ ] **Step 3: Commit** `test: e2e for the flat specimen`

---

### Task 7: Real ANSYS acceptance (Al6061) and measured times

**Files:**
- Test: `tests/test_flat.py` (`test_flat_al6061_real`, mapdl)
- Modify: `web/src/components/ParamsCard.svelte` / `web/src/lib/view.ts` (measured minutes), `README.md` (flat in the template list)
- Modify: `docs/superpowers/specs/2026-12-09-flat-specimen-design.md` ("Sonradan eklenenler": measured times, element choice)

- [ ] **Step 1: Write** `test_flat_al6061_real`: `material_from_test(<materialfit>/validation/raw/al6061/T_020_A_1_001_022_03.csv, "stress_strain", "Strain", "Stress_MPa", nu=0.33)`; p = W 12.7, t 3.175, L0 50.8, Lc 63.5, R 19.05, Wg 20, defect 0.001; `run_study(make_flat(mat), [p], start_mapdl, out_root=tmp_path)`; time it; assert status `tamam`, elastic within 2 %; print `max_diff_pct`, `uts_diff_pct`, mesh history, minutes. If the strain column is in percent, convert per what MaterialFit expects and record a ruling.
- [ ] **Step 2: Run** (VPN, background): `SIMLINK_MAPDL=1 .venv/Scripts/python -m pytest tests/test_flat.py::test_flat_al6061_real -s -q` — Expected: PASS. **If the whole run exceeds 60 min, stop and ask the user** (spec).
- [ ] **Step 3: Put the measured numbers in:** model note minutes (whole Çöz, rounded), ters çözüm text from measured per-trial time × typical trial count (state it as "yaklaşık N saat"); README line.
- [ ] **Step 4: Real UI check** (real server, VPN): Yassı flow with the Al6061 file through Çöz → pictures look like a full flat specimen → Raporu kaydet (PDF) opens with "Yassı çekme numunesi". Screenshots to the user.
- [ ] **Step 5: Run** `.venv/Scripts/python -m pytest tests -q` and `cd web && npx vitest run` — Expected: all pass.
- [ ] **Step 6: Commit** `feat: measured flat solve times; Al6061 real check`

Not in this plan (spec "Sonra"): real-ANSYS ters çözüm on the Al6061 test.
