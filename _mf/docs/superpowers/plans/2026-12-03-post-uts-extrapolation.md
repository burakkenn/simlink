# UTS Sonrası Uzatma Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Extend the ANSYS hardening table past UTS with an α-weighted Swift–Voce blend, α calibrated from reduction of area (Z%) when given.

**Architecture:** Swift/Voce fits live beside Hollomon/Ludwik in `hardening.py`; the physics of the fracture point and the blend live in new `extrapolate.py`; `pipeline.analyze` gains `reduction_area`/`alpha` and returns an `Extrapolation`; `app.py` shows it.

**Tech Stack:** Python 3.14, numpy, scipy.optimize.curve_fit, streamlit, plotly, pytest.

**Spec:** `docs/superpowers/specs/2026-12-03-post-uts-extrapolation-design.md`

## Global Constraints
- Swift `σ = K(ε0+εp)^n`; Voce `σ = σ0 + Q(1−exp(−b·εp))`.
- Blend B_α = α·Swift + (1−α)·Voce; extension σ(ε) = σ_end + B_α(ε) − B_α(ε_end).
- Z: ε_f = ln(1/(1−Z)); σ_avg = σ_eng,fracture/(1−Z); a/R = 1.1(ε_f − ε_u); Bridgman σ_eq = σ_avg / ((1+2R/a)·ln(1+a/(2R))).
- α ∈ [0,1], clipped with warning; default 0.5 + "tahmin" warning when no Z.
- Table extends to εp = max(1.0, ε_pf), ≤10 extra points; UI table has "Kaynak" column ("ölçüldü"/"tahmin"); CSV and APDL stay two columns.
- All user-facing text Turkish.

## Review Focus
1. Z given in percent (e.g. 55) vs fraction — UI takes percent, core takes fraction; Z ≤ 0 or ≥ 100 → ignored + warning (Task 2 test).
2. ε_f ≤ ε_u (Z too small for the measured uniform strain) → ignored + warning, no crash (Task 2 test).
3. Swift/Voce fit fails (too few plastic points, brittle) → analysis still returns, table = measured only, warning (Task 3 test).
4. Lüders material → fits use post-plateau points only, extension still continuous at ε_end (Task 3 test).
5. Extended table must stay strictly increasing even when Voce saturates (Task 3 test: last rows increasing).

---

### Task 1: Swift and Voce fits

**Files:** Modify `materialfit/hardening.py`; Test `tests/test_hardening.py`

**Interfaces:** Produces `fit_swift(eps_p, sigma) -> FitResult` (params K, eps0, n), `fit_voce(eps_p, sigma) -> FitResult` (params sigma0, Q, b); `predict` handles models "swift" and "voce".

- [ ] Step 1: tests — on `make_curve()` plastic true data (via `analyze`), `fit_swift(...).r2 > 0.99`, `fit_voce(...).r2 > 0.97`; `predict(swift, [1.0]) > predict(voce, [1.0])`; both raise `ValueError` with <4 points.
- [ ] Step 2: run, expect ImportError.
- [ ] Step 3: implement with `curve_fit` on εp > 0. Bounds: Swift K>0, ε0∈[1e-6,0.2], n∈[0.01,1]; Voce σ0≥0, Q≥0, b∈[0.1,2000]. p0 from data (σ0 = first σ, Q = last−first).
- [ ] Step 4: `.venv/Scripts/pytest tests/test_hardening.py -q` PASS.
- [ ] Step 5: commit `feat: Swift and Voce hardening fits`.

### Task 2: Fracture point and blended extension

**Files:** Create `materialfit/extrapolate.py`; Test `tests/test_extrapolate.py`

**Interfaces:**
- `fracture_point(Z: float, eng_stress_f: float, eps_u_true: float, E: float) -> tuple[float, float] | None` → (εp_f, σ_eq); None if Z∉(0,1) or ε_f ≤ ε_u.
- `blend(swift, voce, alpha, eps) -> ndarray`
- `extend(eps_end, sig_end, swift, voce, alpha, eps) -> ndarray` (continuity form)
- `alpha_for_point(eps_end, sig_end, swift, voce, eps_pf, sig_pf) -> tuple[float, bool]` (α clipped, clipped flag)

