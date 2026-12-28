**English** | [Türkçe](README.tr.md)

<img src="assets/icon.png" width="96" alt="SimLink icon">

# SimLink

**A desktop app that turns laboratory test data into material data, uses it to simulate parts in ANSYS and checks the
results against real tests.**

Engineers use simulation programs such as ANSYS to see how a part carries load before it is made. The simulation is only
right if it knows how the material really behaves: how stiff it is, when it starts to bend permanently, when it breaks.
That information comes from a *tensile test*, where a machine pulls a metal sample until it breaks and records thousands
of raw numbers. Turning those numbers into simulation input is usually manual spreadsheet work, where a small mistake is
easy to miss. The simulation still gives an answer either way, but not always a right one. Checking it takes several
extra steps that are slow by hand and easy to skip.

SimLink does this work in two steps:

1. **Material.** Drop in the file from the testing machine and check the result on the chart. SimLink calculates the
   material properties and the table ANSYS needs. This step works without ANSYS.
2. **Simulation.** Choose a ready specimen and enter its dimensions, or open your own part from a STEP file and show on
   it where it is held and loaded. SimLink builds the model, solves it in ANSYS, compares the result with a known formula
   or a real test where one is available, and warns when the result should not be trusted.

![Material step with a measured aluminium test: stress–strain curve and calculated material properties](docs/img/material/screenshot.png)

*Step 1, Material. A real aluminium test (Al 6061-T651): the measured curve and the material properties calculated from
it.*

![Simulation step with a notched steel specimen: simulated and measured force–extension curves and the von Mises stress](docs/img/app.png)

*Step 2, Simulation. A notched steel specimen solved in ANSYS and compared with two published laboratory tests. Thick
line: ANSYS; dashed lines: the tests. The colors on the specimen are the von Mises stress.*

![Your own part in the Simulation step: a bracket from a STEP file with the von Mises stress on it, the verdict and the safety factor](docs/img/part.png)

*Step 2 with your own part. A bracket opened from a STEP file, held at the back of its upright plate and loaded at the hole
of the other one, solved in ANSYS. The deformation is enlarged so that it can be seen.*

### At a glance

