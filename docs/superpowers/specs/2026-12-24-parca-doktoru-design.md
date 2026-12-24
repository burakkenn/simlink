# Parça doktoru

Approved on 2026-12-24 with an interactive preview (before/after drawings asked for in a second round).

**What it does.** From a solved single part it tries small changes, solves each in ANSYS and says which one makes the
part stronger (Güçlendir) and which one makes it lighter while the safety factor stays above a limit (Hafiflet).

**Ways considered.** (1) Guess from the stress field without solving: quick, but the ranking could be wrong. (2) Topology
optimisation: free shapes that cannot be put back as sizes. (3) Solve a dozen real size changes: minutes, every number
is an ANSYS result. Chosen: 3.

**Changes tried** (`simlink/part/doctor.py`), never on a fixed or loaded face:
- inner roundings ×1.6; sharp inner edges get a rounding
- walls (two parallel faces close together) ±25 %
- length, width, height: shorter by about 12 %, also longer where it is short
- holes ×0.75, shafts ±15 %
- up to 6 that add and 5 that take away; then up to 3 pairs or triples of the ones that did best

Every one goes through the same mesh convergence as a normal solve. A change that does not fit is halved once, then left
out and counted. Durdur keeps what is already solved.

**Kept** in the run folder: `doktor.json` (the list), `doktor_NNN.json` (shape, added and removed solid, section with
sizes), `doktor_NNN_sahne.json` (colours). Reopened from Geçmiş.

**Screen.** Change view: grey part, added material green, removed red; old/new stress on the same scale and warp. The
open row has the old and new section side by side. "Uygula" puts the sizes on the part and opens Ölçüler; the file stays.

**Needs** one part, a yield stress and no size range. Improvement under 5 % is said to be none.
