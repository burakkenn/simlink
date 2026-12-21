# MaterialFit Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A local Streamlit app that turns tensile-test data into E, Rp0.2, UTS, elongations, true σ–ε, Hollomon/Ludwik fits, and an ANSYS Workbench multilinear-hardening CSV.

**Architecture:** Pure-Python calculation package `materialfit/` (no Streamlit imports — SimLink will reuse it) + one Streamlit page `app.py` laid out as 4 vertical steps. Tests run against synthetic curves with known parameters.

**Tech Stack:** Python 3.14 (venv at `.venv`), numpy, scipy, pandas, openpyxl, plotly, streamlit, pytest.

**Spec:** `docs/2026-12-01-materialfit-design.md`

## Global Constraints

- Units: stress MPa, length mm, area mm², force N, strain dimensionless (fraction). E reported in GPa in the UI, stored in MPa in code.
- UI language Turkish; code identifiers English.
- `materialfit/` must not import streamlit or plotly.
- Default ν = 0.3, user-editable.
- No Johnson-Cook, fatigue, mobile, ANSYS execution.
- Ambiguous/bad data must produce a warning string, never silently wrong numbers.
- Project root: `C:\claude_code\materialfit`, git repo, no remote.

## Review Focus

1. Toe region + noise at curve start (slack grips) → automatic E range should skip the toe; E within 3% of truth. (Task 3 test)
2. Data continuing past fracture (stress collapses to ~0) → curve truncated at fracture, elongation at fracture correct. (Task 2 test)
3. Turkish-locale CSV (`;` separator, `,` decimal) and Excel files → load correctly. (Task 2 test)
4. Strain given in percent (max > 1) → converted to fraction with a warning. (Task 2 test)
5. Implausible E (outside 40–450 GPa, typical machine-compliance symptom) → warning shown. (Task 3 test)

---

### Task 1: Project scaffold + synthetic data generator

**Files:**
- Create: `requirements.txt`, `.gitignore`, `pyproject.toml` (pytest config only: `testpaths=["tests"]`, `pythonpath=["."]`), `materialfit/__init__.py`, `tests/synthetic.py`, `tests/test_synthetic.py`

**Interfaces:**
- Produces: `tests.synthetic.make_curve(E=200_000.0, sigma0=300.0, K=600.0, n=0.4, eps_end=0.30, n_points=1500, noise=0.0, toe=False, after_fracture=False, seed=0) -> tuple[np.ndarray, np.ndarray]` returning (engineering strain, engineering stress). Model: elastic until σ_true = sigma0, then Ludwik σ_true = sigma0 + K·εp^n with εp = ε_true − σ_true/E (solve per point with `scipy.optimize.brentq`), converted to engineering via ε_eng = exp(ε_true)−1, σ_eng = σ_true/(1+ε_eng). Truncate at Considère necking point (max σ_eng) then append a linear 15% stress drop to `eps_end` for post-necking. `toe=True` prepends a quadratic toe over first 0.002 strain; `after_fracture=True` appends 20 points at stress ≈ 2 MPa. `noise` = std dev in MPa (Gaussian, seeded).
- Also `tests.synthetic.rp02_true_value(E, sigma0, K, n) -> float` (engineering stress at 0.2% plastic offset, computed by the same model).

- [ ] **Step 1:** `git init`, create `.venv` (`python -m venv .venv`), `requirements.txt` with numpy, scipy, pandas, openpyxl, plotly, streamlit, pytest; `.venv\Scripts\pip install -r requirements.txt`. `.gitignore`: `.venv/`, `__pycache__/`, `.superpowers/`.
- [ ] **Step 2: Write tests** `test_curve_is_monotonic_elastic_start` (first 10 points: stress/strain ≈ E within 0.5%), `test_max_stress_before_end` (argmax of stress < len−1), `test_after_fracture_tail` (last 20 stresses < 5).
- [ ] **Step 3:** Run `.venv\Scripts\pytest -v` → FAIL (module missing).
- [ ] **Step 4:** Implement `tests/synthetic.py`.
- [ ] **Step 5:** Run tests → PASS.
- [ ] **Step 6:** Commit `chore: scaffold project and synthetic tensile curves`.

### Task 2: Data loading and engineering curve

**Files:**
- Create: `materialfit/io.py`, `tests/test_io.py`

