# Validation data

Data behind the validation section of the [main README](../README.md).

**Material step** (no ANSYS): [material/](material/README.md) compares its results with handbook values,
[material/robust/](material/robust/README.md) with values reported by laboratories.

**Simulation step:** the folders below hold the results of real ANSYS 2026 R1 solves.

| Folder | Content | Solved |
|---|---|---|
| `al6061/` | Inverse calibration on two flat Al 6061-T651 specimens | 2026-12-09 and 2026-12-10; curves solved again 2026-12-13 |
| `plate/` | Plate with a hole, five hole diameters, against the exact series solution and Heywood | 2026-12-25 |
| `ap50/` | Notched AP50 steel, three notch radii: simulated curves and peak forces | 2026-12-13 |
| `recovery/` | Inverse calibration on simulated tests with a known answer | 2026-12-07 |
| `part/` | Your own part: 28 problems with a known answer (beam, tube under pressure, plate with a hole, twisted bar, disc, assemblies, yield, buckling). 26 stay within the limits; the tube is 1.05 % low on its outside (limit 1 %) and the inner hole 3.9 % high (limit 2 %) | 2026-12-26 |
| [`tools/`](tools/README.md) | *Try it live*, *Broken part detective*, *Part doctor* and *1000 parts* against separate solves | 2026-12-25 |
| [`random/`](random/README.md) | Your own part: 36 random parts against much finer meshes, exact solutions, sharp corners, a pin in a hole with and without play, pressure and weight, yielding, two metals; 71 parts and assemblies made to mislead the app, turned loads, changed sizes, round parts; the Material step on made-up tests with known answers | 2026-12-25 and 2026-12-26 |

**`al6061/`**

- `*_trials.csv`: every trial of the search. Trial 0 is the curve of the Material step, before calibration.
  `tail_knob_w` is the calibration parameter (0.4 leaves the curve unchanged).
- `*_test.csv`: measured engineering curve as read by the Material step.
- `*_before.csv`, `*_after.csv`: simulated engineering curves.
- The search did not save the simulated curves, so the first and the best setting were solved again with
  `rerun_al6061.py`. The errors are the same as in the search.

The measured curves come from: *Stress-strain data for aluminum 6061-T651 from 9 lots at 6 temperatures under uniaxial
and plain strain tension*, Mendeley Data, v2, [doi 10.17632/rd6jm9tyb6.2](https://doi.org/10.17632/rd6jm9tyb6.2),
CC BY 4.0. Changes: two specimens selected, data after fracture removed, columns renamed. The same dataset is used in
[material/](material/README.md).

**`ap50/`**: the test curves and their source are in [docs/veri/AP50](../docs/veri/AP50/README.md). `eps_f` is the
largest plastic strain in the model at the fracture elongation of that notch's own tests.

**`recovery/`**: a tensile test was simulated in ANSYS with a known parameter, and the search was run on that curve as if
it were a measurement (round specimen). `tail_stress_diff_pct` is the mean stress difference between the known and the
recovered hardening curve after necking.

**`part/`**: `results.csv` has one row for every value that was compared, with the date, the ANSYS version and the commit.
Solve them again with `.venv\Scripts\python validation\part_check.py` (all of them, or the names of some).

Draw the figures of the Simulation step again (no ANSYS needed):

```powershell
.venv\Scripts\python validation\plot.py
```
