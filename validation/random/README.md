# Second round: exact solutions, random parts, and where the app could be fooled

The limits below were written and committed **before** the first solve of this round. They are not changed afterwards; a
check that misses its limit is reported as missed. Seed 20261227.

## Exact solutions (`validation/part_check.py`)

Only problems with an exact solution, or the same problem posed in another way. Fitted chart formulas are left out: some of
them are off by more than the app is.

| Name | Problem | Limit |
|---|---|---|
| `cavity` | A ball-shaped hole of 10 mm inside a 100 mm block under tension (Goodier): the highest stress **as the page shows it** | 2 % |
| `twist` | A round bar twisted by two opposite forces: stress halfway, turn of the cross arm | 1 %, 2 % |
| `disc` | A thin disc held at its rim under pressure (Kirchhoff, with the shear part of the deflection): stress and deflection in the middle | 3 %, 3 % |
| `arch` | A quarter of a thick ring bent by a force at its end (Timoshenko and Goodier): stress at the inner edge at 40° to 60° | 2 % |
| `turned` | The bracket turned in space, ten times as large with a hundred times the load, and saved in inches: highest stress and displacement as before | 2 %, 0.2 % |
| `cut` | The rounded corner cut into two glued pieces against the whole one | 2 %, 0.2 % |
| `leaves` | Two loose leaves on top of each other, bent together: each carries half | 3 % |
| `hardens` | A bar pulled beyond yield with a measured-like curve: strain under load and what stays after it | 1 % |
| `net` | A plate with a hole pulled until it gives way: yield stress times net section | 3 % |
| `burst` | The thick tube under inner pressure until it gives way: between 1 and 2/√3 times σ<sub>y</sub> ln(b/a) | within, ± 2 % |

The plate template is compared with a boundary collocation solution of the same plate instead of Heywood's fit
(`howland.py`): five holes, 0.5 % each.

## Random parts

Six kinds of parts (plate with two holes, bracket, stepped shaft, clamp, lug, tee) with random sizes, six of each, one random
direction of the load each. The app solves them as for a user. The reference is a mesh that is much finer everywhere and
twice as fine again at its own highest place.

| | Check | Limit |
|---|---|---|
| R1 | Highest stress when the app says that it settled | median within 2 %, 95 of 100 within 5 % |
| R2 | Highest stress too **low** by more than 10 % although it "settled" | never |
| R3 | Largest displacement | all within 1 % |

## A sharp corner that is not the highest place

The app makes its mesh finer around the highest stress only. A plate with a hole also gets a sharp step elsewhere, six step
heights. The stress in a sharp inner corner has no real value: it grows with every finer mesh.

| | Check | Limit |
|---|---|---|
| S1 | The result says something about the sharp corner | 6 of 6 |

## Material step, known answers (`known.py`)

300 made-up tensile tests (Ramberg–Osgood and Voce curves, E 70 to 210 GPa) with noise in strain and stress, a slack start
and 60 to 1500 points. What was put in is known exactly.

| | Check | Limit |
|---|---|---|
| K1 | E | median within 1 %, 95 of 100 within 5 % |
| K2 | R<sub>p0.2</sub> | median within 0.5 %, 95 of 100 within 2 % |
| K3 | UTS | 95 of 100 within 1 % |
| K4 | True stress of the ANSYS table, from 1 % strain to uniform elongation | 95 of 100 within 1.5 % |

## Assumptions, measured without a limit

- A force on a hole is spread evenly over the whole hole; a pin presses on one half. How much does that change?
- A slender part that is pressed can buckle. The app does not check that. At which share of the yield load does it happen?
