**English** | [Türkçe](README.tr.md)

<img src="assets/icon.png" width="96" alt="SimLink icon">

# SimLink

**A desktop app that runs engineering strength simulations in ANSYS automatically and checks the results against real
laboratory tests.**

Engineers use simulation programs such as ANSYS to see how a part carries load before it is made. The program always
gives an answer, but not always a right one. Checking it takes several extra steps that are slow by hand and easy to
skip.

SimLink does those steps every time. Enter the dimensions and the material; it builds the model, solves it in ANSYS,
compares the result with a known formula or a real test where one is available, and warns when the result should not be
trusted.

![SimLink with a notched steel specimen: simulated and measured force–extension curves and the von Mises stress](docs/img/app.png)

*A notched steel specimen solved in ANSYS and compared with two published laboratory tests. Solid
line: ANSYS; dashed lines: the tests. Some panels are hidden in this picture.*

### At a glance

- **Close to real tests:** the peak force of three notched steel specimens came out within 4 % of the test average, with
  nothing adjusted to fit those tests.
- **Learns from a test:** when a metal sample starts to thin before breaking, its behaviour can no longer be calculated
  directly. SimLink finds it by repeating the simulation until it matches the test. On two aluminium samples the error
  fell from 4.8 % to 0.9 % and from 6.2 % to 3.9 %; the second is [reported as not good enough](#inverse-material-calibration-al-6061-t651).
- **Estimates when a crack starts:** a limit taken from one notch shape predicted two others within 10 %.
- **Says what it cannot do:** see [Limitations](#limitations).
- **More than 350 automated tests** cover the calculations and the interface.

**Engineering topics:** finite element analysis (ANSYS Mechanical APDL) · plasticity and material modelling · mesh
convergence · validation against tests

**Built with:** Python (PyMAPDL, NumPy, SciPy, pandas, FastAPI) · Svelte / TypeScript · automated tests

**About:** a personal project by [Burak Can](https://github.com/burakkenn), Metallurgical and Materials Engineering
student at Istanbul Technical University (İTÜ). I defined the engineering requirements and checked the results; the code
was written with AI assistance (Claude). The companion project, [MaterialFit](https://github.com/burakkenn/materialfit),
turns raw tensile-test data into the material input SimLink uses.

---

*The rest of this page is the technical documentation.*

**Contents:** [Features](#features) · [Templates](#analysis-templates) · [Validation](#validation--verification) ·
[Installation](#installation) · [Usage](#usage) · [Methods](#methods) · [Limitations](#limitations) ·
[Development](#development)

## Features

- **Mesh convergence:** the mesh is refined step by step until the main result changes by less than 2 %.
- **Analytical check:** each result is compared with a hand calculation where one exists.
- **Test comparison:** simulated tensile curves are plotted against the measured curve.
- **Inverse calibration:** the hardening curve after necking, which a tensile test does not give directly, is found by
  simulating the test repeatedly until the curves match.
- **Crack initiation** (critical plastic strain), parameter sweeps, contour plots, a run history and PDF/Word reports.
- **Turkish and English interface:** switch with TR / EN at the top right, at any time, even while a solution is
  running. The choice is remembered. Reports and contour plots use the same language.

## Analysis templates

| Template | Model | Main output | Reference | Tolerance |
|---|---|---|---|---|
| Plate with a hole | Quarter symmetry, PLANE183, plane stress, linear elastic | K<sub>t,net</sub> | Heywood: 2 + (1 − d/W)³ | 3 % |
| Tensile specimen, round | Axisymmetric PLANE183, multilinear isotropic hardening (MISO), large strain | F<sub>max</sub>, force–elongation curve | Elastic range: F = E·A₀·ΔL/L₀; measured curve | 2 % |
| Tensile specimen, flat (ASTM E8 type) | 3D one-eighth, SOLID185 enhanced strain, same plasticity and loading | F<sub>max</sub>, force–elongation curve | Elastic range: F = E·W·t·ΔL/L₀; measured curve | 2 % |
| Notched round tensile specimen | Axisymmetric PLANE183, same plasticity | Force–elongation curve, peak force | Mean peak force of the loaded notched tests | 5 % |

The "How is the model built?" box of each template explains the model step by step.

The material for the tensile templates comes from the *Material* step (the
[MaterialFit](https://github.com/burakkenn/materialfit) analysis), either from a raw tensile-test file or from a ready
Workbench CSV table. The table holds no test curve, so there is no curve comparison in that case.

## Validation & Verification

All results in this section are from real ANSYS 2026 R1 solves. The numbers, curves and scripts are in
[validation/](validation/README.md).

### Inverse material calibration: Al 6061-T651

After necking, the stress state in a tensile specimen is no longer uniform, so the hardening curve cannot be computed
directly from force and elongation. SimLink starts from MaterialFit's estimate and adjusts one parameter until the
simulated test matches the measured one. This was tried on two measured flat specimens:

![Error before and after calibration, and error of every trial](docs/img/al6061-calibration.png)

| Specimen | Before | After | Trials | Time | Result |
|---|---|---|---|---|---|
| `T_020_E_2` | 4.8 % | **0.9 %** | 13 | 120 min | Accepted (below the 2 % limit) |
| `T_020_A_1` | 6.2 % | **3.9 %** | 11 | 68 min | **Not accepted**: better, but above the 2 % limit |

![Measured and simulated engineering curves before and after calibration](docs/img/al6061-curves.png)

*Dotted line: force peak of the test. The comparison uses only the part after the peak, up to fracture.*

- **Error measure:** mean absolute difference between simulated and measured engineering stress, from the force peak to
  just before fracture, in percent of the measured stress.
- **Test data:** Al 6061-T651 sheet at room temperature, ASTM E8 specimen (12.7 × 3.175 mm section, 50.8 mm gauge
  length), [Mendeley Data rd6jm9tyb6](https://doi.org/10.17632/rd6jm9tyb6.2), CC BY 4.0.
- **Model:** 3D one-eighth, large strain, 16 284 elements. The grip width is not given with the data; 20 mm was assumed.
- **What this shows:** the search finds a hardening curve that reproduces the test it was fitted to. It is a
  calibration, not a prediction of a different test. Both specimens gave nearly the same, almost flat curve after
  necking (about 313–321 MPa).
- **`T_020_A_1`:** the end of that test probably already includes the start of cracking, which the model does not
  contain. This has not been confirmed.
- **Round specimens:** the calibration has not been tried on a real round test yet.

### Plate with a hole against the Heywood formula

W = 50 mm, L = 200 mm, t = 5 mm:

| d/W | K<sub>t,net</sub>, ANSYS | K<sub>t,net</sub>, Heywood | Difference |
|---|---|---|---|
| 0.1 | 2.716 | 2.729 | −0.5 % |
| 0.2 | 2.516 | 2.512 | +0.2 % |
| 0.3 | 2.357 | 2.343 | +0.6 % |
| 0.4 | 2.245 | 2.216 | +1.3 % |
| 0.5 | 2.172 | 2.125 | +2.2 % |

![Plate with a hole: hole diameter sweep against the Heywood formula](docs/img/plate-sweep.png)

*The same five cases in the app.*

The difference grows with d/W. Heywood's formula is itself an approximation that gets weaker for large holes.

### Notched AP50 steel against tests

Three notch radii, two tests each, from Kanvinde & Deierlein, Blume Center Technical Report 145, Stanford University
(2004). The hardening table comes from the same report; nothing was fitted to the notched tests.

![Force–elongation curves for three notch radii](docs/img/ap50-notched.png)

| Notch radius | Peak force, ANSYS | Peak force, tests | Difference from the test mean |
|---|---|---|---|
| 1.52 mm | 27.49 kN | 27.58 / 27.67 kN | −0.5 % |
| 3.18 mm | 24.13 kN | 23.22 / 24.69 kN | +0.8 % |
| 6.35 mm | 21.87 kN | 19.93 / 22.20 kN | +3.9 % |

The test curves were **read by eye from the printed figures** (about 2 % reading error). For r = 6.35 mm the two tests
differ from each other by about 11 %.

### Crack initiation

The crack is assumed to start when the largest plastic strain in the model reaches a critical value ε<sub>f</sub>. ε<sub>f</sub> was found
from the r = 3.18 mm tests (0.337) and then used to **predict** the other two notches:

| Notch radius | Predicted elongation at cracking | Tests | Difference from the test mean |
|---|---|---|---|
| 1.52 mm | 0.645 mm | 0.572–0.610 mm | +9.3 % |
| 6.35 mm | 1.177 mm | 1.27 mm (both) | −7.3 % |

This is a rough criterion. It ignores stress triaxiality, and the predicted crack **location** is not reliable at
notches.

### Other checks

| Check | Result |
|---|---|
| Flat Al 6061 specimen `T_020_A_1`, curve up to UTS | Largest difference from the test 0.14 %; UTS +0.9 %. The material comes from the same test, so this checks the model, not the material |
| Elastic force against F = E·A·ΔL/L₀ (round and flat) | 0.3 % |
| Mesh: main output between the last two meshes | Plate 0.4–1.3 %; tensile and notched below 0.1 % |
| Inverse calibration on simulated "tests" with a known answer | Both known curves recovered; mean stress difference after necking below 0.1 % |

![Mesh convergence and von Mises stress of the flat Al 6061 specimen](docs/img/flat-mesh-contour.png)

*Mesh convergence and von Mises stress of the flat Al 6061 specimen, as shown in the app.*

To repeat the plate analysis by hand in Workbench, see the [step-by-step guide](docs/elle-analiz-rehberi.md) (in
Turkish).

## Installation

### Requirements

| | |
|---|---|
| Operating system | Windows 10/11 (developed and tested on Windows only) |
| ANSYS | A local installation with Mechanical APDL and **your own valid license**. Tested with 2026 R1 only |
| Python | 3.14 |
| MaterialFit | Cloned next to SimLink (free, see below) |
| Browser | Microsoft Edge for the app window and for PDF reports; without Edge the app opens in the default browser |
| Python packages | ansys-mapdl-core 0.74, numpy, scipy, pandas, openpyxl, matplotlib, pyvista, python-docx, FastAPI, uvicorn, psutil ([requirements.txt](requirements.txt)) |
| Not needed | Node.js (the built interface is in the repository) |

### ANSYS license

SimLink contains no license, license server address or ANSYS file. It starts the ANSYS on your computer, and ANSYS gets
its license the way it is already set up there: a license on the machine, a company license server or a university
license server. **If Mechanical APDL starts on your computer, SimLink should be able to start it too.**

- If your license server is only reachable over a VPN, connect the VPN first.
- The app was developed with a license from Istanbul Technical University (İTÜ), so some messages in the interface say
  "İTÜ VPN". With another license, read this as "the connection to your license server". Nothing in the program depends
  on İTÜ.
- The ANSYS Student version has not been tested.
- You are responsible for using ANSYS within the terms of your license.

### Setup

Clone both repositories into the same folder. In PowerShell:

```powershell
git clone https://github.com/burakkenn/materialfit.git
git clone https://github.com/burakkenn/simlink.git
cd simlink
py -3.14 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python setup_env.py
```

`setup_env.py` makes the neighbouring `materialfit` folder importable in this environment; it does not change
MaterialFit.

SimLink uses the newest ANSYS under `C:\Program Files\ANSYS Inc`. If yours is somewhere else, give the full path of the
program (replace `nnn` with your version) and open a new terminal:

```powershell
setx SIMLINK_ANSYS_EXE "D:\ANSYS Inc\vnnn\ANSYS\bin\winx64\ANSYSnnn.exe"
```

### Start

```powershell
.venv\Scripts\pythonw launcher.pyw
```

The app opens in its own window. Closing the window stops the local server and any ANSYS process it started.
Alternatively `.\SimLink.bat` starts it with a console and opens http://127.0.0.1:8602 in the browser.

### Looking at the interface without ANSYS

A test mode replaces ANSYS with a stand-in. **Its numbers are made up** and only good for seeing how the app works. Runs
are still written to the run folder, so a separate one is set here:

```powershell
$env:SIMLINK_FAKE_MAPDL = "1"
$env:SIMLINK_OUT_ROOT = "$env:TEMP\simlink-demo"
.venv\Scripts\python -m uvicorn webapi.main:app --port 8651
```

Then open http://127.0.0.1:8651.

## Usage

The app starts in Turkish; click **EN** at the top right for English.

1. **Choose a template** at the top: *Plate with a hole*, *Tensile specimen* (round or flat) or *Notched tensile
   specimen*.
2. **Load the material** (tensile templates) on the *Material* step: a raw test file, or a ready Workbench CSV table
   with E and ν typed in. Specimen sizes are entered there once (A₀ and L₀ may come from the file); *Go to Simulation →*
   fills them into the model, and values the test does not have are marked.
3. **Enter the dimensions.** To run a study, select up to two parameters to sweep.
4. **Press *Solve*.** Solving runs in the background; finished cases appear at once. *Stop* stops after the current
   case. A plate case takes seconds, a round specimen about a minute, a flat 3D specimen 10–20 minutes.
5. **Check** the curve, the table under it, the mesh convergence and the contour plots. *Open folder* shows the
   run's files.
6. **Optional:** refine the mesh once more, calibrate the hardening curve after necking, find the crack initiation, or
   save a PDF/Word report. *Run history* reopens earlier runs and overlays their curves.

For the flat/round choice: the setting on the Material step is the shape of the **test** specimen, the one in the
geometry card is the shape of the **model**. The model follows the test when the test changes, not the other way round.

### Reading the results

| Status | Meaning |
|---|---|
| solved | Solved |
| invalid | Invalid input (for example a hole wider than the plate); not sent to ANSYS |
| failed | This case failed; other cases are not affected. If ANSYS itself closed, the remaining cases fail too |
| not converged | The solver did not reach the end; the part of the curve that was solved is kept |

| Warning | Meaning | What to do |
|---|---|---|
| mesh not converged | The main output still changed by more than 2 % on the last refinement | Do not trust this result |
| local values not converged | The force has settled, but the largest stress or plastic strain still changes by more than 2 % | Refine once more before using the local values |
| deviates from reference | The result differs from the reference by more than the tolerance | Check first whether the formula is valid there, then the model |

Each run is saved in `Documents\SimLink\runs\<date-time>_<template>`:

| File | Content |
|---|---|
| `inputs.json`, `results.csv` | Inputs; one row per case |
| `case_XXX_curve.csv`, `case_XXX_<type>.png` | Curves; von Mises, plastic strain and displacement plots (`…_en.png`: English labels) |
| `ag_gecmisi.csv` | Mesh history: elements, main value and local values of every mesh |
| `ters_cozum/` | Inverse calibration: all trials (`denemeler.csv`) and the curve found (`egri.csv`) |

## Methods

**Mesh convergence.** Each case is solved on a coarse mesh, then refined until the main output (K<sub>t</sub>, F<sub>max</sub> or peak force)
changes by less than 2 %, with at most four meshes. The tensile templates also track the largest von Mises stress and
plastic strain at peak force, which settle later than the force. If one of them still changes by more than 2 %, the app
says so and offers further refinement, up to a sixth mesh, with a time estimate. Earlier results are kept. With three or
more meshes the value for an infinitely fine mesh is estimated by Richardson extrapolation.

**Inverse calibration.** The curve up to necking comes from the test and is not changed. One parameter tilts
MaterialFit's estimate after necking up or down; a bounded search solves the specimen for each trial (at most 40) until
the parameter is located. The fit is accepted when the mean difference is below 2 %. MaterialFit's own curve is solved
first, and a curve that is worse than it is never offered. It needs a test with data after the force peak and takes
about 10–20 minutes for round specimens and 1–2 hours for flat ones.

**Crack initiation.** ε<sub>f</sub> is either read from a solve pulled to the fracture elongation of the test, or entered by hand.

## Limitations

- Four fixed templates. The geometry is built in code; CAD files cannot be imported.
- Only crack initiation is estimated. Crack growth and the force drop at fracture are not modelled.
- One solve at a time.
- The mesh is refined automatically for the main output only; local values may need manual refinement.
- The inverse calibration has been tried on two real flat specimens of one alloy, and one of them did not reach the
  acceptance limit.
- Windows only.

## Development

```
simlink/          calculations and ANSYS models
  session.py      finds and starts ANSYS
  runner.py       solves the cases, mesh convergence, reference check, writes the run folder
  meshstats.py    change between meshes, Richardson extrapolation, time estimate
  calibrate.py    inverse calibration of the post-necking curve
  fracture.py     crack initiation
  compare.py      reads notched test curves
  specimen.py     fills model dimensions from the test specimen
  sweep.py        parameter grid (up to two parameters)
  references.py   hand calculations
  materials.py    link to MaterialFit
  history.py      reopens earlier runs
  pictures.py     contour plots (PyVista)
  report.py       PDF/Word report
  i18n.py         English texts from i18n/en.json
  cleanup.py      closes leftover ANSYS processes
  templates/      plate.py, tensile.py, flat.py, notched.py
webapi/           FastAPI server and background jobs (fake.py: ANSYS stand-in for tests)
web/              Svelte 5 interface; dist/ is the built version
i18n/en.json      English for every Turkish text of the app
validation/       data and scripts behind the validation section
launcher.pyw      desktop window
```

The server package is called `webapi` because MaterialFit, which is on the Python path, already has a `server` package.

Tests (no ANSYS needed; the ANSYS tests are skipped). Build the interface before the end-to-end test; it uses Edge:

```powershell
.venv\Scripts\pytest -q
npm --prefix web install
npm --prefix web test
npm --prefix web run build
npm --prefix web run e2e
```

Tests against a real ANSYS:

```powershell
$env:SIMLINK_MAPDL = "1"; .venv\Scripts\pytest -m mapdl
```

Development server with the ANSYS stand-in (two terminals):

```powershell
$env:SIMLINK_FAKE_MAPDL = "1"; .venv\Scripts\python -m uvicorn webapi.main:app --port 8651
npm --prefix web run dev
```

After a change in `web/`, run `npm --prefix web run build` and commit `web/dist/`. Design notes in `docs/` are in
Turkish.

### Documentation

This page exists in English (`README.md`, the default) and Turkish (`README.tr.md`). Change both in the same commit.
`tests/test_readme.py` fails when their sections, tables, numbers, commands or pictures no longer match, or when a link
or picture is missing. Pictures with text come in pairs: `name.png` (English) and `name.tr.png` (Turkish).

### Languages

Every text of the interface, the messages, the reports and the plots is in one file, `i18n/en.json`: the Turkish text is the key, the
English text is the value. To add a text, write it in Turkish in the code (`t('…')` in the interface, plain text in the
server's messages) and add its English line to that file. The tests fail and name the text if a translation is missing.
Values inside a sentence are written as `{name}`. Translation happens only when a text is shown, so calculations,
units, run files and file reading do not depend on the language.
