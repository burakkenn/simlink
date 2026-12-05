# SimLink UI (MaterialFit look) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace SimLink's Streamlit UI with a Svelte 5 + FastAPI app that looks like MaterialFit, runs solves as a background job with live progress and a Stop button.

**Architecture:** The Python core (`simlink/`) is unchanged except for an optional `on_update` callback in `run_study`. A new FastAPI package `webapi/` exposes templates, material loading, the case grid and a single background job (thread). A new `web/` (Svelte 5 + Vite + TS, copied styling from MaterialFit) polls the job every 500 ms. The `launcher.pyw` starts uvicorn instead of Streamlit.

**Tech Stack:** Python 3.14, FastAPI, uvicorn, python-multipart, httpx (TestClient), pytest; Svelte 5, Vite 8, TypeScript, plotly.js-basic-dist-min, vitest, Playwright (Edge).

**Spec:** `docs/superpowers/specs/2026-12-05-simlink-ui-design.md`

## Global Constraints

- **Never modify anything under `C:\claude_code\materialfit`.** Copy files from it.
- **Core behaviour unchanged.** The only change to `simlink/` is the optional
  `on_update(results, folder)` hook in `runner.run_study`. Its default does nothing.
- **The backend package is named `webapi`, not `server`.** MaterialFit's root is on `sys.path`
  through `materialfit_path.pth`, and it has its own `server` package, so that name would collide.
- **One job at a time.** A second `POST /api/run` while a job runs → 409 with the message
  "Zaten bir çözüm sürüyor."
- **Error JSON shape:** `{"error": {"message": str, "field": str}}`, same as MaterialFit.
- **Job states:** `boşta`, `ANSYS açılıyor`, `çözülüyor`, `bitti`, `durduruldu`, `hata`.
- **Stop timing:** a stop takes effect between cases. The UI shows
  "Durduruluyor… (bu durum bitince)".
- **Top strip when idle:** "Boşta · çözümde İTÜ VPN gerekir". There is no "hazır" state.
- **Fake mode is for tests only.** `SIMLINK_FAKE_MAPDL=1` swaps in a fake MAPDL factory and
  fake template solves inside `webapi/fake.py`. Template code never reads this variable.
- **Language and formatting.**
  - All UI text is Turkish.
  - Numbers follow the `fmt` rule: integers, or values with 1000 ≤ |v| < 1e9, print with 0
    decimals; anything else prints with 4 significant digits.
- **Web versions** are the same as MaterialFit's `web/package.json`. Add no extra dependency:
  the Markdown for "Model nasıl kuruldu?" uses a small hand-written converter.
- **`web/dist/` is committed** so that the desktop shortcut needs no Node.
- **No GitHub push.**

## Review Focus

1. Stop pressed while ANSYS is still starting. Expected: the job ends as `durduruldu`. No case
   is solved after start-up, every case is marked `STOPPED_MSG`, and ANSYS is closed.
2. VPN off. Expected: the job goes to `hata` with the Turkish `MapdlUnavailable` text, no run
   folder exists, and a new run can be started afterwards.
3. Template switched in the UI while a job runs. Expected: the job keeps running and its
   results stay visible for the template that is running. `POST /api/run` returns 409.
4. Tensile run with no material loaded. Expected: 422 with field `material` and the Turkish
   message "Önce malzemeyi yükle."
5. Sweep producing invalid cases (e.g. d ≥ W). Expected: `POST /api/cases` reports the counts.
   The run marks those cases `geçersiz` without starting ANSYS if all are invalid. The job
   becomes `bitti`.

---

### Task 1: `on_update` hook in the runner

**Files:**
- Modify: `simlink/runner.py` (`run_study`)
- Test: `tests/test_runner.py`

