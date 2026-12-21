**English** | [Türkçe](README.tr.md)

<img src="assets/icon.png" width="96" alt="MaterialFit icon">

# MaterialFit

**A desktop-style app that turns laboratory test data into material properties ready for engineering simulation.**

Engineers simulate parts on a computer before making them. The simulation is only right if it knows how the material
really behaves: how stiff it is, when it starts to bend permanently, when it breaks. That information comes from a
*tensile test*, where a machine pulls a metal sample until it breaks and records thousands of raw numbers. Turning those
numbers into simulation input is usually manual spreadsheet work, where a small mistake is easy to miss.

MaterialFit does that step. Drop in the file from the testing machine, check the result on the chart, and export a table
for ANSYS, a widely used simulation program.

![MaterialFit with a measured aluminium test: stress–strain curve and calculated material properties](docs/screenshot.png)

*A real aluminium test (Al 6061-T651): the measured curve and the material properties calculated from it.*

### At a glance

- **Checked against real laboratory results:** 23 published tests on steel and copper alloys. Median difference from the
  laboratory: 0.6 % for stiffness, 0.2 % for yield strength, 0.04 % for tensile strength. The cases where it does *not*
  work well are [listed too](#where-it-does-not-work-well).
- **Handles real machine files:** different units, languages and column layouts, and up to 30 repeated tests at once.
- **Warns instead of guessing silently:** it shows how uncertain a result is and marks estimated values as estimates.
- **More than 300 automated tests** run on every change.

**Engineering topics:** mechanics of materials · tensile testing (ISO 6892-1) · plasticity and hardening models · finite
element analysis input (ANSYS)

**Built with:** Python (NumPy, SciPy, pandas, FastAPI) · Svelte / TypeScript · automated tests on GitHub Actions

**About:** a personal project by [Burak Can](https://github.com/burakkenn), Metallurgical and Materials Engineering
student at Istanbul Technical University (İTÜ). I defined the engineering requirements and checked the results; the code
was written with AI assistance (Claude). The companion project, [SimLink](https://github.com/burakkenn/simlink), runs
the simulations in ANSYS from Python.

---

*The rest of this page is the technical documentation.*

**Contents:** [Features](#features) · [Validation](#validation--verification) · [Installation](#installation) ·
[Usage](#usage) · [Limitations](#limitations) · [Development](#development)

## Features

| Input | Output |
|---|---|
| CSV, TXT, Excel or `.lis` files with force–elongation or stress–strain data | E, R<sub>p0.2</sub>, upper/lower yield, UTS, uniform and fracture elongation |
| One test, or up to 30 repeated tests of the same material | True stress–strain curve, Hollomon and Ludwik fits with R² |
| Optional: known E, reduction of area Z | Multilinear isotropic hardening table (Workbench CSV and APDL `TB,PLAS,,,,MISO`) |

- **Elastic modulus** found automatically. The fitting window is placed relative to the estimated yield strength
  (following ISO 6892-1 Annex G) and can be moved by hand. E and R<sub>p0.2</sub> come with a ± range that shows how much they
  change when the window is shifted slightly.
- **Yield:** 0.2 % offset, plus upper and lower yield when there is a distinct yield point. For such steels the ANSYS
  table starts at the lower yield stress and keeps the Lüders plateau flat.
- **Fixed E:** if E is known (handbook, extensometer test, modal test) it can be entered, and R<sub>p0.2</sub> and the ANSYS table
  use it. If the measured E is below half of the entered one (crosshead-only data), the elastic stretch of the machine
  is subtracted from the elongation (machine compliance correction).
- **Post-necking extension (an estimate):** beyond UTS a tensile test no longer gives the local stress directly. The
  curve is extended with a Swift–Voce blend, α·Swift + (1−α)·Voce. If the reduction of area **Z** is known, α is set
  from the Bridgman-corrected fracture point (neck shape from Le Roy); otherwise α = 0.5, adjustable with a slider.
- **Real machine files:** kN or N, strain in % or as a fraction, unit rows, Turkish/German headers and decimal commas,
  several specimens in one file, unloading–reloading loops, and an extensometer removed before fracture (the curve is
  continued with the crosshead column).
- **Repeated tests:** mean ± standard deviation with a scatter band; single specimens can be excluded.
- Excel summary export and a list of recent analyses. Everything runs on the local machine.
- **Turkish and English interface:** switch with TR / EN at the top right, at any time; the open analysis stays as it
  is and the choice is remembered. The Excel summary uses the same language.

## Validation & Verification

### Comparison with laboratory-reported values

The analysis was run on published machine files whose authors also report E, yield strength and UTS.

![Absolute difference from the laboratory values for every specimen](docs/validation-errors.png)

| Quantity | Comparisons | Median \|difference\| | Largest \|difference\| | Reference values |
|---|---|---|---|---|
| Young's modulus E | 23 | **0.6 %** | 18 % (Cu `B_02`) | S355 (3) + copper alloys (20) |
| Yield strength R<sub>p0.2</sub> | 20 | **0.2 %** | 11 % (Cu `B_02`) | copper alloys (20) |
| UTS | 23 | **0.04 %** | 0.2 % | S355 (3) + copper alloys (20) |

**How to read these numbers**

- Both sides start from the same raw curve, so this checks the analysis method. It is not an independent measurement of
  the material.
- The automatic E window was chosen partly with these files (median E error before that change: 2.9 %), so they are not
  a blind test.
- All 23 runs use the full curve: extensometer data, continued with the crosshead column after the extensometer was
  removed. With the extensometer column alone the force peak is not in the data and UTS comes out 6–48 % too low; the
  app warns about this.
- For S355 the laboratory reports the upper yield strength instead of R<sub>p0.2</sub>, so S355 is not in the yield row.

### Datasets

| Dataset | Used for | Result |
|---|---|---|
| S355 steel, 3 specimens ([Zenodo 6778336](https://doi.org/10.5281/zenodo.6778336)) | Laboratory comparison | In the table above |
| KupferDigital cast copper alloys, 20 specimens ([Zenodo 10820299](https://doi.org/10.5281/zenodo.10820299)) | Laboratory comparison | In the table above |
| Polymer, 5 specimens in one file ([Zenodo 11393042](https://doi.org/10.5281/zenodo.11393042)) | File reading | UTS matches the file (39.8–40.1 MPa). **E is too high** (see below) |
| Copper with 9 unloading loops ([Zenodo 17486793](https://doi.org/10.5281/zenodo.17486793)) | File reading | E 111 GPa, plausible for copper; no laboratory value to compare with |
| Eurofer97 at 25 °C and 300 °C ([Zenodo 21239964](https://doi.org/10.5281/zenodo.21239964)) | File reading | Strength values are read; **E is unusable** (see below) |
| Al 6061-T651, 19 specimens ([Mendeley rd6jm9tyb6](https://doi.org/10.17632/rd6jm9tyb6.2)) | Plausibility against handbook values | E 55–71 GPa, mean 64 (handbook 68.9); R<sub>p0.2</sub> 240–302 MPa (276); UTS 266–331 MPa (310) |
| QP1000 steel, 3 directions ([Zenodo 14609769](https://doi.org/10.5281/zenodo.14609769)) | Plausibility | E 201–206 GPa; R<sub>p0.2</sub> 735–775 MPa; UTS 1077–1085 MPa |

The screenshot at the top shows Al 6061-T651 specimen `T_020_I_1`, one of the cleaner curves in its set.

The datasets are published under CC BY 4.0. The raw files are not stored in this repository.

### Where it does not work well

| Case | What happens | What helps |
|---|---|---|
| Copper alloy CuZn21Si3P (`B_01`, `B_02`) | The curve bends from the start: E is 86 GPa instead of 104–106, so R<sub>p0.2</sub> is 11 % too high | With the laboratory E entered, R<sub>p0.2</sub> is 334 and 351 MPa (laboratory: 334 and 352) |
| Al 6061-T651 | E scatters by about 5 GPa (one standard deviation) and averages 7 % below the handbook value; the strain (DIC) signal is noisy | Enter a known E |
| Crosshead elongation only (S355) | E is about 7 GPa instead of 196–199, because the machine stretches too; the app warns | Enter a known E, or use extensometer data |
| Eurofer97 | Strain does not increase over the first ~170 MPa, so E is 115 GPa (25 °C) and 31 GPa (300 °C) | Enter a known E |
| Polymers | E is 3.1–8.2 GPa; the file reports 1.1–2.1 GPa. Polymers need the ISO 527 strain range | Out of scope: the tool is for metals |

### Verification with known answers

Synthetic curves with known parameters (E = 200 GPa, Ludwik σ₀ = 300 MPa, K = 600 MPa, n = 0.4), including noise and
grip slack, are part of the automated tests; the parameters are recovered within 1–5 %. More than 300 tests (pytest,
Vitest, Playwright) run on GitHub Actions at every push.

Details, per-specimen results and scripts: [validation/robust](validation/robust/README.md) (laboratory comparison) and
[validation](validation/README.md) (handbook comparison). The post-necking part is checked separately, by simulating the
test in ANSYS with [SimLink](https://github.com/burakkenn/simlink).

## Installation

**Requirements**

| | |
|---|---|
| Operating system | Windows 10/11 (developed and tested on Windows only) |
| Python | 3.14 (the version used for development and CI; older versions are untested) |
| Browser | Microsoft Edge for the app window; without Edge the default browser is used |
| Python packages | numpy, scipy, pandas, openpyxl, FastAPI, uvicorn, python-multipart ([requirements.txt](requirements.txt)) |
| Not needed | ANSYS (only to use the exported table) and Node.js (the built interface is in the repository) |

In PowerShell:

```powershell
git clone https://github.com/burakkenn/materialfit.git
cd materialfit
py -3.14 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

Start the app in its own window:

```powershell
.venv\Scripts\pythonw launcher.pyw
```

Closing the window also stops the local server. Alternatively `.\MaterialFit.bat` starts it with a console and opens
http://127.0.0.1:8502 in the browser. Logs are in `%LOCALAPPDATA%\MaterialFit\`.

## Usage

The app starts in Turkish; click **EN** at the top right for English. To try it without your own data, click
**Try with sample data** (a synthetic steel curve).

1. **Load the data.** Drop one file, or several repeated tests together.
   - *Force–elongation:* choose the columns and enter the cross-section A₀ (mm²) and gauge length L₀ (mm).
   - *Stress–strain:* stress in MPa; strain in percent is recognized and converted.
   - If the extensometer was removed during the test, select the crosshead displacement under *Crosshead column*.
   - Data after fracture is cut off automatically.
2. **Check the elastic region.** If the E line does not follow the straight part of the curve, move the range, or enter
   a known E.
3. **Review the results:** parameters, true stress–strain curve, hardening fits and the post-UTS estimate. Enter Z if it
   was measured.
4. **Export to ANSYS.** Download the Workbench CSV and paste it into *Engineering Data → Plasticity → Multilinear
   Isotropic Hardening*, or copy the APDL commands. The stress unit in Engineering Data must be **MPa**. The table goes
   up to a plastic strain of 1.0; rows beyond UTS are marked as estimates.

## Limitations

- The measured true stress–strain curve is valid up to necking (UTS). Everything after it is a Swift–Voce estimate.
- The Bridgman correction was developed for round bars; for flat specimens it is approximate.
- E from crosshead data is usually too low. The app warns when E is outside 40–450 GPa.
- Poisson's ratio cannot be found from these data and is entered by hand (default 0.30, at most 0.49).
- Brittle materials that break before 0.2 % plastic strain get E, UTS and elongation only, no plasticity table.
- At least 20 data points are needed.
- No rate- or temperature-dependent model such as Johnson–Cook; that needs other tests.

## Development

The calculations are in the `materialfit/` package and do not depend on the interface (entry point
`materialfit.pipeline.analyze`). `server/` is a FastAPI server; `web/` is the Svelte 5 interface. The built interface
`web/dist/` is committed so that users do not need Node.js.

```powershell
npm --prefix web install
```

Development server (two terminals):

```powershell
.venv\Scripts\python -m uvicorn server.main:app --port 8599
npm --prefix web run dev
```

Tests (build the interface before the end-to-end test; it uses Edge):

```powershell
.venv\Scripts\pytest -q
npm --prefix web test
npm --prefix web run build
npm --prefix web run e2e
```

### Documentation

This page exists in English (`README.md`, the default) and Turkish (`README.tr.md`). Change both in the same commit.
`tests/test_readme.py` fails when their sections, tables, numbers, commands or pictures no longer match, or when a link
or picture is missing. Pictures with text come in pairs: `name.png` (English) and `name.tr.png` (Turkish).

### Languages

Every text of the interface, the messages and the Excel summary is in one file, `i18n/en.json`: the Turkish text is the key, the
English text is the value. To add a text, write it in Turkish in the code (`t('…')` in the interface, plain text in the
server's messages) and add its English line to that file. The tests fail and name the text if a translation is missing.
Values inside a sentence are written as `{name}`. Translation happens only when a text is shown, so calculations,
units and file reading do not depend on the language.

Design notes in `docs/` are in Turkish.
