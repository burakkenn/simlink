# Eğrinin Sonunu Bul (Ters Çözüm) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Find the post-necking part of the hardening curve by repeatedly solving the tensile specimen in ANSYS until its force–elongation curve matches the test, and let the user apply or download the result.

**Architecture:** Pure math in new `simlink/calibrate.py` (Ling tail, target range, mismatch, bounded search driving a solve callback). `TensileTemplate` gains a `run_to` mode (pull to a target strain, no 98 % cut). New `webapi/calib.py` runs the search in a background thread like `jobs.Job`, sharing the one-ANSYS-at-a-time rule; new routes under `/api/calibrate`. New `InverseCard.svelte` on the tensile tab.

**Tech Stack:** Python, numpy, scipy (`minimize_scalar`), PyMAPDL, FastAPI, Svelte 5, Plotly, vitest, Playwright.

**Spec:** `docs/superpowers/specs/2026-12-07-inverse-tail-design.md` (preview `2026-12-07-inverse-tail-preview.png`)

## Global Constraints
- Ling tail exactly as the spec; `w ∈ [0, 1]`, `xatol=0.01`, `MAX_EVALS = 40`, settle limit `FIT_LIMIT_PCT = 2.0`, edge warning when w ≤ 0.02 or ≥ 0.98.
- Tail: 25 points, plastic strain from εp_u to 1.5, strictly increasing. Fracture: first consecutive drop > 5 % of UTS.
- A run that does not reach 95 % of the target range end scores `1e9`.
- Never modify MaterialFit. UI copy Turkish, as in the preview. Normal run and calibration never run at once (409 `Zaten bir çözüm sürüyor.`).

## Review Focus
- Test curve without any post-UTS points (data ends at UTS) → card explains "testte boyun sonrası veri yok", button disabled; no crash.
- ANSYS fails (ConvergenceError) at some w → that trial scores 1e9, search continues; all fail → status hata with Turkish message.
- Durdur mid-search → best result so far kept and shown as "durduruldu", apply still allowed.
- Material changed after a calibration → stale result cannot be applied (409 "Malzeme değişti").
- Apply → notched tab's next run uses the new table (source text shows "ters çözüm").

---

### Task 1: `simlink/calibrate.py` math and search
**Files:** create `simlink/calibrate.py`; test `tests/test_calibrate.py`.

**Interfaces — Produces:**
- `ling_table(m: Material, w: float) -> pd.DataFrame` (COLS headers).
- `uts_point(m: Material) -> tuple[float, float]` true (ε_u, σ_u).
- `target_range(m: Material) -> tuple[np.ndarray, np.ndarray] | None` — test eng (strain, stress) from UTS to before fracture; `None` if fewer than 3 post-UTS points.
- `mismatch_pct(eng_curve, target) -> float` — mean |Δσ|/σ % on target strains; `1e9` if the curve ends before 95 % of the last target strain.
- `with_table(m: Material, table, note: str) -> Material` — copy with new table and `source + note`.
- `@dataclass Trial(w: float, pct: float, eng_curve: list)`; `@dataclass Fit(w, pct, settled: bool, edge: bool, trials: list[Trial], table: DataFrame, stopped: bool)`.
- `fit(m: Material, solve: Callable[[Material], list[tuple[float, float]]], on_trial: Callable[[Trial], None] | None = None, max_evals=MAX_EVALS) -> Fit` — `solve` returns the eng curve or raises `ConvergenceError` (→ 1e9); `on_trial` may raise `StopFit` to end early with the best so far (`stopped=True`).

- [ ] Tests: `test_ling_continuous_at_uts` (value and slope at ε_u equal σ_u, for w 0 / 0.5 / 1), `test_ling_table_increasing_and_keeps_known_part`, `test_target_range_cuts_fracture` (synthetic drop 10 % → range ends before it), `test_target_range_none_without_post_uts`, `test_mismatch_short_curve_is_1e9`, `test_fit_finds_w` (stub solve whose mismatch is |w−0.6| → w within 0.02, ≤ 40 trials, settled), `test_fit_failed_trial_scores_1e9`, `test_fit_edge_flag` (optimum at 1.0), `test_fit_stop_keeps_best`.
- [ ] RED → implement → `pytest tests/test_calibrate.py` → commit `feat: Ling tail and bounded search for the post-necking curve`.