- [ ] Step 1: tests — `fracture_point(0.5, 300, 0.1, 2e5)`: εp_f ≈ ln2 − σ_eq/E, σ_eq < 600 (Bridgman lowers), > 450; `fracture_point(0, ...)`, `(1.0, ...)`, and `(0.05, 300, 0.2, 2e5)` → None; `extend` at eps_end equals sig_end; α round-trip: target built with α=0.3 → `alpha_for_point` returns (≈0.3, False); target far above Swift → (1.0, True).
- [ ] Step 2: run, expect ImportError.
- [ ] Step 3: implement; α is linear: α = (target − sig_end − ΔV)/(ΔS − ΔV), Δ = model(εp_f) − model(eps_end); if |ΔS−ΔV| < 1e-9 return (0.5, True).
- [ ] Step 4: pytest PASS.
- [ ] Step 5: commit `feat: fracture point (Bridgman/Le Roy) and Swift–Voce extension`.

### Task 3: Pipeline and table

**Files:** Modify `materialfit/pipeline.py`, `materialfit/ansys_export.py`; Test `tests/test_pipeline.py`, `tests/test_ansys_export.py`

**Interfaces:**
- `@dataclass Extrapolation(swift: FitResult, voce: FitResult, alpha: float, alpha_source: str  # "Z" | "varsayılan" | "kullanıcı", eps_end: float, sig_end: float, fracture: tuple[float,float] | None, eps_max: float)`
- `analyze(curve, stress_range=None, nu=0.3, reduction_area: float | None = None, alpha: float | None = None)`; `Analysis.extrap: Extrapolation | None`; `Analysis.table` gains column `"Kaynak"`.
- `multilinear_table(eps_p, sigma, max_points=25, extra=None)` where extra = (eps array, sigma array) appended with Kaynak "tahmin"; `workbench_csv`/`apdl_snippet` use only first two columns.

- [ ] Step 1: tests — default `analyze(curve)`: extrap.alpha == 0.5, alpha_source "varsayılan", a warning containing "tahmin"; table last plastic strain ≥ 1.0, strictly increasing both columns, "tahmin" rows ≤ 10; `workbench_csv` header is exactly `Plastic Strain [-],Stress [MPa]`; with `reduction_area=0.6` alpha_source "Z" and fracture not None; with `alpha=1.0` alpha_source "kullanıcı"; Lüders curve (existing fixture): table stress at first "tahmin" row ≥ last "ölçüldü" row; curve truncated to 6 plastic points → extrap None, warning, no exception.
- [ ] Step 2: run, expect failures.
- [ ] Step 3: implement. eng_stress_f = last point of `curve.stress`; eps_u_true = ln(1+props.uniform_elongation); fits on (fe, fs) as for Hollomon; extension grid geomspace(eps_end·1.15, eps_max, 10). Priority: Z valid → α from Z (ignore `alpha`, but if both given warn none); else user α; else 0.5.
- [ ] Step 4: full `.venv/Scripts/pytest -q` PASS (old tests updated only for the Kaynak column).
- [ ] Step 5: commit `feat: extend ANSYS table past UTS`.

### Task 4: UI

**Files:** Modify `app.py`, `README.md`

- [ ] Step 1: Step 3 section: `Z (%)` number_input (0 = boş, help "Kırık numunenin en ince yerinden ölçülen kesit daralması"), α slider 0–1 shown only when Z empty; plot measured solid, extension dashed, Swift/Voce faint (opacity 0.35), fracture point marker; info line with α and its source; table shows Kaynak column.
- [ ] Step 2: start preview `materialfit`, load sample, check no console/server errors; set Z=55 and check α changes; screenshot.
- [ ] Step 3: README: "UTS sonrası" paragraph; test count.
- [ ] Step 4: commit `feat: UI for post-UTS extension`.

### Task 5: Final review
- [ ] Fresh reviewer subagent over commits since c16f9bc against spec; fix Critical/Important; rerun tests; commit.
