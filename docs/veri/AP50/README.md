# AP50 steel: notched tensile test data

**Source:** A. M. Kanvinde, G. G. Deierlein, *Micromechanical Simulation of Earthquake-Induced Fracture in Steel
Structures*, Blume Center Technical Report 145, Stanford University (2004). Appendix A (hardening table), Table 4.2,
Figures 4.1, 4.5 and 4.9.

## Files

| File | Content | Where it goes in SimLink |
|---|---|---|
| `AP50_malzeme.csv` | Hardening table (plastic strain, true stress in MPa) | Material step → **Load Workbench table** (Workbench tablosu yükle), E = **200** GPa, ν = **0.3** |
| `AP50_r1.52_test1.csv`, `_test2.csv` | r = 1.52 mm (0.06") notch, two tests | Simulation step → Notched tensile specimen → Comparison test (Karşılaştırma testi) |
| `AP50_r3.18_test1.csv`, `_test2.csv` | r = 3.18 mm (0.125") notch, two tests | Comparison test |
| `AP50_r6.35_test1.csv`, `_test2.csv` | r = 6.35 mm (0.25") notch, two tests | Comparison test |
| `olustur.py` | The values read from the figures and the unit conversion; writes the CSV files | – |

Curve columns: `uzama_mm` (elongation over the gauge length, mm) and `kuvvet_N` (force, N).

## Specimen (only r changes)

- Outer diameter D = 12.7 mm (0.5"), notch root diameter d = 6.35 mm (0.25")
- Extensometer gauge length 25.4 mm (1"), across the notch
- Reduced section length 76.2 mm (3"), grip diameter 25.4 mm (1")
- The fillet radius is not in the report; SimLink's default of 6.35 mm is used.
- r = 1.52 mm is smaller than the notch depth (3.18 mm), so a U-shaped notch was assumed.

## Notes

- The curves were **read by eye from the figures**: about 2 % reading error. The two tests of one notch differ in peak
  force by 0.3 % (r = 1.52), 6 % (r = 3.18) and 11 % (r = 6.35).
- The ABAQUS curves of the report are left out on purpose: SimLink treats every loaded curve as a test.
- A short vertical dashed line in Figure 4.9 (a), from 5.5 to 4.0 kips at 0.026", belongs to no curve and was ignored.
- Units: 1 ksi = 6.89476 MPa, 1" = 25.4 mm, 1 kip = 4448.22 N. E = 29000 ksi ≈ 200 GPa.
- The steep drop at the end of the curves is fracture, which is not modelled in ANSYS.
