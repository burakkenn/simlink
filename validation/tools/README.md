# The four tools above a solved part, checked in real ANSYS

*Try it live*, *Broken part detective*, *Part doctor* and *1000 parts* say things about loads, shapes and parts that were
not solved one by one. Here those answers are compared with separate ANSYS solves of the same question.

The limits below were written and committed **before** the first solve. They are not changed afterwards; a check that
misses its limit is reported as missed. Random numbers start from the seed 20261225.

## Parts

| Name | Part | Fixed | Loaded |
|---|---|---|---|
| `bracket` | L bracket, rounded corner, three holes | its back | the hole in its foot |
| `bolts` | the same bracket | its two bolt holes | the hole in its foot |
| `corner` | L corner with a 3 mm rounding | its back | the end of its foot |
| `rod` | connecting rod with rounded transitions | the large eye | the small eye |
| `plate` | 200 × 50 × 5 mm plate with a 10 mm hole | one end | the other end |
| `clamp` | C-shaped clamp with rounded inner corners | the lower jaw's end | the upper jaw's end |

"Another mesh" is a uniformly fine mesh with its own element size. It does not know where the app refined its mesh.

## Limits

**Try it live** — 40 random directions for every part

| | Check | Limit |
|---|---|---|
| L1 | Highest stress and largest displacement against a direct solve of that direction on the same mesh | every case within 0.1 % |
| L2 | Stress at every point of the surface, same mesh | every point within 0.5 % of the highest stress |
| L3 | Highest stress against another mesh | median within 2 %, 95 of 100 within 5 % |
| L4 | Largest displacement against another mesh | 95 of 100 within 1 % |
| L5 | The worst direction against 200 000 directions tried one by one | within 0.1 % |
| L6 | Another material (steel to aluminium, ν 0.30 to 0.33; the app changes E only) against a solve with that material | stress and displacement within 2 % |

**Broken part detective** — a hidden random load is solved on another mesh; the place with the largest pull (first
principal stress) away from the fixed face is marked, as someone would tap on a crack. The detective gets the place only.

| | Check | Limit |
|---|---|---|
| D1 | The hidden direction itself explains the place (match of at least 0.9) | 95 of 100 cases |
| D2 | The first answer is within 45° of the hidden direction | 50 of 100 cases |
| D3 | One of the up to three answers is within 45° | 75 of 100 cases |
| D4 | The same with the tap 2 % of the part's diagonal off | D3 falls by at most 10 points |

Three random directions far from each other would be right in about 40 of 100 cases, so that is measured too. Many loads
break a part at the same place; how often the place cannot tell the direction is counted as well.

**1000 parts** — `bracket`, `corner`, `rod`, 30 random parts each, all sizes changed at once, half of them spread as wide
as the app allows and half of them half as wide; every one solved on its own

| | Check | Limit |
|---|---|---|
| M1 | Highest stress from the app's product of single effects against the solve | median within 1.5 %, 95 of 100 within 4 % |
| M2 | Share of parts that yield, with the app's spread of strength and load, at 1, 10 and 50 % | within 3 points |

**Part doctor** — `bracket`, `bolts`, `corner`; everything it tried is solved again on another mesh

| | Check | Limit |
|---|---|---|
| P1 | Stress after against before, as the doctor says and as solved again | 95 of 100 within 5 % |
| P2 | A change of more than 5 % has the right sign | all |
| P3 | Volume against the volume of the mesh | all within 0.5 % |
| P4 | Fixed and loaded faces are where they were, and as large | all |

## Results

Solved on 25 December 2026 with ANSYS 2026 R1. Every check is in [results.csv](results.csv), every single case in
[cases.csv](cases.csv).

| | Result | Limit | |
|---|---|---|---|
| L1 | 0.00001 % | 0.1 % | passed |
| L2 | 0.05 % of the highest stress | 0.5 % | passed |
| L3 | median 0.59 %, 95 of 100 within 3.4 % | 2 %, 5 % | passed |
| L4 | 95 of 100 within 0.14 % | 1 % | passed |
| L5 | 0.0005 % | 0.1 % | passed |
| L6 | stress 1.4 %, displacement 1.9 % | 2 % | passed |
| D1 | 68 of 100 | 95 | **missed** |
| D2 | 51 of 100 | 50 | passed |
| D3 | 83 of 100 | 75 | passed |
| D4 | 3 points | 10 points | passed |
| M1 | median 0.44 %, 95 of 100 within 1.4 % | 1.5 %, 4 % | passed |
| M2 | 2.5 points | 3 points | passed |
| P1 | 95 of 100 within 2.0 % | 5 % | passed |
| P2 | 25 of 25 | all | passed |
| P3 | 0.00002 % | 0.5 % | passed |
| P4 | centre moved by up to 4.2 mm, size changed by up to 56 % | none | **missed** |

### D1: what was wrong, and the correction

