# MaterialFit'i SimLink'e katma (Malzeme adımı) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** MaterialFit becomes SimLink's "1 · Malzeme" step: one repo, one server, one window, one launcher; the
simulation uses exactly the material the Malzeme step shows.

**Architecture:** MaterialFit's history is brought into the SimLink repo with `git subtree`, then its parts move into
place: the `materialfit` Python package stays a package at the repo root, its FastAPI server becomes a router under
`webapi/material/` mounted at `/api/mat`, its Svelte UI moves to `web/src/material/` and is rendered as the Malzeme
step inside SimLink's `App.svelte`. The hand-off is a new SimLink endpoint that re-runs MaterialFit's own
`run_analysis` / `run_average` on the same request body the Malzeme step already sends, so the simulated table is the
one on screen by construction.

**Tech Stack:** Python 3.14, FastAPI, pandas, PyMAPDL; Svelte 5 + TypeScript, Vite, vitest, Playwright (msedge).

**Spec:** `docs/superpowers/specs/2026-12-21-materialfit-merge-design.md` (approved previews: the merged-screen PNG and
the two-step navigation page shown to the user on 2026-12-21).

## Global Constraints

- Product name **SimLink**, icon S (`simlink.ico`, `assets/icon.png`). The words "MaterialFit" survive only in the
  Python package name, the README's history note and the archived repo.
- Top bar: `1 · Malzeme` | `2 · Simülasyon`; under Simülasyon a second row `Analiz:` Delikli plaka · Çekme numunesi ·
  Çentikli çekme. Geçmiş, TR/EN and theme sit in this shared bar.
- Malzeme step needs no ANSYS, VPN or PyMAPDL; its results must equal today's MaterialFit results.
- New button copy: `Simülasyona geç →` (filled primary, top of the "ANSYS'e aktar" box); summary card button
  `Malzeme adımında düzenle`; summary note `Pekleşme tablosu, numune ölçüleri ve test eğrisi Malzeme adımından geldi.`;
  empty state `Önce Malzeme adımında bir test ya da tablo yükle` with button `Malzeme adımına git`.
- Every new Turkish string gets an English entry in `i18n/en.json`. READMEs stay paired (`README.md` + `README.tr.md`).
- Python edits keep CRLF where the file has it. Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Any UI not in the approved previews (Workbench-table loading and the Numune bilgisi section in the Malzeme step) is
  shown to the user as a real-style PNG before it is coded (`C:\claude_code\CLAUDE.md`).
- No push, no repo archiving without the user's explicit "gönder".
- Checks after every task: `.venv/Scripts/python.exe -m pytest -q`, `cd web && npx vitest run`,
  `npx svelte-check --threshold error` (0 errors), `npx vite build`; e2e
  (`timeout 600 npx playwright test --trace off --reporter=line`) at the end of every UI task.

## Review Focus

1. **Material changed after a solve:** the user edits the E range in Malzeme and comes back; the summary must show
   the new values and the old results stay labelled as the old inputs (Task 6, `material change marks results stale`).
2. **App opened on Simülasyon with a remembered work whose file is gone** (files cleared from `%LOCALAPPDATA%`): show
   the empty state, never a crash or a half-filled summary (Task 5, `restore with missing file shows empty state`).
3. **Average with one specimen excluded:** only included specimens' curves go to the comparison, E/table are the
   average's (Task 3, `fit_average_uses_included_only`).
4. **Force–extension data without A₀/L₀:** "Simülasyona geç" must not send a material; the Malzeme step's own error
   shows (Task 3, `fit_force_extension_needs_area`).
5. **Old MaterialFit recent works and settings** must appear after the switch (Task 2 settings import; Task 8 port 8502).

---

### Task 1: Bring MaterialFit into the repo with its history; Python package and tests green