- **Material data checked against real laboratory results:** 23 published tests on steel and copper alloys. Median
  difference from the laboratory: 0.6 % for stiffness, 0.2 % for yield strength, 0.04 % for tensile strength. The cases
  where it does *not* work well are [listed too](#where-it-does-not-work-well).
- **Simulations close to real tests:** the peak force of three notched steel specimens came out within 4 % of the test
  average, with nothing adjusted to fit those tests.
- **Learns from a test:** when a metal sample starts to thin before breaking, its behaviour can no longer be calculated
  directly. SimLink finds it by repeating the simulation until it matches the test. On two aluminium samples the error
  fell from 4.8 % to 0.9 % and from 6.2 % to 3.9 %; the second is [reported as not good enough](#inverse-material-calibration-al-6061-t651).
- **Opens your own part:** a STEP file from any CAD program. It answers whether the part holds, warns when a thin part
  would buckle before it yields, and says so when the stress at a sharp corner or a fixed edge cannot be relied on.
- **Estimates when a crack starts:** a limit taken from one notch shape predicted two others within 10 %.
- **Handles real machine files:** different units, languages and column layouts, and up to 30 repeated tests at once.
- **Warns instead of guessing silently:** it shows how uncertain a result is and marks estimated values as estimates.
  What it cannot do is listed under [Limitations](#limitations).
- **More than 1600 automated tests** cover the calculations and the interface.

**Engineering topics:** mechanics of materials · tensile testing (ISO 6892-1) · plasticity and hardening models · finite
element analysis (ANSYS Mechanical APDL) · mesh convergence · validation against tests

**Built with:** Python (PyMAPDL, NumPy, SciPy, pandas, FastAPI) · Svelte / TypeScript · automated tests

**About:** a personal project by [Burak Can](https://github.com/burakkenn), Metallurgical and Materials Engineering
student at Istanbul Technical University (İTÜ). I defined the engineering requirements and checked the results; the code
was written with AI assistance (Claude).

---

*The rest of this page is the technical documentation.*

**Contents:** [Features](#features) · [Templates](#analysis-templates) · [Validation](#validation--verification) ·
[Installation](#installation) · [Usage](#usage) · [Methods](#methods) · [Limitations](#limitations) ·
[Development](#development)

## Features

### Step 1: Material

| Input | Output |
|---|---|
| CSV, TXT, Excel or `.lis` files with force–extension or stress–strain data | E, R<sub>p0.2</sub>, upper/lower yield, UTS, uniform and fracture elongation |
| One test, or up to 30 repeated tests of the same material | True stress–strain curve, Hollomon and Ludwik fits with R² |
| Optional: known E, reduction of area Z, specimen sizes | Multilinear isotropic hardening table for the Simulation step, also as Workbench CSV and APDL `TB,PLAS,,,,MISO` |

- **Elastic modulus** found automatically; the fitting window can be moved by hand. E and R<sub>p0.2</sub> come with a ± range that
  shows how much they change when the window is shifted slightly; for E it also has the 1 % of a class 1 extensometer. In
  2700 made-up noisy tests with a known E, 95 of 100 are within 4.8 % and the ± holds the true E in 97 of 100. A strain signal
  that is wrong as a whole does not show in it.
- **Yield:** 0.2 % offset, plus upper and lower yield when there is a distinct yield point.
- **Fixed E:** if E is known (handbook, extensometer test, modal test) it can be entered, and R<sub>p0.2</sub> and the ANSYS table
  use it.
- **Post-necking extension (an estimate):** beyond UTS a tensile test no longer gives the local stress directly, so the
  curve is [extended with a formula](#methods).
- **Real machine files:** kN or N, strain in % or as a fraction, unit rows, Turkish/German headers and decimal commas,
  several specimens in one file, unloading–reloading loops, and an extensometer removed before fracture (the curve is
  continued with the crosshead column).
- **Repeated tests:** mean ± standard deviation with a scatter band; single specimens can be excluded.
- **Ready tables:** a Workbench hardening table (CSV) can be loaded instead of a test.
- Excel summary export and a list of recent analyses.

### Step 2: Simulation

- **Mesh convergence:** the mesh is refined step by step until the main result changes by less than 2 %.
- **Analytical check:** each result is compared with a hand calculation where one exists.
- **Test comparison:** simulated tensile curves are plotted against the measured curve.
- **Inverse calibration:** the hardening curve after necking, which a tensile test does not give directly, is found by
  simulating the test repeatedly until the curves match.
- **Result on the specimen:** stress, plastic strain and displacement are drawn in color on the 3D specimen; a slider
  goes through the solution.
- **Your own part:** open a STEP file, tap the faces where the part is held and loaded, and see the stress, the
  displacement and the safety factor on the part itself. Its own weight can be included, and the result can be saved as
  a PDF/Word report.
- **Other sizes for your own part:** change hole and shaft diameters and rounding radii, move flat faces and round sharp
  edges without going back to the CAD program; the part on the screen follows. The changed part can be saved as STEP.
- **A range of sizes for your own part:** solve one size at up to 20 values in one go, for example a hole from 5 to 15 mm,
  and compare stress, displacement, safety factor and mass in a chart and a table.
- **Assemblies:** a STEP file may hold up to 30 parts. Each gets its own material, SimLink finds where they touch, and
  each joint is either glued or free to separate. The result shows the stress and safety factor of every part.
- **Try it live:** once your own part is solved, turn the load by hand on the part and change its size and the material;
  colors, stress and safety factor follow at once. It also finds the worst and the strongest direction.
- **Broken part detective:** if the part you have broke, tap the place; it shows which direction of the load pulls the part
  apart most exactly there, at which load yielding starts and in which direction the crack is expected to open.
- **Part doctor:** it tries small changes on your own part (a softer corner, a thicker or thinner wall, a shorter end, a
  smaller hole), solves each one in ANSYS and shows which makes the part stronger and which makes it lighter. The old and
  the new shape stand side by side with their sizes.
- **1000 parts:** no two real parts are the same. Say how much the material, the load and the sizes can differ, and see 1000 of
  your parts side by side: how many do not hold (deform permanently), which difference causes it, and the load at which only 1 in 1000 does.
- **Beyond yield:** when the stress in your own part passes the yield stress, a second calculation shows where the part
  deforms permanently, how much bend stays after the load is removed, and how many times the load it can
  carry (searched up to 4 times).
- **Crack initiation** (critical plastic strain), parameter sweeps, contour plots, a run history and PDF/Word reports.

### Both steps

- **One material:** the simulation takes its material from the Material step. A change there (range of E, fixed E, mean of
  several tests) reaches the simulation without loading anything again. The one exception: if you choose *Use this curve*
  after an inverse calibration, the tensile and notched simulations use that curve until the material is changed; the
  Material step keeps showing its own.
- **Turkish and English interface:** switch with TR / EN at the top right, at any time, even while a solution is
  running. The open work stays as it is and the choice is remembered. The Excel summary, the reports and the contour
  plots use the same language.
- **Helper:** an AI that opens from the button at the bottom right. It answers questions about the open screen, and turns
  wishes such as "make it lighter but keep the holes" or "I will hang 200 kilos on this arm" into a plan, a load or a
  material. It changes nothing before you press its button. It works with your ChatGPT plan or with the Claude Code on your
  computer, and can be turned off.
- All calculations run on the local machine. Something goes to the internet only when you ask the Helper. The app opens on
  the step you left, with the last material loaded.

## Analysis templates

| Template | Model | Main output | Reference | Tolerance |
|---|---|---|---|---|
| Plate with a hole | Quarter symmetry, PLANE183, plane stress, linear elastic | K<sub>t,net</sub> | Heywood: 2 + (1 − d/W)³ | 3 % |
| Tensile specimen, round | Axisymmetric PLANE183, multilinear isotropic hardening (MISO), large strain | F<sub>max</sub>, force–elongation curve | Elastic range: F = E·A₀·ΔL/L₀; measured curve | 2 % |
| Tensile specimen, flat (ASTM E8 type) | 3D one-eighth, SOLID185 enhanced strain, same plasticity and loading | F<sub>max</sub>, force–elongation curve | Elastic range: F = E·W·t·ΔL/L₀; measured curve | 2 % |
| Notched round tensile specimen | Axisymmetric PLANE183, same plasticity | Force–elongation curve, peak force | Mean peak force of the loaded notched tests | 5 % |
| Your own part (STEP file) | 3D, SOLID187 (quadratic tetrahedra), linear elastic, meshed with Gmsh; beyond yield, on request, elastic–plastic with small displacements | Largest von Mises stress away from the fixed faces, displacement, the load at which it buckles; beyond yield also the plastic strain, the bend that stays and the load margin | None; the reaction forces must equal the load | 0.1 % |

*How is the model built?* under *Other dimensions* explains the model of each template step by step.

The tensile and notched templates take their material from the Material step: either a tensile test or a ready Workbench
table. A table holds no test curve, so the tensile specimen then has no curve to be compared with. The tests of a notched
specimen are loaded in the Simulation step. The plate is linear elastic and has its own boxes for E and ν; they are
filled from the Material step when a material is loaded and can be changed. Your own part has a material page: the
loaded tensile test, 16 ready materials (steel, aluminium, titanium and others), or values typed by hand. The page says
which condition the values of a ready material belong to, whether the yield stress is a minimum or a typical value, and
where it comes from.

## Validation & Verification

### Checks of the Material step

#### Comparison with laboratory-reported values

The analysis was run on published machine files whose authors also report E, yield strength and UTS.

![Absolute difference from the laboratory values for every specimen](docs/img/material/validation-errors.png)

| Quantity | Comparisons | Median \|difference\| | Largest \|difference\| | Reference values |
|---|---|---|---|---|
| Young's modulus E | 23 | **0.6 %** | 18 % (Cu `B_02`) | S355 (3) + copper alloys (20) |
| Yield strength R<sub>p0.2</sub> | 20 | **0.2 %** | 11 % (Cu `B_02`) | copper alloys (20) |
| UTS | 23 | **0.04 %** | 0.2 % | S355 (3) + copper alloys (20) |

**How to read these numbers**

- Both sides start from the same raw curve, so this checks the analysis method. It is not an independent measurement of
  the material.
- The automatic E window was chosen partly with these files, so they are not a blind test.
- All 23 runs use the full curve: extensometer data, continued with the crosshead column after the extensometer was
  removed. With the extensometer column alone the force peak is not in the data and UTS comes out 6–48 % too low; the
  app warns about this.
- For S355 the laboratory reports the upper yield strength instead of R<sub>p0.2</sub>, so S355 is not in the yield row.

#### Datasets

| Dataset | Used for | Result |
|---|---|---|
| S355 steel, 3 specimens ([Zenodo 6778336](https://doi.org/10.5281/zenodo.6778336)) | Laboratory comparison | In the table above |
| KupferDigital cast copper alloys, 20 specimens ([Zenodo 10820299](https://doi.org/10.5281/zenodo.10820299)) | Laboratory comparison | In the table above |
| Polymer, 5 specimens in one file ([Zenodo 11393042](https://doi.org/10.5281/zenodo.11393042)) | File reading | UTS matches the file (39.8–40.1 MPa). **E is too high** (see below) |
| Copper with 9 unloading loops ([Zenodo 17486793](https://doi.org/10.5281/zenodo.17486793)) | File reading | E 111 GPa, plausible for copper; no laboratory value to compare with |
| Eurofer97 at 25 °C and 300 °C ([Zenodo 21239964](https://doi.org/10.5281/zenodo.21239964)) | File reading | Strength values are read; **E is unusable** (see below) |
| Al 6061-T651, 19 specimens ([Mendeley rd6jm9tyb6](https://doi.org/10.17632/rd6jm9tyb6.2)) | Plausibility against handbook values | E 55–71 GPa, mean 64 (handbook 68.9); R<sub>p0.2</sub> 240–302 MPa (276); UTS 266–331 MPa (310) |
| QP1000 steel, 3 directions ([Zenodo 14609769](https://doi.org/10.5281/zenodo.14609769)) | Plausibility | E 201–206 GPa; R<sub>p0.2</sub> 735–775 MPa; UTS 1077–1085 MPa |

The first picture on this page shows Al 6061-T651 specimen `T_020_I_1`, one of the cleaner curves in its set.

The datasets are published under CC BY 4.0. The raw files are not stored in this repository.

#### Where it does not work well

| Case | What happens | What helps |
|---|---|---|
| Copper alloy CuZn21Si3P (`B_01`, `B_02`) | The curve bends from the start: E is 86 GPa instead of 104–106, so R<sub>p0.2</sub> is 11 % too high | With the laboratory E entered, R<sub>p0.2</sub> is 334 and 351 MPa (laboratory: 334 and 352) |
| Al 6061-T651 | E scatters by about 5 GPa (one standard deviation) and averages 7 % below the handbook value; the strain (DIC) signal is noisy | Enter a known E |
| Crosshead elongation only (S355) | E is about 7 GPa instead of 196–199, because the machine stretches too; the app warns | Enter a known E, or use extensometer data |
| Eurofer97 | Strain does not increase over the first ~170 MPa, so E is 115 GPa (25 °C) and 31 GPa (300 °C) | Enter a known E |
| Polymers | E is 3.1–8.2 GPa; the file reports 1.1–2.1 GPa. Polymers need the ISO 527 strain range | Out of scope: the app is for metals |

#### Verification with known answers

Synthetic curves with known parameters (E = 200 GPa, Ludwik σ₀ = 300 MPa, K = 600 MPa, n = 0.4), including noise and
grip slack, are part of the automated tests; the parameters are recovered within 1–5 %.

Details, per-specimen results and scripts: [validation/material/robust](validation/material/robust/README.md)
(laboratory comparison) and [validation/material](validation/material/README.md) (handbook comparison). The post-necking
part of the curve is checked separately, by simulating the test in ANSYS (next section).

### Checks of the Simulation step

All results in this section are from real ANSYS 2026 R1 solves. The numbers, curves and scripts are in
[validation/](validation/README.md).

#### Inverse material calibration: Al 6061-T651

After necking, the stress state in a tensile specimen is no longer uniform, so the hardening curve cannot be computed
directly from force and elongation. SimLink starts from the estimate of the Material step and adjusts one parameter until
the simulated test matches the measured one. This was tried on two measured flat specimens:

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

#### Plate with a hole against the exact solution and the Heywood formula

W = 50 mm, L = 200 mm, t = 5 mm:

| d/W | K<sub>t,net</sub>, ANSYS | Exact solution | Difference | Heywood | Difference |
|---|---|---|---|---|---|
| 0.1 | 2.731 | 2.733 | −0.05 % | 2.729 | +0.1 % |
| 0.2 | 2.519 | 2.522 | −0.11 % | 2.512 | +0.3 % |
| 0.3 | 2.361 | 2.362 | −0.06 % | 2.343 | +0.8 % |
| 0.4 | 2.247 | 2.248 | −0.04 % | 2.216 | +1.4 % |
| 0.5 | 2.173 | 2.173 | −0.03 % | 2.125 | +2.2 % |

![Plate with a hole: hole diameter sweep against the Heywood formula](docs/img/plate-sweep.png)

*The same five cases in the app: five dots against the Heywood curve. The plate shows the von Mises stress of the
first case, d = 5 mm.*

The exact solution is a series solution of the plane elasticity equations fitted to the plate's edges (`validation/random/howland.py`).
The difference from Heywood grows with d/W, because the formula is an approximation that gets weaker for large holes.

#### Notched AP50 steel against tests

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

#### Crack initiation

The crack is assumed to start when the largest plastic strain in the model reaches a critical value ε<sub>f</sub>. ε<sub>f</sub> was found
from the r = 3.18 mm tests (0.337) and then used to **predict** the other two notches:

| Notch radius | Predicted elongation at cracking | Tests | Difference from the test mean |
|---|---|---|---|
| 1.52 mm | 0.645 mm | 0.572–0.610 mm | +9.3 % |
| 6.35 mm | 1.177 mm | 1.27 mm (both) | −7.3 % |

This is a rough criterion. It ignores stress triaxiality, and the predicted crack **location** is not reliable at
notches.

#### Other checks

| Check | Result |
|---|---|
| Flat Al 6061 specimen `T_020_A_1`, curve up to UTS | Largest difference from the test 0.14 %; UTS +0.9 %. The material comes from the same test, so this checks the model, not the material |
| Elastic force against F = E·A·ΔL/L₀ (round and flat) | 0.3 % |
| Mesh: main output between the last two meshes | Plate 0.1–0.5 %; tensile and notched below 0.1 % |
| Inverse calibration on simulated "tests" with a known answer | Both known curves recovered; mean stress difference after necking below 0.1 % |
| Your own part: plate with a hole, stress at the edge of the hole against the 2D plate template | 0.5 % |
| Your own part: 36 random parts of six kinds with a random load, each solved again on a much finer mesh | Highest stress: median 0.5 %, 95 of 100 within 1.4 %, never more than 1.8 % off; displacement within 0.3 % |
| Your own part: 49 parts made to mislead it (thin sheets, tiny holes, slanted and elliptical holes, two places stressed nearly alike), each solved again on a finer mesh | Highest stress: median 0.5 %, 95 of 100 within 1.4 %, never more than 2 % off; displacement within 0.6 % |
| Assemblies made to mislead it: 22 of two metals, glued or separable, each solved again on a finer mesh | Highest stress: median 0.1 %, never more than 1.1 % off; displacement within 0.9 % |
| Your own part: eight shafts that are pulled and eight pots under inner pressure against ANSYS's flat axisymmetric elements | Highest stress 0.4 to 2.4 % too high; displacement within 0.7 % |
| Your own part: 16 parts with sizes changed in SimLink against the same parts drawn with those sizes | Same volume and area; highest stress within 2.1 %, displacement within 0.1 % |
| Your own part: twisted bar, disc under pressure, curved beam, ball-shaped hollow and others against exact solutions | Within 2 %, except the hollow: 3.9 % too high |
| Your own part: cantilever beam against beam theory | Bending stress 0.1 %, tip deflection 0.5 % |
| Your own part: tube under inner pressure against Lamé's formula | Hoop stress inside 0.6 %, outside 1.05 % |
| Your own part: the same beam under its own weight | Bending stress 0.3 %, tip deflection 0.6 %; displacements equal to those of ANSYS's own gravity load |
| Your own part, *Try it live*: a bracket under a slanted force against the same load solved directly in ANSYS | Stress and displacement are the same (difference below 0.01 %); in 120 other directions on three parts at most 0.4 % |
| *Try it live*: 240 random directions on six parts, each solved again on another mesh | Highest stress: median 0.6 %, 95 of 100 within 3.4 % |
| *Try it live*: 90 random directions on 15 misleading parts, each direction solved by the app on its own | Highest stress: median 0.8 %, never more than 3.7 % off |
| Your own part, *Part doctor*: cantilever beam, six changes of its width and height against beam theory | Change of the stress within 1 % |
| *Part doctor*: 34 changes on three parts, each solved again on another mesh | Change of the stress: 95 of 100 within 2 %; better or worse always as said |
| *1000 parts*: 90 random parts with all sizes changed, each solved on its own | Highest stress: median 0.4 %, 95 of 100 within 1.4 % |
| *Broken part detective*: 240 hidden random loads, only the place of the largest pull is given | First answer within 45° in 65 of 100, one of the up to three answers in 95 of 100 (by chance about 15 and 40) |
| Your own part, a force on a hole: against a steel pin in contact with it, five cases without clearance | Highest stress −7 to +14 %; spread evenly round the hole it would be 15 to 54 % too low |
| Your own part, a force on a hole whose pin has clearance: 24 random flat lugs against a steel pin in contact with them | Highest stress −4 to +13 %, 22 of 24 within 10 %; taken without clearance it would be up to 81 % too low |
| The same in the app: 12 random brackets and lugs with pin clearance, each solved again on a much finer mesh | Highest stress: median 0.4 %, never more than 2.6 % off |
| Your own part, pressure on three faces and own weight at once, one part of each of six kinds | Displacements equal to those of ANSYS's own pressure and gravity loads |
| Your own part beyond yield: six random parts at twice the load at which they begin to yield, each solved again on a finer mesh | Move under the load at most 0.6 % off, the load that the part still carries at most 1.8 %; the bend that stays at most 1.6 % where SimLink calls the mesh fine enough, and 3.7 % on a thin plate where it calls the numbers rough |
| Assembly, glued: four random pairs of metal bars on top of each other, bent | Tip 0.8 %, stress in both metals 0.3 % |
| Your own part, buckling: a column in one and in two pieces, a flat strip and a narrow beam that turns over sideways, against the exact formulas | Columns 0.2 %, strip 0.8 %, narrow beam 1.7 % |
| Your own part beyond yield: a bar pulled until its whole section yields | Load margin 1.25, theory 1.25 |
| Your own part beyond yield: cantilever beam at 1.4 times its first yield | Tip deflection 1.4 %, bend that stays 0.18 mm against 0.22 mm; gives way at 1.56 times its first yield (theory: 1.5 to 1.73, depending on how far the held face stiffens it) |
| Assembly, glued: the same beam in two pieces against beam theory | Bending stress below 0.1 %, tip deflection 0.5 % |
| Assembly, glued: a bar of steel and aluminium pulled along its length | Elongation 0.2 % |
| Assembly, separable: two halves pulled apart, then pressed together | Apart: no stress crosses the joint. Together: stress 1.8 % |
| Your own part: the same corner rounded and sharp | Rounded: the stress settles. Sharp: it keeps growing and the app refuses to call it a real value |

![Flat Al 6061 specimen in the app: von Mises stress, and the ANSYS curve with the measured test](docs/img/flat-mesh-contour.png)

*The flat Al 6061 specimen `T_020_A_1` in the app: von Mises stress on the specimen, the ANSYS curve (thick) with the
measured test (dashed), and the mesh at which the result settled. The difference from the test curve is taken up to UTS;
after it the two curves separate.*

To repeat the plate analysis by hand in Workbench, see the [step-by-step guide](docs/elle-analiz-rehberi.md) (in
Turkish).

## Installation

### Requirements

| | |
|---|---|
| Operating system | Windows 10/11 (developed and tested on Windows only) |
| Python | 3.14 (the version used for development; older versions are untested) |
| ANSYS | Only for solving in the Simulation step: a local installation with Mechanical APDL and **your own valid license**. Tested with 2026 R1 only |
| Browser | Microsoft Edge for the app window and for PDF reports; without Edge the app opens in the default browser |
| Python packages | ansys-mapdl-core 0.74, numpy, scipy, pandas, openpyxl, matplotlib, pyvista, python-docx, FastAPI, uvicorn, python-multipart, psutil, gmsh 5 (opens and meshes STEP files; its own license is AGPL) ([requirements.txt](requirements.txt)) |
| Not needed | Node.js (the built interface is in the repository) |

### What works without ANSYS

The app installs and starts on a computer without ANSYS or a license. The whole Material step works there, including the
Workbench CSV, the APDL commands and the Excel summary. In the Simulation step you can set up an analysis, open a STEP file,
open earlier runs and save their reports. *Solve*, refining the mesh and the inverse calibration need ANSYS. The Helper
answers questions without ANSYS too.

### ANSYS license

SimLink contains no license, license server address or ANSYS file. It starts the ANSYS on your computer, and ANSYS gets
its license the way it is already set up there: a license on the machine, a company license server or a university
license server. **If Mechanical APDL starts on your computer, SimLink should be able to start it too.**

- If your license server is only reachable over a VPN, connect the VPN before solving.
- The app was developed with a license from Istanbul Technical University (İTÜ), so some messages in the interface say
  "İTÜ VPN". With another license, read this as "the connection to your license server". Nothing in the program depends
  on İTÜ.
- The ANSYS Student version has not been tested.
- You are responsible for using ANSYS within the terms of your license.

### Setup

In PowerShell:

```powershell
git clone https://github.com/burakkenn/simlink.git
cd simlink
py -3.14 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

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
Alternatively `.\SimLink.bat` starts it with a console and opens http://127.0.0.1:8502 in the browser. Logs are in
`%LOCALAPPDATA%\SimLink\`.

### Trying the Simulation step without ANSYS

A test mode replaces ANSYS with a stand-in. **The simulation results are then made up** and only good for seeing how the
app works; the Material step calculates as usual. Runs are still written to the run folder, so a separate one is set
here:

```powershell
$env:SIMLINK_FAKE_MAPDL = "1"
$env:SIMLINK_OUT_ROOT = "$env:TEMP\simlink-demo"
.venv\Scripts\python -m uvicorn webapi.main:app --port 8651
```

Then open http://127.0.0.1:8651.

## Usage

The app starts in Turkish; click **EN** at the top right for English. The two steps are at the top left: *Material* and
*Simulation*. *Run history* and the light or dark theme are at the top right. To try the app without your own data, click
*Try with sample data* in the Material step (a synthetic steel curve).

In both steps the panel on the right shows the main values. The rows under them open the details, and each row shows its
current state, for example *Mesh: settled at mesh 2*.

### Using the Material step

1. **Load the data.** Drop one file, or several repeated tests together.
   - The columns, the units and the specimen are in the row *File and specimen details*.
   - *Force–extension:* choose the columns and enter the cross-section A₀ (mm²) and gauge length L₀ (mm). A₀ is also
     calculated from the diameter, or from width and thickness. If the file gives A₀ and L₀, they are filled in.
   - *Stress–strain:* stress in MPa; strain in percent is recognized and converted. The specimen details are optional
     here; the simulation uses them for the model.
   - If the extensometer was removed during the test, select the crosshead displacement under *Crosshead column*.
   - Data after fracture is cut off automatically.
   - No test, only a ready hardening table? Click *Load Workbench table* and enter E and ν.
2. **Check the elastic region.** If the E line does not follow the straight part of the curve, drag the two orange handles
   on the curve. The same range can be typed in the row *Elastic fit range*, where a known E can also be entered.
3. **Review the results.** *Test curve*, *True curve* and *Post-necking (estimate)* under the chart change the view. *All
   results* lists every value and *Specimens* the repeated tests. Enter Z under *File and specimen details* if it was
   measured.
4. **Use the material.** *Go to Simulation with this material* opens *Your own part* in the Simulation step;
   your part and the ready specimens both get this material. To use it in your own ANSYS
   model instead, open *Workbench table*, download the CSV and paste it into *Engineering Data → Plasticity → Multilinear
   Isotropic Hardening*, or copy the APDL commands. The stress unit in Engineering Data must be **MPa**. The table goes up
   to a plastic strain of 1.0; rows beyond UTS are marked as estimates.

### Using the Simulation step

*Your own part* and *Ready specimens* at the top left choose what is solved. The steps below are for the ready specimens.

1. **Choose a specimen:** click *Plate with a hole*, *Tensile specimen* (round or flat) or *Notched tensile specimen*, then
   *Examine this*. For the tensile and notched specimens the panel names the material; *change* takes you back to the
   Material step.
2. **Set the dimensions** with the sliders or by typing; the specimen on the screen follows. Sizes from the Material step
   are already filled in; values the test does not have are marked. The remaining sizes are under *Other dimensions*. For a
   notched specimen, load its force–extension tests under *Test comparison*. To run a study, choose up to two parameters
   under *Try several sizes*.
3. **Press *Solve*.** Solving runs in the background; finished cases appear at once. *Stop* stops after the current
   case. A plate case takes seconds, a round specimen about a minute, a flat 3D specimen 10–20 minutes.
4. **Read the result on the specimen.** The colors show stress, plastic strain or displacement. Drag the specimen to turn
   it. For the tensile and notched specimens the slider under the curve moves along the solution: the specimen, the marked
   point and the two values follow it. For the plate the slider is the load, from 0 to 100 %: the plate follows it, and
   the point on the Heywood curve stays where it is. *Show inside* takes a quarter out of a
   round specimen, and *Enlarge chart* opens the full chart.
5. **Check** the rows *Mesh* and *Results table*. *Open folder* shows the run's files.
6. **Optional:** refine the mesh once more (*Mesh*), calibrate the hardening curve after necking (*Inverse analysis*), find
   the *Crack initiation*, or save a PDF/Word report (*Save report*). *Run history* reopens earlier runs and lays the curve
   of an earlier run over the current one.

For the flat/round choice: the setting in the Material step is the shape of the **test** specimen, the one in the
Simulation step is the shape of the **model**. The model follows the test when the test changes, not the other way round.

If the Material step shows the mean of several tests, the model gets the mean of their sizes and the chart shows the
curve of every test.

### Using your own part

1. **Open the file:** *Choose STEP file*, or drop the file on the window. It may hold one part or an
   assembly of up to 30. The size in mm is shown, so a wrong unit is easy to notice.
2. **Choose the material** under *Material*. E and ν are required. Without a yield stress the app cannot say whether the
   part holds; without a density it shows no mass. For an assembly the row is called *Parts and joints*: choose a material
   for every part, and for every joint *Glued* (welds, adhesive) or *Separable* (faces held by bolts, which only rest on
   each other). Separable joints take longer to solve.
3. **Change sizes if you want** under *Dimensions*: tap a hole, a shaft, a rounding or a flat face and use the slider or type a
   number; tap an orange edge to round it. Holes or roundings of the same size change together unless you choose *Only
   this one*. The faint shape is the part as in the file; the file itself never changes. *Save as STEP* writes the
   changed part to a new file. This is for files with a single part.
   With *Solve a range* the chosen size is solved at several values: enter the start, the end and how many. In the result,
   tap a row or a point to see the part at that size, open its colored result, or press *Use this size* to keep it.
4. **Show how it is held and loaded:** with *Fix*, tap the faces that cannot move; with *Load*, tap the faces that carry
   a force (N) or a pressure (MPa). Drag the part to turn it. The arrows show where each load pushes.
5. **Press *Solve*** and read the verdict. The number in the panel is the largest stress away from the fixed faces:
   places closer to them than 4 % of the part's diagonal are left out. The colors show the whole part. *Apply the load* puts the load on from 0 to 100 %.
   For an assembly a table lists every part; press a row to see only that part.
6. **Check** the row *Mesh*, which lists every mesh that was solved.
7. **If the yield stress is exceeded,** press *Calculate beyond yield* (a few minutes, up to half an hour for a detailed part). The slider then loads the part and
   lets it go again. When the part is made of the tensile test that is loaded in the Material step at the time of the
   solve, its hardening curve is used; otherwise the material is taken not to harden at all, which is on the safe side.
   This is for files with a single part.

The four tools below stand above the solved part. One that cannot be used for this part is faded and says why; press it to
read more.

8. **To see other directions,** press *Try it live*, then *Start*. ANSYS solves the part once in a few directions (a minute or two); after
   that everything is immediate. Drag the orange ball or press a direction, change the load and the material. This quick
   calculation uses the mesh that was refined for the first load, so in another direction or material the stress can be
   slightly different; press *Solve it like this in ANSYS* to be sure. It works for a file with a single part, with one
   force and without its own weight.
9. **To find the directions a load that broke a part may have come from,** press *Broken part detective* and tap the place where it broke. It uses the same
   directions as *Try it live*; if they are not there yet, ANSYS solves them once. *Fit to the break* is the pull at the
   broken place as a share of the largest pull in the part for that direction: at 100% the part is pulled most right
   there. Only pull counts, because a crack does not open where the material is pressed. Up to three suspected directions are listed; you can also search by dragging the orange ball. The black line with
   the white rim assumes that a crack opens perpendicular to the largest pull. The detective assumes that the load was on the face
   you chose and uses a linear calculation: a scratch, a bad weld or a blow on another face is not included. For a break at the
   edge of a held face the direction is not certain. It works for a file with a single part, with one force, without its own
   weight and with a known yield stress.
10. **To improve the part,** press *Part doctor*, then *Start*. SimLink finds up to eleven small changes on the surfaces that are neither
   fixed nor loaded, solves each one, then solves the best ones together (about 10 minutes for a simple part; if you stop
   it, what is solved by then is kept). *Make stronger* lists what lowers the stress, *Make lighter* what saves material
   while the safety factor stays above the limit you choose. Open a row to see the shape before and after, and press *Use
   this change* to put it on the part; your file does not change. It works for a file with a single part whose yield
   stress is known. It judges only this load, so check yourself that the changed part still fits in its place.
11. **To see how many of 1000 parts would not hold,** press *1000 parts*. Each part gets its own strength and load at random; ±
   is the range in which 95 of 100 parts stay (normal distribution, independent of each other). The strength difference comes
   from your tensile tests when the part is made of a tested material with several specimens; the others are your estimate.
   *Include differences in size* solves up to four sizes near the highest stress a fifth smaller and larger in ANSYS (about 5
   minutes) and takes their effect from there; until then differences in size are not counted. *Does not hold* means that the highest
   stress away from the fixed faces passes the yield stress, not that the part breaks. It works for a file with a single
   part, without its own weight and with a known yield stress.

### Using the Helper

1. Press *Helper* at the bottom right. It opens under the menu, and you can use both together.
2. Press *Sign in with ChatGPT* and allow it on the page that opens in your browser. This is done once. To use it with
   Claude, Claude Code must be installed and signed in on your computer; choose it in the Helper's *Settings*.
3. Write your question or your wish. Green numbers are ANSYS results: the AI only says which number goes where, and SimLink
   writes the number. The rest of its text can be wrong.
4. If a proposal card comes, check it and press its button. In a plan for a lighter or stronger part you choose the sizes that
   stay (holes, walls, outer sizes…) and the lowest safety factor; *Part doctor* tries the changes in ANSYS.

| Goes to the AI | Does not go |
|---|---|
| Your question and the talk; the sizes, faces, material, load and result numbers of the open screen | STEP and test files, file names, folders |

When you turn it off in *Settings*, nothing is sent anywhere. The ChatGPT login is kept in
`%LOCALAPPDATA%\SimLink\yardimci.bin`, encrypted by Windows for your account, and *Sign out* deletes it.

### Reading the simulation results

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
| `case_XXX_scene.json` | The 3D result shown on the specimen |
| `parca.step`, `parca.json` | Your own part: a copy of the file, and its faces |
| `parca_dosya.step`, `parca_dosya.json` | Your own part solved with other sizes: the part as in the file (`parca.step` is then the changed part) |
| `olcu_001.step`, `olcu_001.json`, … | Your own part solved over a range: the part at every size |
| `parcalar.json` | An assembly: the results of every part on every mesh |
| `akma_sonrasi.json`, `akma_sonrasi_scene.json` | Your own part beyond yield: the numbers and the 3D result |
| `ag_001.json`, `canli.json` | Your own part: how the mesh was set, and the results of these directions for *Try it live* and the *Broken part detective* |
| `doktor.json`, `doktor_NNN*.json` | Your own part: the changes *Part doctor* tried, with the shape, the drawing and the colors of each |
| `bin_parca.json` | Your own part: the sizes solved a bit smaller and larger for *1000 parts* |
| `ag_gecmisi.csv` | Mesh history: elements, main value and local values of every mesh |
| `ters_cozum/` | Inverse calibration: all trials (`denemeler.csv`) and the curve found (`egri.csv`) |

## Methods

**Elastic modulus and yield.** The fitting window of E is placed relative to the estimated yield strength (following
ISO 6892-1 Annex G). For steels with a distinct yield point the ANSYS table starts at the lower yield stress and keeps
the Lüders plateau flat. If E is entered by hand and the measured E is below half of it (crosshead-only data), the
elastic stretch of the machine is subtracted from the elongation (machine compliance correction).

**Post-necking extension.** Beyond UTS the curve is extended with a Swift–Voce blend, α·Swift + (1−α)·Voce. If the
reduction of area **Z** is known, α is set from the Bridgman-corrected fracture point (neck shape from Le Roy); otherwise
α = 0.5, adjustable with a slider.

**Mesh convergence.** Each case is solved on a coarse mesh, then refined until the main output (K<sub>t</sub>, F<sub>max</sub> or peak force)
changes by less than 2 %, with at most four meshes. The tensile templates also track the largest von Mises stress and
plastic strain at peak force, which settle later than the force. If one of them still changes by more than 2 %, the app
says so and offers further refinement, up to a sixth mesh, with a time estimate. Earlier results are kept. With three or
more meshes the value for an infinitely fine mesh is estimated by Richardson extrapolation.

**Inverse calibration.** The curve up to necking comes from the test and is not changed. One parameter tilts the
post-necking extension of the Material step up or down; a bounded search solves the specimen for each trial (at most 40)
until the parameter is located. The fit is accepted when the mean difference is below 2 %. The original extension is
solved first, and a curve that is worse than it is never offered. It needs a test with data after the force peak and
takes about 10–20 minutes for round specimens and 1–2 hours for flat ones.

**Crack initiation.** ε<sub>f</sub> is either read from a solve pulled to the fracture elongation of the test, or entered by hand.

## Limitations

SimLink runs on Windows only.

### Limits of the Material step

- The measured true stress–strain curve is valid up to necking (UTS). Everything after it is a Swift–Voce estimate;
  the inverse calibration in the Simulation step can correct it for a given test.
- The Bridgman correction was developed for round bars; for flat specimens it is approximate.
- E from crosshead data is usually too low. The app warns when E is outside 40–450 GPa.
- Poisson's ratio cannot be found from these data and is entered by hand (default 0.30, must be below 0.5).
- Brittle materials that break before 0.2 % plastic strain get E, UTS and elongation only, no plasticity table. The
  tensile and notched simulations need that table.
- At least 20 data points are needed.
- No rate- or temperature-dependent model such as Johnson–Cook; that needs other tests.

### Limits of the Simulation step

- Of a STEP part, the diameter of round holes and shafts, the radius of roundings between two flat faces, the place of a
  flat face whose neighbors are perpendicular to it, and straight sharp edges can be changed. Free-form faces, conical holes,
  chamfers and assemblies cannot; the app says so when such a face is tapped.
- Your own part is solved with small displacements: no moments or vibration. Buckling is a linear estimate for a perfect
  part; a real one buckles somewhat earlier. It is not looked for in assemblies with separable joints, beyond yield, in *Try
  it live* or in *1000 parts*.
- In an assembly, parts are joined only where their faces touch exactly; a gap in the CAD file leaves them apart. The
  tightening force of bolts is not included. With glued joints the bolts of a real assembly are stressed far more than
  shown. Separable joints start without a gap and use a friction coefficient of 0.15.
- A sideways force on a round hole acts as a pin without clearance does: it presses on the half that the pin leans on. If the
  pin is thinner than the hole, enter the difference as *Pin clearance* (up to 15 % of the hole): it then leans on a
  narrow strip, and the stress there can be several times higher. *Try it live*, *Broken part detective* and *1000 parts* do not work with it.
  Runs saved before this was added keep the load they were solved with, spread evenly round the hole.
- The faces that hold your own part cannot move at all, so the stress at their edges is usually higher than in reality.
- Beyond yield, the load margin of your own part ends where the part gives way or where the plastic strain passes 5 %
  away from the fixed faces. The search stops at 4 times the load; past that, only "more than 4 times" is shown. It is not available for a range: solve the chosen size on its own. Repeated loading and tearing are not calculated.
- Only crack initiation is estimated. Crack growth and the force drop at fracture are not modelled.
- One solve at a time.
- The Helper needs the internet and a ChatGPT or Claude account, and its explanations can be wrong. It cannot draw a new
  shape for the part; it only proposes changes that *Part doctor* can make.
- The mesh is refined automatically for the main output only; local values may need manual refinement.
- The inverse calibration has been tried on two real flat specimens of one alloy, and one of them did not reach the
  acceptance limit.

## Development

Calculations of the Material step (a Python package of its own):

```
pipeline.py     entry point: analyze() runs the whole analysis
io.py           reads test files; units.py, meta.py, loops.py and dropout.py handle machine exports
elastic.py      E, 0.2 % offset yield, upper and lower yield
tensile.py      UTS, elongations, true stress–strain
hardening.py    Hollomon, Ludwik, Swift and Voce fits
extrapolate.py  post-necking extension
average.py      mean of repeated tests
ansys_export.py Workbench table and APDL commands
```

The rest of the project:

```
simlink/          calculations and ANSYS models of the Simulation step
  session.py      finds and starts ANSYS
  runner.py       solves the cases, mesh convergence, reference check, writes the run folder
  outputs.py      meaning and unit of every result column
  symbols.py      how result and size names are written on screen
  meshstats.py    change between meshes, Richardson extrapolation, time estimate
  calibrate.py    inverse calibration of the post-necking curve
  fracture.py     crack initiation
  compare.py      reads notched test curves
  specimen.py     fills model dimensions from the test specimen
  sweep.py        parameter grid (up to two parameters)
  references.py   hand calculations
  materials.py    takes the material over from the Material step
  history.py      reopens earlier runs
  pictures.py     contour plots (PyVista)
  scene3d.py      3D result for the browser (case_XXX_scene.json)
  report.py       PDF/Word report
  i18n.py         English texts from i18n/en.json
  cleanup.py      closes leftover ANSYS processes
  templates/      plate.py, tensile.py, flat.py, notched.py
  part/           your own part: STEP file and mesh (Gmsh), loads, ANSYS model, verdict
webapi/           FastAPI server and background jobs (fake.py: ANSYS stand-in for tests)
  material/       server part of the Material step, under /api/mat
  helper.py       Helper: question and answer (its rules: helper_rules.md; accounts: chatgpt.py and claude_code.py)
web/              Svelte 5 interface (src/material: Material step; src/part: your own part; src/helper: Helper); dist/ is the built version
i18n/en.json      English for every Turkish text of the app
samples/          synthetic steel curve behind "Try with sample data"
validation/       data and scripts behind the validation section
launcher.pyw      desktop window
```

The calculations of both steps do not depend on the interface.

Tests (no ANSYS needed; the ANSYS tests are skipped). Build the interface before the end-to-end test; it uses Edge:

```powershell
.venv\Scripts\pytest -q
npm --prefix web install
npm --prefix web test
npm --prefix web run build
npm --prefix web run e2e
```

The workflow in `.github/workflows/test.yml` is set up to run these tests on GitHub at every push (those that draw 3D
pictures are skipped there).

Tests against a real ANSYS:

```powershell
$env:SIMLINK_MAPDL = "1"; .venv\Scripts\pytest -m mapdl
```

Development server with the ANSYS stand-in (two terminals):

```powershell
$env:SIMLINK_FAKE_MAPDL = "1"; .venv\Scripts\python -m uvicorn webapi.main:app --port 8651
npm --prefix web run dev
```

After a change in `web/`, run `npm --prefix web run build` and commit `web/dist/`, so that users do not need Node.js.
Design notes in `docs/` are in Turkish.

### Documentation

This page exists in English (`README.md`, the default) and Turkish (`README.tr.md`). Change both in the same commit.
`tests/test_readme.py` fails when their sections, tables, numbers, commands or pictures no longer match, or when a link
or picture is missing. Pictures with text come in pairs: `name.png` (English) and `name.tr.png` (Turkish).

### Languages

Every text of the interface, the messages, the Excel summary, the reports and the plots is in one file, `i18n/en.json`:
the Turkish text is the key, the English text is the value. To add a text, write it in Turkish in the code (`t('…')` in
the interface, plain text in the server's messages) and add its English line to that file. The tests fail and name the
text if a translation is missing. Values inside a sentence are written as `{name}`. Translation happens only when a text
is shown, so calculations, units, run files and file reading do not depend on the language.