**Interfaces:**
- Produces: `run_study(template, cases, mapdl_factory=start_mapdl, progress=..., out_root=None, on_update=lambda results, folder: None)`
  - Called once right after the folder is created, with `results == []`.
  - Called again after every `_write`, with the live list.
  - Anything it raises is treated as an interruption by the existing `except BaseException` path.

- [ ] **Step 1: Write failing tests** in `tests/test_runner.py`:
  - `test_on_update_called_after_folder_and_each_case`: 3 cases. Record
    `(len(results), folder)` on each call. Expect `[(0, f), (1, f), (2, f), (3, f)]`, with
    `f` the returned folder.
  - `test_on_update_raise_stops_and_marks_rest`: raise a custom `class Stop(Exception)` once
    `len(results) == 1`. Expect:
    - `pytest.raises(Stop)`;
    - `results.csv` has 3 rows: row 1 `tamam`, rows 2–3 `hata` with `STOPPED_MSG`;
    - `FakeMapdl.exited`.
  - `test_on_update_raise_before_first_case`: raise at the very first call (`len == 0`).
    Expect: all 3 cases are `STOPPED_MSG`, no `template.solve` call, and `exited`.
- [ ] **Step 2:** Run `.venv\Scripts\pytest tests/test_runner.py -q`.
  Expected: the 3 new tests FAIL (unexpected keyword `on_update`).
- [ ] **Step 3: Implement.** Call `on_update(results, folder)` right after `_make_folder`, and
  again after each `_write(...)`.
- [ ] **Step 4:** Run `.venv\Scripts\pytest -q`.
  Expected: all pass; the mapdl tests are skipped.
- [ ] **Step 5:** Commit `feat: on_update hook in run_study`.

### Task 2: `webapi` skeleton (health, settings, templates, static)