**Files:**
- Subtree: `git subtree add --prefix=_mf C:/claude_code/materialfit main` (then moved out of `_mf/`)
- Move: `_mf/materialfit/` → `materialfit/`; `_mf/server/` → `webapi/material/`; `_mf/tests/` → `tests/material/`;
  `_mf/samples/` → `samples/`; `_mf/validation/` → `validation/material/`; `_mf/docs/img`-type images →
  `docs/img/material/`; `_mf/docs/*.md` and `_mf/docs/superpowers/**` → `docs/material/`; `_mf/assets/` icons are
  dropped (SimLink keeps its own); `_mf/web/` → kept at `_mf/web/` until Task 4; `_mf/i18n/en.json` merged in Task 4.
- Modify: `pyproject.toml`, `requirements.txt` (union of both), `setup_env.py` (delete), README mention of it (Task 9).
- Modify: every path that pointed at the old layout (`grep -rn "materialfit/validation\|samples/\|server\." --include=*.py`).
- Test: `tests/material/` (MaterialFit's tests), `tests/` (SimLink's).

**Interfaces:**
- Produces: `import materialfit...` works from the repo root without `.pth`; `webapi.material` is a package
  (`__init__.py`) whose modules keep their names (`main.py`, `store.py`, `settings.py`, `serialize.py`, `summary.py`,
  `i18n.py`).

- [ ] **Step 1:** Commit or stash nothing pending in either repo; `git subtree add` as above. Expected: one merge
  commit, `git log --oneline -- _mf/materialfit/pipeline.py` shows MaterialFit's commits.
- [ ] **Step 2:** `git mv` the folders as listed (one commit, message `chore: move MaterialFit into place`).
- [ ] **Step 3:** Rename colliding test files under `tests/material/` with a `mf_` prefix (`test_i18n.py`,
  `test_launcher.py`, `test_readme.py`, `test_tensile.py` collide) and add `tests/material/__init__.py` only if pytest
  needs it for unique module names.
- [ ] **Step 4:** Fix imports `from server...` → `from webapi.material...` and path constants (`REPO`, `SAMPLE_PATH`,
  validation paths). Remove the `.pth` file from `.venv` so the test run proves the in-repo package is used.
- [ ] **Step 5:** Run `pytest -q`. Expected: SimLink 341 passed/11 skipped plus MaterialFit's 292 (minus the launcher
  and README tests, which are skipped with reason "merged in Task 8/9" until those tasks), 0 failed.
- [ ] **Step 6:** Commit `chore: MaterialFit package and tests run inside SimLink`.

### Task 2: One server: MaterialFit routes under `/api/mat`, shared settings

**Files:**
- Modify: `webapi/material/main.py` → expose `router = APIRouter(prefix="/api/mat")` and
  `def register(app: FastAPI, spath: Path) -> None` (exception handlers for `InputError`, store configure under
  `spath.parent / "files"`); drop its own `create_app`, `/api/health`, `/api/settings`, static mount.
- Create: `webapi/material/analysis.py` holding `run_analysis`, `run_average`, `analyze_specimen` and the request
  models `AnalyzeIn`, `SpecimenIn`, `AverageIn` moved out of `main.py` unchanged.
- Modify: `webapi/main.py` (`create_app` calls `material.register(app, spath)` before the static mount).
- Modify: `webapi/settings.py`: `load()` merges, once, `theme`/`lang` from `%LOCALAPPDATA%\MaterialFit\settings.json`
  when SimLink's file lacks them, and adds key `step: "mat" | "sim"` (default `"mat"`).
- Test: `tests/material/test_*` API tests switch their client to `webapi.main.create_app` and prefix paths with `/api/mat`;
  `tests/test_settings.py`.

