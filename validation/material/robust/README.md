# Material step: comparison with laboratory values (real machine files)

Purpose: check that the Material step reads real test files correctly, not only clean examples: extensometer removed
before fracture, kN and %, unit rows, German headers and so on.

## Sources (all CC BY 4.0)

| Data | Source | Laboratory values |
|---|---|---|
| S355 steel, Zx2/Zx3/Zx4 (kN, extensometer in %, crosshead) | [Zenodo 6778336](https://doi.org/10.5281/zenodo.6778336) | E, ReH, Rm |
| KupferDigital cast copper alloys, 20 `.lis` files (German, unit row) | [Zenodo 10820299](https://doi.org/10.5281/zenodo.10820299) | E, Rp0.2, Rm, A, Z |
| Eurofer97, 25 °C and 300 °C | [Zenodo 21239964](https://doi.org/10.5281/zenodo.21239964) | – |
| Copper with unloading–reloading loops | [Zenodo 17486793](https://doi.org/10.5281/zenodo.17486793) | – |
| Polymer, several specimens in one file | [Zenodo 11393042](https://doi.org/10.5281/zenodo.11393042) | Rm, E |

## Results ([results.csv](results.csv))

Rows whose name ends in `+devam` ("continued"): extensometer data continued with the crosshead column.

| Quantity | Cases | Median \|difference\| | Largest \|difference\| |
|---|---|---|---|
| UTS (Rm) | 23 | 0.04 % | 0.2 % |
| Rp0.2 | 20 | 0.2 % | 11.4 % (Cu B_02: laboratory 352 MPa, SimLink 392 MPa, caused by the E difference) |
| E | 23 | 0.6 % | 18 % (Cu B_01/B_02: 86 GPa against 104–106 GPa) |

`plot_errors.py` recomputes these numbers from `results.csv` and draws the chart in the main README.

**Other runs in the file.** `kN+ext%` (extensometer only): the curve ends before the force peak, so UTS is 6–48 % too
low. `kN+crosshead` (crosshead only): E is about 7 GPa because the machine stretches too. The app warns in both cases.

**Copper with 9 unloading loops.** First result: E 1.6 GPa and wrongly "brittle". After the loops were separated and E
was taken from the unloading slopes: E 111 GPa, Rp0.2 22 MPa, UTS 170 MPa. This is plausible for annealed copper; the
dataset has no laboratory value.

**Polymer (Shimadzu, 5 specimens in one file below size and result tables).** Could not be read at first; now read as 5
specimens with the same UTS as in the file (39.8–40.1 MPa). E is higher than the laboratory value (3.1–8.2 against
1.1–2.1 GPa): for polymers E has to be taken between 0.05 and 0.25 % strain (ISO 527). The Material step is made for metals,
so this is out of scope.

**Headers and column guesses.** The three header rows of Eurofer ("Eng. Stress" + "MPa" + "25C") become
"Eng. Stress 25C (MPa)"; the copper unit row "segments; mm/mm; MPa" is recognized; in the German `.lis` files Dehnung,
Spannung and Weg are selected automatically.

**E range.** The fitting window is placed relative to the estimated Rp0.2 (start at 10–40 % of it, width 30 %), as in
ISO 6892-1 Annex G. An error in the estimate, which included the fracture drop, was fixed at the same time. The median E
error went from 2.9 % to 0.6 %. The rule was chosen using all sets with a known E (copper 20, S355 3, QP1000 3,
Al 6061 18 with the handbook value as reference), so the copper and S355 results are not a blind test.

**Known weak points.** For Cu B_01/B_02 the laboratory seems to have taken E from lower on the curve (about 2–10 % of
Rp); SimLink finds 86 GPa. With the laboratory E entered, Rp0.2 is 334 and 351 MPa (laboratory 334 and 352). In the
Eurofer data the strain does not increase over the first ~170 MPa, so E (115 and 31 GPa) is not reliable.

## Running it again

The raw files go into `validation/material/raw/robust/` (not in the repository). From the repository root:

```powershell
$env:PYTHONUTF8 = "1"; .venv\Scripts\python validation\material\robust\run_robust.py
```