**Files:**
- Create: `webapi/__init__.py`, `webapi/main.py`, `webapi/settings.py`
  (copy of MaterialFit's, with the folder `SimLink`)
- Modify: `requirements.txt`
  - add `fastapi`, `uvicorn`, `python-multipart`, `httpx`
  - keep `streamlit` until Task 8
- Test: `tests/test_api.py`

**Interfaces:**
- Produces: `create_app(dist_dir=None, settings_path=None, mapdl_factory=None, out_root=None) -> FastAPI`
  - `mapdl_factory=None` means `session.start_mapdl`, or the fake factory when
    `SIMLINK_FAKE_MAPDL=1`.
  - The module-level `app = create_app()` is what uvicorn loads.
- `error_response(status, message, field)` and the exception handlers work as in MaterialFit.
  `ValueError` → 422 with field `genel`.
- `GET /api/templates` returns:
  - `[{key, title, explanation_md, main_output, params: [{name, label, unit, default, min, max}]}]`
    for `plate` and `tensile`;
  - the tensile param list comes from `TensileTemplate.params`, which is a class attribute and
    needs no material.

- [ ] **Step 1: Write failing tests** with `fastapi.testclient.TestClient`:
  - `test_health` → `{"ok": True}`.
  - `test_settings_roundtrip`: write to a `tmp_path` settings file.
  - `test_templates_lists_both`: keys `["plate", "tensile"]`; the plate `d` default is 10.
  - `test_spa_fallback_serves_index`: use a `tmp_path` dist containing an `index.html`.
- [ ] **Step 2:** Run `.venv\Scripts\pip install fastapi uvicorn python-multipart httpx`, then
  `pytest tests/test_api.py -q`. Expected: FAIL (`ModuleNotFoundError: webapi`).
- [ ] **Step 3: Implement** `webapi/main.py` and `webapi/settings.py`.
- [ ] **Step 4:** Run `pytest -q`. Expected: all pass.
- [ ] **Step 5:** Commit `feat: webapi skeleton`.

### Task 3: Material endpoints

**Files:**
- Create: `webapi/store.py` (in-memory `file_id` → saved upload path + name; at most 20 entries)
- Create: `webapi/serialize.py`
- Modify: `webapi/main.py`
- Test: `tests/test_api.py`

**Interfaces:**
- Consumes: `materials.read_columns`, `material_from_test`, `material_from_csv`, and
  `materialfit.io.guess_columns`.
- `POST /api/material/load` (multipart `file`):
  - Saves the upload to `%LOCALAPPDATA%\SimLink\uploads`.
  - Returns `{file_id, name, columns, guess:[xi,yi], is_sample:false}`.
- `POST /api/material/sample`: the same for MaterialFit's `samples/ornek_celik.csv`, with
  `is_sample:true` and `defaults {A0:78.5, L0:50}`.
- `POST /api/material` with body
  `{source:"test"|"csv", file_id, mode?, x_col?, y_col?, A0?, L0?, E?, nu}`:
  - On success it stores the `Material` as `app.state.material` and returns
    `{E, yield_stress, source, test_curve:[[e,s]...]|null}`.
  - `yield_stress` is the first stress in the table.
  - A `ValueError` gives 422 with field `material`.
- `serialize.case_json(r: CaseResult) -> dict` returns
  `{params, status, outputs, reference, ref_error_pct, mesh_change_pct, flags, message}`:
  - list/tuple outputs become `[[x,y],...]`;
  - `NaN` becomes `null`.

- [ ] **Step 1: Write failing tests:**
  - `test_sample_then_material_test_source`: E is between 150000 and 250000, and `test_curve`
    is not empty.
  - `test_material_csv_missing_columns_422`: field `material`; the message contains "CSV başlıkları".
  - `test_material_bad_file_id_422`.
  - `test_case_json_converts_tuples_and_nan`.
- [ ] **Step 2:** Run `pytest tests/test_api.py -q`. Expected: the new tests FAIL with 404.
- [ ] **Step 3: Implement.**
- [ ] **Step 4:** Run `pytest -q`. Expected: all pass.
- [ ] **Step 5:** Commit `feat: material endpoints`.

### Task 4: Cases, background job, run endpoints, fake mode

**Files:**
- Create: `webapi/jobs.py`, `webapi/fake.py`
- Modify: `webapi/main.py`
- Test: `tests/test_jobs.py`, `tests/test_api.py`

**Interfaces:**
- `POST /api/cases` takes `{template, base:{name:value}, sweep:{name:[start,stop,n]}}`.
  - It returns `{n, n_invalid, first_reason}`.
  - A `grid` error gives 422 with field `sweep`.
  - For `tensile`, `sweep` is ignored and the result is a single case.
- `jobs.Job` (one instance per app):
  - `start(template, cases, mapdl_factory, out_root)`
  - `status() -> dict`, returning `{state, i, n, rows:[case_json], folder, error, stopping, template}`
  - `stop()`
  - `StopRequested(Exception)`
- How the job thread drives `run_study`:
  - It calls `run_study(..., progress=lambda i, n: ..., on_update=...)`.
  - The state is `ANSYS açılıyor` until the first `on_update`, then `çözülüyor`.
  - `on_update` stores the rows and the folder, and raises `StopRequested` if stop was requested.
  - When `run_study` returns: `bitti`.
  - On `StopRequested`: `durduruldu`; the rows are read from the last `on_update` plus the
    stopped rows. The runner rewrote `results.csv`, so rebuild the rows as the `on_update` rows
    followed by `CaseResult(p, "hata", message=STOPPED_MSG)` for the remaining cases.
  - On `MapdlUnavailable`: `hata`, with `error = str(exc)`.
  - On any other exception: `hata`, with `error = "Beklenmeyen hata: ..."`.
- A stop requested while ANSYS is starting takes effect at the first `on_update`, which is
  called before any case.
- Run endpoints:
  - `POST /api/run` takes the same body as `/api/cases`. The tensile template is built with
    `make_tensile(app.state.material)`; with no material → 422 `material`
    "Önce malzemeyi yükle.". A running job → 409.
  - `GET /api/run` returns `status()`.
  - `POST /api/run/stop` → `{ok:true}`.
  - `GET /api/run/csv` returns the `results.csv` file, or 404 with field `run`.
- `fake.py`:
  - `fake_factory()` returns an object with `exit()` and `directory = tempdir`.
  - `patch_templates()` monkeypatches `solve` on the plate and on `TensileTemplate`:
    - plate: `{kt_net: heywood·(1+0.002·(1-level)), sigma_max, sigma_net, u_end}`;
    - tensile: build the curve from the material's engineering curve, with keys
      `F_max, F_elastic, uts_sim, curve, eng_curve`, plus `compare_to_test`.
  - Each fake solve sleeps `SIMLINK_FAKE_DELAY` seconds (default 0.3) so that progress can be
    seen.
  - `create_app` calls `patch_templates()` only when `SIMLINK_FAKE_MAPDL=1`.

- [ ] **Step 1: Write failing tests** in `tests/test_jobs.py`, using the runner `FakeTemplate`
  pattern and a `threading.Event` to hold the solve:
  - `test_job_runs_to_bitti`
  - `test_job_progress_states`: see `ANSYS açılıyor`, then `çözülüyor` with `i` growing.
  - `test_stop_between_cases_gives_durduruldu`: 3 cases, stop after case 1. Expect rows
    `tamam`, `hata`, `hata`, and `folder` set.
  - `test_stop_during_start`: the factory blocks on an Event; call `stop()`, then release it.
    Expect `durduruldu`, no `solve` call, and the mapdl exited.
  - `test_unavailable_gives_hata_and_allows_restart`
  - `test_second_start_while_running_raises`

  And in `tests/test_api.py` (with `SIMLINK_FAKE_MAPDL=1` via `monkeypatch.setenv` before
  `create_app`):
  - `test_cases_counts_invalid`: `d` swept 10→60 in 6 steps with W=50. Expect `n_invalid >= 1`.
  - `test_run_plate_fake_to_bitti_and_csv`: poll until done, then `GET /api/run/csv` → 200.
  - `test_run_tensile_without_material_422`
  - `test_run_409_while_running`
- [ ] **Step 2:** Run `pytest tests/test_jobs.py tests/test_api.py -q`. Expected: the new tests FAIL.
- [ ] **Step 3: Implement** `jobs.py`, `fake.py` and the endpoints.
- [ ] **Step 4:** Run `pytest -q`. Expected: all pass.
- [ ] **Step 5:** Commit `feat: background job, run endpoints, fake mode`.

### Task 5: Web scaffold, styling, lib logic

**Files:**
- Create: `web/`, with these copied from MaterialFit and adapted:
  - `package.json` (name `simlink-web`), `vite.config.ts`, `tsconfig.json`, `index.html`
    (title SimLink, favicon from `assets/icon.png`)
  - `src/main.ts`, `src/styles/tokens.css`, `src/styles/base.css`
  - `src/lib/theme.ts`, `src/charts/theme.ts`
  - `src/components/{Icon,Field,NumberBox,ThemeToggle}.svelte`
- Create: `src/lib/api.ts` (types plus fetch helpers for every endpoint in Tasks 2–4; an error
  throws `ApiError(message, field, status)`)
- Create: `src/lib/format.ts` (`fmt`), `src/lib/markdown.ts` (`mdToHtml`)
- Create: `src/lib/store.svelte.ts` (app state, `startPolling`, `stopPolling`)
- Test: `src/lib/format.test.ts`, `src/lib/markdown.test.ts`, `src/lib/store.test.ts`
- Vite dev proxy: `/api` → `http://127.0.0.1:8651`.

**Interfaces:**
- `fmt(v: unknown): string`:
  - `39740.2` → `"39740"`
  - `2.5163` → `"2.516"`
  - `0.001234` → `"0.001234"`
  - `null` → `""`
  - strings unchanged
- `mdToHtml(md: string): string`:
  - escapes HTML first;
  - `**x**` → `<strong>`;
  - lines starting with `- ` or `1. ` → `<ul>` / `<ol>` lists;
  - blank lines separate paragraphs;
  - `` `x` `` → `<code>`.
- `store` (Svelte 5 runes class):
  - `templateKey`
  - `templates`
  - `base: Record<string, number>`
  - `sweep`
  - `material`
  - `job` (last status)
  - `selectTemplate(key)`
  - `runStudy()`
  - `stop()`
  - `isBusy` (derived: the state is `ANSYS açılıyor` or `çözülüyor`)
  - Polling: `setInterval` every 500 ms while busy; stop polling on `bitti`, `durduruldu` or `hata`.

- [ ] **Step 1:** Copy the files and run `npm --prefix web install`.
  Expected: it installs with no errors.
- [ ] **Step 2: Write failing vitest tests:**
  - `fmt` cases listed above;
  - `mdToHtml`: bold, list, script tag escaped;
  - `store`: with `fetch` mocked, `runStudy` → polls → stops polling at `bitti`.
- [ ] **Step 3:** Run `npm --prefix web test`. Expected: FAIL (modules missing).
- [ ] **Step 4: Implement** `format.ts`, `markdown.ts`, `api.ts` and `store.svelte.ts`.
- [ ] **Step 5:** Run `npm --prefix web test`. Expected: all pass.
- [ ] **Step 6:** Commit `feat: web scaffold and client logic`.

### Task 6: Screens

**Files:**
- Create: `web/src/App.svelte`
- Create components:
  - `TopStrip.svelte`: title, template segment, job status text, theme toggle
  - `MaterialCard.svelte`:
    - source segment: Test dosyası / Workbench CSV;
    - Dosya yükle and Örnek veri buttons;
    - column selects, data type, A0, L0, E, ν;
    - "Malzeme hazır: E = … GPa, akma ≈ … MPa (kaynak)";
    - errors shown under the field.
  - `ParamsCard.svelte`: number boxes, three per row; a `<details>` "Model nasıl kuruldu?"
    rendered with `mdToHtml`.
  - `SweepCard.svelte`: plate only. Pick at most 2 parameters, set start/stop/n, and show
    "Toplam N durum çözülecek (her biri ağ kontrolü için iki kez)." from `/api/cases`.
  - `RunCard.svelte` (right column):
    - Çöz / Durdur buttons and a progress bar showing `i/n`;
    - summary: n tamam out of N and the number of warnings;
    - the folder path;
    - a "Sonuç tablosunu indir (CSV)" link;
    - the job error text.
  - `ResultsTable.svelte`: status chips colored from the tokens; numbers in mono with `fmt`.
  - `ChartPanel.svelte` (Plotly, MaterialFit `baseLayout`/`axis`):
    - plate: Kt_net against d/W, series-1 markers+lines, with the Heywood curve in grey dashed;
    - tensile: engineering curve against the test curve (grey dashed);
    - below the tensile chart: "Test eğrisinden en büyük fark (UTS'ye kadar): %x, UTS farkı: %y".
- Add the status chip colors to `tokens.css`:
  - `--ok`, `--bad`, `--warn`, `--off`;
  - light and dark values for each.

- [ ] **Step 1:** Implement the components. The layout follows the spec's "Görünüm" sketch.
- [ ] **Step 2:** Run `npm --prefix web run build`. Expected: `web/dist/` is produced with no
  errors or warnings.
- [ ] **Step 3: Preview.**
  - Add a `.claude/launch.json` config `simlink` that runs `.venv/Scripts/python.exe -m uvicorn
    webapi.main:app --app-dir C:/claude_code/simlink --port 8650`, with
    `SIMLINK_FAKE_MAPDL=1`. This replaces the Streamlit entry.
  - Run `preview_start`.
  - Plate sweep: d from 5 to 25 in 5 steps → table and chart appear.
  - Tensile: Örnek veri → Çöz → curve against the test curve.
  - Press Durdur in the middle of a run → `durduruldu`.
  - Theme toggle works.
  - Check `read_console_messages` for errors.
  - Take a screenshot of the light and the dark theme.
- [ ] **Step 4:** Commit `feat: SimLink screens in MaterialFit style` (with `web/dist`).

### Task 7: Playwright e2e (fake ANSYS)

**Files:**
- Create: `web/playwright.config.ts`, adapted from MaterialFit:
  - port 8659;
  - `webServer` command `..\.venv\Scripts\python.exe -m uvicorn webapi.main:app` with
    `cwd ..`;
  - env `SIMLINK_FAKE_MAPDL=1`, `SIMLINK_FAKE_DELAY=0.05`, plus temp `LOCALAPPDATA` and
    `SIMLINK_OUT_ROOT`.
- Modify: `webapi/main.py`. The `out_root` default reads `SIMLINK_OUT_ROOT` if it is set, so
  e2e never writes into Belgeler.
- Create: `web/e2e/smoke.spec.ts`:
  - `plate sweep`: select d, set 5/25/3, Çöz → 3 rows `tamam`, and the chart has 2 traces.
  - `tensile sample`: Çekme numunesi → Örnek veri → Çöz → 1 row, and the comparison text is visible.

- [ ] **Step 1:** Write the spec and add a pytest test `test_out_root_env`.
- [ ] **Step 2:** Run `npm --prefix web run build`, then `npm --prefix web run e2e`.
  Expected: 2 passed.
- [ ] **Step 3:** Commit `test: e2e smoke with fake ANSYS`.

### Task 8: Launcher switch, Streamlit removal, docs, real ANSYS check

**Files:**
- Modify: `launcher.pyw`
  - The server command becomes
    `[python, "-m", "uvicorn", "webapi.main:app", "--host", "127.0.0.1", "--port", port]`.
  - `wait_ready` polls `/api/health`.
  - Everything else stays the same.
- Modify: `SimLink.bat` (same command).
- Delete: `app.py`, `tests/test_app.py`. Drop `streamlit` and `plotly` (Python) from
  `requirements.txt`.
- Modify: `README.md`.
  - Update the architecture and folder structure: `webapi/`, `web/`.
  - Add development and test commands like MaterialFit's, plus the Durdur behaviour and the
    job states.
- Modify: `docs/img/*`, replaced with new screenshots.
- Modify: `docs/elle-analiz-rehberi.md`, only if it refers to the Streamlit screen.
- Test: `tests/test_launcher.py`. It checks `server_cmd(python, port)`, extracted as a function
  in the launcher, against the uvicorn args.

- [ ] **Step 1:** Write the failing `test_launcher_uses_uvicorn`, which imports `launcher.pyw`
  through `importlib.machinery.SourceFileLoader`. Run it. Expected: FAIL.
- [ ] **Step 2:** Implement the launcher change and the deletions. Run
  `.venv\Scripts\pip uninstall -y streamlit`, then `pytest -q`. Expected: all pass, and nothing
  imports streamlit.
- [ ] **Step 3: Real ANSYS check (VPN on).**
  - Run `$env:SIMLINK_MAPDL="1"; pytest -m mapdl`. Expected: pass.
  - Open the desktop shortcut.
  - Run a plate sweep (d = 5–25, 5 steps). Expected: 5/5 tamam and Kt close to the guide's
    table.
  - Run a tensile case with the sample data. Expected: max diff about 1.7%.
  - Close the window in the middle of a solve. Expected: no `ANSYS261.exe` is left in
    `tasklist`.
  - Take screenshots for `docs/img`.
- [ ] **Step 4:** Commit `feat: launcher on FastAPI, remove Streamlit, docs`.
