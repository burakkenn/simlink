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

## What this does not show

These are checks of the calculation (verification). Nothing here was broken in a laboratory: a real fracture can start at a
flaw or by fatigue, and that is outside of what the tools calculate.