**Interfaces:**
- Produces: `webapi.material.analysis.run_analysis(body: AnalyzeIn) -> tuple[Analysis, tuple[float, float]]`,
  `run_average(body: AverageIn) -> tuple[AverageResult, list[int], list[dict]]` (same returns as today's `main.py`).
- Produces: routes `/api/mat/load`, `/api/mat/analyze`, `/api/mat/export/{csv,apdl,summary}`, `/api/mat/average`,
  `/api/mat/average/{summary,csv,apdl}`, `/api/mat/sample`. Settings: `GET/PUT /api/settings` with `step`.

- [ ] **Step 1: failing test** `test_settings_imports_materialfit_once`: a fake `MaterialFit/settings.json` with
  `{"theme":"dark","lang":"en"}` and no SimLink file → `load()` returns `theme == "dark"`, `lang == "en"`, `step == "mat"`;
  after `save()` of `lang="tr"` a second `load()` keeps `"tr"`.
- [ ] **Step 2:** Run it, expect FAIL; implement; expect PASS.
- [ ] **Step 3:** Move routes and models as above; run `pytest -q`, expect all green.
- [ ] **Step 4:** Commit `feat: MaterialFit API under /api/mat in the SimLink server`.

### Task 3: Hand-off backend: material from the Malzeme step's own request

**Files:**
- Modify: `simlink/materials.py`: add `extra: list[dict] | None = None` to `Material` (each
  `{"name": str, "strain": list[float], "stress": list[float]}`, engineering), and
  `def material_from_fit(analysis, strain, stress, nu: float, source: str, extra: list[dict] | None = None) -> Material`
  (same yield/table check and message as `material_from_test`).
- Modify: `webapi/main.py`: `class FitIn(BaseModel): single: AnalyzeIn | None = None; average: AverageIn | None = None;
  specimen: SpecimenIn | None = None` (SimLink's own `SpecimenIn`; MaterialFit's is imported as
  `MatSpecimenIn` to avoid the clash; exactly one of single/average) and `POST /api/material/fit` returning
  `material_answer(m, spec)`; it stores `m` where `/api/material` stores its result today.
- Modify: `simlink/templates/tensile.py`, `simlink/report.py`, `web/.../ChartPanel.svelte` only as far as needed to draw
  `extra` curves the way notched `test_curves` are drawn (grey, labelled by name). Comparison is in engineering
  stress–strain, so specimens of different size need no rescaling (spec's scaling rule is met without a note).
- Test: `tests/test_material_fit.py`.

**Interfaces:**
- Consumes: `run_analysis`, `run_average` (Task 2).
- Produces: `POST /api/material/fit` → same JSON as `POST /api/material` (`E`, `nu`, `table`, `source`, `fills`,
  `missing`, plus `extra` names).

- [ ] **Step 1: failing tests**
  - `test_fit_defaults_equal_material_from_test`: `T_020_A_1_001_022_03.csv` (stress–strain, `Strain`/`Stress_MPa`,
    ν 0.33): `material_from_fit` table and E equal `material_from_test` (`np.allclose`, rtol 1e-12).
  - `test_fit_follows_E_fixed_and_range`: with `E_fixed=68900` and `range=(40, 120)` the table equals the rows of
    `/api/mat/export/csv` for the same body.
  - `test_fit_average_uses_included_only`: three specimens, one `included=False` → E/table equal `/api/mat/average/csv`,
    `len(extra) == 2`.
  - `test_fit_force_extension_needs_area`: force–extension body without A0 → 422 with MaterialFit's own message.
  - `test_fit_rejects_both_or_neither`: `single` and `average` both or neither → 422.
- [ ] **Step 2:** Run, expect FAIL. Implement. Run, expect PASS; full `pytest -q` green.
- [ ] **Step 3:** Commit `feat: material for the simulation from the Malzeme step's request`.

### Task 4: One web app: MaterialFit UI moved under `web/src/material/`

**Files:**
- Move: `_mf/web/src/{components,charts,lib}` → `web/src/material/{components,charts,lib}`; `_mf/web/src/App.svelte` →
  `web/src/material/MaterialStep.svelte`; delete `_mf/` afterwards.
- Dedupe into `web/src/lib/`: files identical in both trees (`segPill.ts`, `tip.ts`, `translate.ts`, `theme.ts`,
  `i18n.svelte.ts` if identical after the catalogue path change; check with `diff`). Files that differ stay in
  `material/lib/`. `material/lib/sym.ts` is replaced by SimLink's `sym.ts` after adding `Rp0,2`/`Rp0.2` → R p0,2 and
  `εp` → ε p to `i18n/symbols.json`; its tests move into `lib/sym.test.ts`.
- Modify: `material/lib/api.ts` base path `/api` → `/api/mat` (settings calls stay `/api/settings`).
- Merge: `_mf/i18n/en.json` into `i18n/en.json` as extra top-level sections prefixed `Malzeme: ` (only conflict:
  `"Poisson ν"`; SimLink's `"Poisson's ratio ν"` wins).
- Merge: `web/package.json` dependencies (union; same versions where both have them).
- Test: all vitest files from both trees.

**Interfaces:**
- Produces: `MaterialStep.svelte` with props `{ embedded: boolean }`; when `embedded`, it hides its own name, TR/EN
  and theme controls. Its store instance is exported as `material` from `web/src/material/lib/store.svelte.ts`
  (singleton, as today).

- [ ] **Step 1:** Move and dedupe; `npx svelte-check --threshold error` → 0 errors (the old MaterialFit `diff.ts`
  error is fixed here: cast the `E_fixed` union to `number | null` where `diff.ts:18` passes it).
- [ ] **Step 2:** `npx vitest run` → SimLink 83 + MaterialFit 72 tests pass (minus duplicates removed by the dedupe).
- [ ] **Step 3:** `npx vite build` OK. Commit `chore: MaterialFit UI inside the SimLink web app`.

### Task 5: The two-step shell

**Files:**
- Modify: `web/src/components/TopStrip.svelte`: first segment `1 · Malzeme | 2 · Simülasyon` (`use:segPill`), second
  row `Analiz:` with today's template buttons, shown only on `sim`. Geçmiş button only on `sim`.
- Modify: `web/src/App.svelte`: `app.step` (`'mat' | 'sim'`, persisted via `/api/settings` `step`) renders
  `<MaterialStep embedded />` or today's simulation layout.
- Modify: `web/src/material/lib/store.svelte.ts`: on start, reopen the newest recent work automatically
  (`works.listWorks(kv)[0]`); if its file is gone, start empty without an error banner.
- Test: `web/src/lib/store.test.ts`, `web/e2e/merge.spec.ts`.

**Interfaces:**
- Consumes: `MaterialStep` (Task 4). Produces: `app.step`, `app.setStep(s: 'mat' | 'sim'): void`.

- [ ] **Step 1: failing tests** — vitest `restore reopens newest work` and `restore with missing file shows empty state`;
  e2e `opens on the last step` (set step to sim, reload, Analiz row visible) and `first start opens Malzeme`.
- [ ] **Step 2:** Implement; tests pass; full e2e green (existing SimLink e2e first click `2 · Simülasyon`).
- [ ] **Step 3:** Commit `feat: two-step top bar, Malzeme and Simülasyon`.

### Task 6: Hand-off UI: "Simülasyona geç →" and the summary card

**Files:**
- Modify: `web/src/material/components/AnsysBox.svelte`: `Simülasyona geç →` primary button at the top; disabled with
  the reason (`tip`) when there is no result. Click: `app.useFitMaterial()` then `app.setStep('sim')` and template
  `tensile` unless the current template is `notched`.
- Create: `web/src/components/MaterialSummary.svelte` (replaces `MaterialCard.svelte` file loading for tensile and
  notched): chip with file name, `E`, `R<sub>p0,2</sub>`, `UTS`, `ν`, button `Malzeme adımında düzenle`, the note line;
  empty state as in Global Constraints.
- Modify: `web/src/lib/store.svelte.ts`: `useFitMaterial()` posts `{single}` or `{average}` built from the material
  store's current request body to `/api/material/fit`; a `$effect` re-sends when the material store's request body
  changes while a material from the fit is in use; the existing "inputs changed" staleness applies.
- Test: e2e `merge.spec.ts`.

**Interfaces:**
- Consumes: `POST /api/material/fit` (Task 3); material store getters `requestBody(): AnalyzeIn | null`,
  `averageBody(): AverageIn | null` (add them in `material/lib/store.svelte.ts`, built exactly like today's
  `/analyze` and `/average` calls).
- Produces: `app.useFitMaterial(): Promise<void>`.

- [ ] **Step 1: failing e2e tests** — `hand-off: Malzeme → Simülasyona geç → Çekme numunesi ready` (summary shows
  `T_020_A_1`, Çöz enabled); `material change marks results stale` (solve, back to Malzeme, change range, back: summary
  E changed, results flagged); `empty Simülasyon points to Malzeme` (button navigates).
- [ ] **Step 2:** Implement; tests pass; whole e2e green. Commit `feat: hand-off from Malzeme to Simülasyon`.

### Task 7: (preview gate) Workbench table and Numune bilgisi in the Malzeme step

**Files:**
- Create: real-style PNG previews (scratchpad) of (a) the Malzeme step's empty screen with a second entry
  `Workbench tablosu yükle` (table + E + ν) and (b) the `Numune bilgisi` section (shape Yuvarlak/Yassı, sizes, L₀),
  always visible. **Send to the user; wait for approval before Step 2.**
- Modify (after approval): `material/components/TopStrip.svelte` / `DropZone.svelte` for the table entry;
  `material/lib/store.svelte.ts` keeps `specimen: {shape, D?, W?, t?, L0?}`; force–extension takes A₀ from it
  (A0Calc stays as the calculator for it); `FitIn.specimen` carries it; `/api/material/fit` accepts
  `table: {file_id, E, nu}` as a third source using `material_from_csv`.
- Remove: `web/src/components/MaterialCard.svelte` and its e2e paths, once notched and tensile both read from Malzeme.
- Test: e2e `notched with a Workbench table from Malzeme` (the AP50 steps of today's notched test, table loaded in
  Malzeme); `stress–strain without sizes gives default boxes`; pytest `test_fit_table_source`.

- [ ] **Step 1:** Previews sent; user approval recorded in the spec.
- [ ] **Step 2:** Failing tests, implement, pass, full suite green, commit `feat: Workbench table and specimen info in Malzeme`.

### Task 8: Launcher, port and shortcut

**Files:**
- Modify: `launcher.pyw`: `free_port(preferred=8502)` (MaterialFit's port: its recent works live in that origin's
  localStorage), scan `8503..8699`; window title `SimLink`.
- Merge: `tests/material/test_mf_launcher.py` into `tests/test_launcher.py` (drop duplicates), unskip.
- Remove: `setup_env.py` and its README lines. Desktop: `MaterialFit.lnk` → delete (ask the user first; it is on their
  desktop), `SimLink.lnk` unchanged.
- [ ] **Step 1:** `test_launcher_prefers_8502` failing → implement → pass. Commit `feat: one launcher on MaterialFit's port`.

### Task 9: One README pair, screenshots, final check

**Files:**
- Modify: `README.md`, `README.tr.md`: intro tells one story (Malzeme step works without ANSYS → Simülasyon);
  MaterialFit's validation section and table move in under the Malzeme step; links to `validation/material/`.
- Create: new screenshots (`docs/img/app*.png` with the two-step bar, `docs/img/material*.png`); simulation pictures
  need real ANSYS (ask the user to open the ITÜ VPN), same inputs as 2026-12-19.
- Merge: `tests/material/test_mf_readme.py` into `tests/test_readme.py`, unskip.
- [ ] **Step 1:** README text + images; `pytest -q`, vitest, build, e2e all green.
- [ ] **Step 2:** Spec's done-check by hand: defaults → flat `T_020_A_1` largest difference 0.14 %, UTS +0.9 % (real ANSYS).
- [ ] **Step 3:** Commit `docs: one README for SimLink with the Malzeme step`. Then ask the user before
  `git push` and before archiving `burakkenn/materialfit` (README note "SimLink'in Malzeme adımı oldu" + `gh repo archive`).