**Interfaces:**
- Produces:
  - `load_table(source, filename: str) -> pd.DataFrame` — `source` is a path or file-like (Streamlit upload). `.xlsx/.xls` via `pd.read_excel`; `.csv/.txt` via sniffing: try `sep=None, engine="python"`; if numeric columns come out as strings with `,` decimals, re-read with `decimal=","`. Drops fully-empty rows; keeps only numeric columns.
  - `@dataclass CurveData: strain: np.ndarray; stress: np.ndarray; warnings: list[str]`
  - `to_engineering(df, mode: Literal["stress_strain","force_extension"], x_col: str, y_col: str, A0: float | None = None, L0: float | None = None) -> CurveData` — force_extension: strain = ext/L0, stress = F/A0 (raises `ValueError("A₀ ve L₀ girilmeli")` if missing/≤0). stress_strain: if `max(strain) > 1.0` divide by 100 and add warning `"Gerinim yüzde olarak algılandı, 100'e bölündü."`. Then: drop NaN, sort nothing (keep test order), truncate at fracture = first index after the max-stress point where stress < 10% of max (add warning `"Kopma sonrası veri kesildi."`).

- [ ] **Step 1: Write tests:** `test_semicolon_decimal_comma_csv` (write `"strain;stress\n0,001;200,5\n0,002;401,0\n"` to tmp file → df values `[0.001,0.002]`, `[200.5,401.0]`); `test_xlsx_roundtrip` (write df with openpyxl via `df.to_excel`, reload equal); `test_force_extension_conversion` (F=[0,7850], ext=[0,0.05], A0=78.5, L0=50 → stress [0,100], strain [0,0.001]); `test_missing_A0_raises`; `test_percent_strain_converted` (strain max 25 → max 0.25, one warning); `test_truncates_after_fracture` (synthetic `after_fracture=True` → last stress > 10% of max, warning present).
- [ ] **Step 2:** Run `.venv\Scripts\pytest tests/test_io.py -v` → FAIL.
- [ ] **Step 3:** Implement `materialfit/io.py`.
- [ ] **Step 4:** Run → PASS.
- [ ] **Step 5:** Commit `feat: load tensile data and build engineering curve`.

### Task 3: Elastic modulus and yield

**Files:**
- Create: `materialfit/elastic.py`, `tests/test_elastic.py`

**Interfaces:**
- Consumes: `CurveData` arrays.
- Produces:
  - `auto_elastic_range(strain, stress) -> tuple[float, float]` — returns (σ_low, σ_high) as stress bounds. Algorithm: consider points with stress between 10% and 60% of max; slide a window of 20% of max-stress width in 2% steps; fit line by `np.polyfit`; pick window with max R² among those whose slope is within 10% of the max slope found (skips toe and early yielding).
  - `@dataclass ElasticResult: E: float; intercept: float; r2: float; stress_range: tuple[float,float]; warnings: list[str]`
  - `fit_modulus(strain, stress, stress_range) -> ElasticResult` — linear fit on points within range. Warning `"E beklenmedik ({E/1000:.0f} GPa). Makine esnekliği veya yanlış aralık olabilir."` if E outside 40_000–450_000 MPa.
  - `@dataclass YieldResult: rp02: float; strain_at_rp02: float; upper_yield: float | None; lower_yield: float | None`
  - `offset_yield(strain, stress, elastic: ElasticResult, offset=0.002) -> YieldResult` — first crossing of `stress − (E·(strain − offset) + intercept)` from + to −, linear interpolation. Lüders detection: if within strain < 0.05 there is a local max followed by a drop ≥ 2% before stress rises again, `upper_yield` = that max, `lower_yield` = min of the plateau, else both None.

- [ ] **Step 1: Write tests:** `test_modulus_clean` (synthetic default → E within 1% of 200_000); `test_modulus_with_toe_and_noise` (`toe=True, noise=2.0` → within 3%); `test_rp02_matches_model` (within 2% of `rp02_true_value`); `test_low_E_warning` (strain×3 → warning present); `test_no_luders_on_smooth_curve` (upper_yield is None); `test_luders_detected` (hand-built curve: elastic to 320, drop to 300, flat to 0.02, then rise → upper≈320, lower≈300 within 1 MPa).
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run → PASS.
- [ ] **Step 5:** Commit `feat: elastic modulus and 0.2% offset yield`.

### Task 4: Tensile properties and true curve

**Files:**
- Create: `materialfit/tensile.py`, `tests/test_tensile.py`