The detective ranked directions by von Mises stress, which is as high where the material is pressed as where it is
pulled. When a load closes a rounded corner, the crack opens on the pulled face opposite of it, while the pressed corner has
the higher von Mises stress. For such a place it named an unrelated direction and called it a perfect fit. It now
compares the largest pull (first principal stress) away from the fixed faces.

The corrected detective was committed first and then given 240 **new** random loads (`run.py fresh`, seed 20261226) that
played no part in the correction. Old and corrected on the same new loads:

| | Before | Corrected | Limit |
|---|---|---|---|
| D1 | 70 of 100 | 100 of 100 | 95 |
| D2 | 60 of 100 | 65 of 100 | 50 |
| D3 | 90 of 100 | 95 of 100 | 75 |

D3 for every part (40 loads each), before and corrected: `corner` 62 and 98, `bracket` 92 and 100, `bolts` 100 and 100,
`clamp` 100 and 100, `rod` 95 and 90, `plate` 88 and 80.

On 29 December a review found that a tap on a thin wall could be read from the opposite face, because the nearest point of
the mesh can lie there. The detective now goes by the triangle that was tapped. The same 240 solves and marks, asked again:
D1 100, D2 68 and D3 96 of 100; `plate` 35 to 55 for D2 and 80 to 90 for D3, the other five parts as before. These loads
are no longer new to the detective, but the correction was made without looking at them. `results.csv` holds these numbers.

How to read this:

- The place is marked where the pull is largest, and the corrected detective looks for the same quantity. D1 is therefore
  nearly given; it shows that the mesh does not matter, not that real cracks follow the rule.
- The gain in D2 and D3 is moderate, and `rod` and `plate` got slightly worse. A 40-case count moves by a few cases by chance.
- Marked at the place that yields first instead, old and corrected do alike: D3 is 98 and 97 of 100, a direction and its
  opposite counted as one.
- Answers far from each other hit by chance: 15 of 100 for the first and about 40 of 100 for any of them.
- Many loads break a part at the same place. In most cases more than 15 % of all directions explain it, so the place alone does
  not name one direction. In 48 of 100 cases the part is pulled hardest beside the fixed face.

### P4: a badly chosen check

When a wall gets thicker, a fixed face on it gets wider and its centre moves. That is the change that was asked for, not a mistake,
so the check as written could not pass. What matters is that such a face stays in its plane and a hole on its axis with its
diameter. That was measured afterwards as **P5** (`run.py faces`): 25 changes, at most 0.0001 mm.

### Other changes to the plan

- `rod` has no size that *1000 parts* can vary, so `clamp` took its place there: 90 random parts in all.

## Again, with a pin in the hole

After these solves the load on a hole was changed: a sideways force now presses on the half that a pin leans on
([../random/README.md](../random/README.md)). `bracket`, `bolts` and `rod` are loaded through a hole, so they were solved again with the same directions,
into a folder of their own (`SL_RAW`): [results_pin.csv](results_pin.csv), [cases_pin.csv](cases_pin.csv).

| | Result | Limit | |
|---|---|---|---|
| L1 | stress 0.33 %, displacement 0.001 % | 0.1 % | **missed** |
| L2 | 2.1 % of the highest stress | 0.5 % | **missed** |
| L3 | median 0.75 %, 95 of 100 within 3.2 % | 2 %, 5 % | passed |
| L4 | 95 of 100 within 0.08 % | 1 % | passed |
| L5 | 0.0007 % | 0.1 % | passed |
| L6 | stress 1.4 %, displacement 1.0 % | 2 % | passed |
| D1, D2, D3 on the new directions | 100, 68 and 97 of 100 | 95, 50, 75 | passed |
| M1 (`bracket`) | median 0.44 %, 95 of 100 within 1.6 % | 1.5 %, 4 % | passed |
| M2 (`bracket`) | 0.9 points | 3 points | passed |
| P1, P2 (`bracket`, `bolts`) | 95 of 100 within 2.1 %; 16 of 16 | 5 %; all | passed |
| P3 | 0.00002 % | 0.5 % | passed |
| P4 | as before: badly chosen, see above | none | **missed** |

L1 and L2 were set for a load that is an exact sum of three. The pressure of a pin is not; it is cut off after eight
loads. What is lost is at the edge of the contact, on the wall of the hole, and hardly changes the highest stress.

## Run it again

```powershell
.venv\Scripts\python validation\tools\run.py live
.venv\Scripts\python validation\tools\run.py many
.venv\Scripts\python validation\tools\run.py doctor
.venv\Scripts\python validation\tools\run.py fresh
.venv\Scripts\python validation\tools\run.py faces
.venv\Scripts\python validation\tools\report.py
```

The first four need ANSYS and Node. `live` has to be finished before `fresh`. `run.py again before 948c2a8~1` and
`run.py again after` ask the old and the present detective about the saved solves.

## What this does not show

These are checks of the calculation (verification). Nothing here was broken in a laboratory: a real fracture can start at a
flaw or by fatigue, and that is outside of what the tools calculate.