### Task 2: Tensile `run_to` mode + fake
**Files:** `simlink/templates/tensile.py`, `webapi/fake.py`; tests `tests/test_tensile.py`, `tests/test_api.py` (fake), mapdl test in `tests/test_tensile_mapdl.py` (or the existing mapdl test file).

**Interfaces — Consumes:** Task 1 `target_range`. **Produces:** `TensileTemplate(material, run_to: float | None = None)`; with `run_to` set, step 3 pulls until the extensometer strain passes `1.05 * run_to` (grip displacement estimated as gauge elongation + elastic rest, with margin) and `_outputs` trims the curve at `1.05 * run_to` instead of the 98 % drop; `reached` means the curve got there.
- Fake: post-peak force × (table stress at εp_u+0.3) / (Ling w=0.6 stress there), so a fake search settles near 0.6; fake curve extends to `1.05 * run_to`.
- [ ] Tests: `test_run_to_trims_at_target` (pure `_outputs`), `test_fake_run_to_reaches_target`, mapdl `test_run_to_real` (ornek_celik, level 0: curve reaches target, skip without VPN).
- [ ] RED → implement → pytest → commit `feat: tensile run_to mode pulls past the neck to a target strain`.

### Task 3: Background calibration job + API
**Files:** create `webapi/calib.py`; `webapi/main.py`, `webapi/jobs.py` (shared busy check), `webapi/serialize.py`; test `tests/test_calib_api.py`.

**Interfaces — Produces (JSON):** `POST /api/calibrate {params: dict, mesh_level: int}` → status; `GET /api/calibrate` → `{state, i, max, trials:[{w,pct}], best:{w,pct,settled,edge}|null, old_curve, new_curve, old_table, new_table, test_curve, error, folder, stale}`; `POST /api/calibrate/stop`; `POST /api/calibrate/apply` → material_answer of the new material; `GET /api/calibrate/csv` → `egri.csv`.
- States reuse `jobs` names (`ANSYS açılıyor`, `çözülüyor`, `bitti`, `durduruldu`, `hata`). One MAPDL session for the whole search; `denemeler.csv` + `egri.csv` written in `<run folder>/ters_cozum/` after every trial.
- 409 when the other job is busy; 422 `Önce test eğrili bir malzeme yükle.` / `Testte boyun sonrası veri yok.`; apply 409 `Malzeme değişti; ters çözümü yeniden çalıştır.` when `app.state.material` is not the one calibrated.
- [ ] Tests (fake): `test_calibrate_fake_settles` (w≈0.6, settled, trials ≤ 40, files exist), `test_calibrate_rejects_without_test_curve`, `test_calibrate_and_run_exclusive`, `test_calibrate_stop_keeps_best`, `test_apply_changes_material_source_and_notched_uses_it`, `test_apply_stale_409`.
- [ ] RED → implement → full pytest → commit `feat: calibration job and /api/calibrate routes`.

### Task 4: InverseCard UI
**Files:** create `web/src/components/InverseCard.svelte`; `web/src/lib/api.ts`, `store.svelte.ts`, `view.ts`, `App.svelte`; tests `view.test.ts`, `store.test.ts`, `e2e/smoke.spec.ts`.
- Card after ChartPanel on the tensile tab, shown when a material is loaded; button enabled only when the last tensile job is `bitti` with a test curve; texts and two Plotly charts as in the preview; poll every `POLL_MS` while running; "Bu eğriyi kullan" calls apply and refreshes `app.material`; CSV link.
- `view.ts`: `fitSummary(best, stopped): string` — `✔ N denemede oturdu: tepeden sonra testle ortalama fark %X (eski tahminle %Y).` / `! Oturmadı — en iyi fark %X.` / edge sentence.
- [ ] Tests: vitest `fitSummary` cases; store test for start/poll/apply; e2e `tensile inverse: find the tail, apply` (fake).
- [ ] RED → implement → vitest, build, e2e → commit `feat: Eğrinin sonunu bul card`.

### Task 5: Real ANSYS check
- [ ] With VPN: ornek_celik (D=10, L0=50), run the card end to end; record trials, time, final %, screenshot; send the user the screenshot.
- [ ] Ledger the timing; commit web/dist if rebuilt.