**Interfaces:**
- Consumes: `ElasticResult`.
- Produces:
  - `@dataclass TensileProps: uts: float; uniform_elongation: float; fracture_elongation: float; idx_uts: int`
  - `tensile_props(strain, stress, elastic: ElasticResult) -> TensileProps` — UTS = max stress; uniform elongation = plastic strain at UTS (strain − uts/E); fracture elongation = plastic strain at last point (strain_last − stress_last/E).
  - `true_curve(strain, stress, idx_uts: int) -> tuple[np.ndarray, np.ndarray]` — up to and including idx_uts: ε_t = ln(1+ε), σ_t = σ(1+ε).
  - `plastic_true(true_strain, true_stress, E: float, rp02: float) -> tuple[np.ndarray, np.ndarray]` — points with true_stress ≥ rp02: εp = ε_t − σ_t/E, clipped ≥ 0; first point forced to (0, rp02).

- [ ] **Step 1: Write tests:** `test_uts_is_max`; `test_true_curve_formula` (ε=0.1, σ=500 → (ln1.1, 550)); `test_plastic_true_starts_at_zero` (first εp == 0, strictly increasing εp); `test_uniform_elongation_synthetic` (equals model's necking plastic strain within 5%).
- [ ] **Step 2–4:** Run FAIL → implement → PASS.
- [ ] **Step 5:** Commit `feat: UTS, elongations and true stress-strain`.

### Task 5: Hardening fits

**Files:**
- Create: `materialfit/hardening.py`, `tests/test_hardening.py`

**Interfaces:**
- Consumes: plastic true arrays from Task 4.
- Produces:
  - `@dataclass FitResult: model: str; params: dict[str, float]; r2: float`
  - `fit_hollomon(eps_p, sigma) -> FitResult` — σ = K·εp^n, fit log-log linear regression on εp > 0.002 (avoid log of tiny strains); params `{"K","n"}`.
  - `fit_ludwik(eps_p, sigma) -> FitResult` — σ = σ0 + K·εp^n via `scipy.optimize.curve_fit`, initial guess σ0 = sigma[0], n = 0.3, K = (sigma[-1]−σ0)/eps_p[-1]**0.3, bounds n∈(0.01,1), K>0; params `{"sigma0","K","n"}`.
  - `predict(fit: FitResult, eps_p) -> np.ndarray`.
  - R² computed on σ in linear space for both.

- [ ] **Step 1: Write tests:** `test_ludwik_recovers_params` (synthetic default → σ0 within 3%, n within 5%); `test_hollomon_on_pure_power_law` (σ = 800·εp^0.2 for εp in [0.002,0.2] → K within 1%, n within 1%, R² > 0.999); `test_predict_shape`.
- [ ] **Step 2–4:** Run FAIL → implement → PASS.
- [ ] **Step 5:** Commit `feat: Hollomon and Ludwik hardening fits`.

### Task 6: ANSYS export

**Files:**
- Create: `materialfit/ansys_export.py`, `tests/test_ansys_export.py`

**Interfaces:**
- Consumes: plastic true arrays, E, ν.
- Produces:
  - `multilinear_table(eps_p, sigma, max_points: int = 25) -> pd.DataFrame` — columns `["Plastic Strain [-]", "Stress [MPa]"]`; resample to ≤ max_points with denser spacing near εp = 0 (use `np.geomspace` on εp>0 plus the 0 point); first row (0, rp02); stress strictly increasing (drop rows that aren't — ANSYS rejects non-monotonic tables).
  - `workbench_csv(table) -> str` — CSV text, `.` decimal, `,` separator, header row.
  - `apdl_snippet(E, nu, table, mat_id: int = 1) -> str` — lines: `MP,EX,{id},{E}` / `MP,PRXY,{id},{nu}` / `TB,PLAS,{id},1,{npts},MISO` / one `TBPT,DEFI,{eps_p},{sigma}` per row.

- [ ] **Step 1: Write tests:** `test_table_starts_at_zero_and_monotonic`; `test_table_max_points` (≤25 rows); `test_csv_header_and_decimal` (first line exact header, no `;`); `test_apdl_snippet_lines` (contains `MP,EX,1,200000`, `TB,PLAS,1,1,` and row count of TBPT equals table length).
- [ ] **Step 2–4:** Run FAIL → implement → PASS.
- [ ] **Step 5:** Commit `feat: ANSYS Workbench CSV and APDL export`.

### Task 7: Pipeline facade

**Files:**
- Create: `materialfit/pipeline.py`, `tests/test_pipeline.py`

**Interfaces:**
- Consumes: everything above.
- Produces: `@dataclass Analysis: curve: CurveData; elastic: ElasticResult; yld: YieldResult; props: TensileProps; true_strain; true_stress; eps_p; sigma_p; hollomon: FitResult; ludwik: FitResult; table: pd.DataFrame; warnings: list[str]` and `analyze(curve: CurveData, stress_range: tuple[float,float] | None = None, nu: float = 0.3) -> Analysis` (uses `auto_elastic_range` when range is None; collects all warnings).

- [ ] **Step 1: Write test** `test_analyze_end_to_end` (synthetic default → E within 1%, rp02 within 2%, ludwik n within 5%, table non-empty, warnings empty).
- [ ] **Step 2–4:** Run FAIL → implement → PASS. Full suite `.venv\Scripts\pytest -v` all green.
- [ ] **Step 5:** Commit `feat: analysis pipeline`.

### Task 8: Streamlit app (layout B)

**Files:**
- Create: `app.py`, `samples/ornek_celik.csv` (generated from `make_curve(noise=1.5, toe=True)` as force–extension with A0=78.5, L0=50, `;` + `,` decimal to mimic Turkish Excel export)

**Interfaces:**
- Consumes: `load_table`, `to_engineering`, `auto_elastic_range`, `analyze`, `workbench_csv`, `apdl_snippet`.

Layout (Turkish labels, `st.set_page_config(page_title="MaterialFit", layout="centered")`), each step in `st.container(border=True)`:
1. **1. Veriyi yükle** — `st.file_uploader` (csv, txt, xlsx); "Örnek veriyi kullan" button loads `samples/ornek_celik.csv`; radio "Gerilme–gerinim" / "Kuvvet–uzama"; two selectboxes for columns (default first two); if kuvvet–uzama: number inputs A₀ (mm²), L₀ (mm); ν number input default 0.30.
2. **2. Elastik bölgeyi kontrol et** — `st.slider` range over stress (MPa) defaulting to `auto_elastic_range`; plotly figure: engineering curve, fitted E line over its range, 0.2% offset line, Rp0.2 marker; text `E = xxx GPa (R² 0.xxxx)`; every warning via `st.warning`.
3. **3. Sonuçlar ve modeller** — `st.metric` row: E (GPa), Rp0.2, UTS (MPa), uniform and fracture elongation (%); Lüders upper/lower if present; plotly: true σ vs εp data + Hollomon + Ludwik curves; small table of fit params and R².
4. **4. ANSYS'e aktar** — `st.dataframe(table)`; `st.download_button` "Workbench CSV indir" (`materialfit_ansys.csv`); expander "APDL komutları" with `st.code(apdl_snippet(...))`; caption explaining where to paste in Engineering Data (Multilinear Isotropic Hardening).

Steps 2–4 only render when data is loaded; errors from `to_engineering` shown with `st.error`, not tracebacks.

- [ ] **Step 1:** Generate sample file (small script run once, not committed as a module).
- [ ] **Step 2:** Implement `app.py`.
- [ ] **Step 3:** Verify: `.venv\Scripts\streamlit run app.py --server.headless true`, open in browser, click "Örnek veriyi kullan", confirm 4 steps render, E ≈ 200 GPa, CSV downloads; screenshot.
- [ ] **Step 4:** Commit `feat: Streamlit app with 4-step layout`.

### Task 9: One-click launcher + README

**Files:**
- Create: `MaterialFit.bat`, `README.md`

- [ ] **Step 1:** `MaterialFit.bat`: `cd /d "%~dp0"` then `.venv\Scripts\streamlit run app.py` (opens browser automatically).
- [ ] **Step 2:** Desktop shortcut via PowerShell `WScript.Shell` → `CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'MaterialFit.lnk'))` (Desktop may be redirected to OneDrive), target the .bat, working dir project root.
- [ ] **Step 3:** README (Turkish + short English summary): what it does, how to open, input formats, outputs, validation status (synthetic only so far), limitations (no Johnson-Cook; E from crosshead data is often low).
- [ ] **Step 4:** Double-click test of shortcut → app opens.
- [ ] **Step 5:** Commit `docs: launcher and README`.
