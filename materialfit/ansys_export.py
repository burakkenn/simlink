"""ANSYS output: Workbench multilinear isotropic hardening table and APDL commands."""
from __future__ import annotations

import numpy as np
import pandas as pd

COLS = ["Plastic Strain [-]", "Stress [MPa]"]


def multilinear_table(eps_p, sigma, max_points: int = 25, extra=None) -> pd.DataFrame:
    """Resample to <= max_points, denser near yield; strictly increasing (ANSYS requires it).

    extra: optional (eps, sigma) of the past-UTS extension, appended as "tahmin" rows. The first row is
    the yield anchor (Rp0.2 or ReL at zero plastic strain), the others come from the test.
    The "Kaynak" column is for display only; CSV/APDL use the first two columns.
    """
    e, s = np.asarray(eps_p, float), np.asarray(sigma, float)
    pos = e[e > 0]
    if len(pos) == 0:
        rows = [(0.0, float(s[0]), "akma başlangıcı")]
    else:
        if len(pos) <= max_points - 1:
            targets = pos
        else:
            targets = np.geomspace(pos[0], pos[-1], max_points - 1)
        rows = [(0.0, float(s[0]), "akma başlangıcı")] + [(float(t), float(np.interp(t, e, s)), "deneyden")
                                                  for t in targets]
    if extra is not None:
        rows += [(float(a), float(b), "tahmin") for a, b in zip(*extra)]
    clean = [rows[0]]
    for r in rows[1:]:
        # relative margin so rows stay strictly increasing after %.6g formatting
        if r[0] > clean[-1][0] * (1 + 1e-4) and r[1] > clean[-1][1] * (1 + 1e-4):
            clean.append(r)
    return pd.DataFrame(clean, columns=COLS + ["Kaynak"])


def workbench_csv(table: pd.DataFrame) -> str:
    return table[COLS].to_csv(index=False, sep=",", decimal=".", float_format="%.6g", lineterminator="\n")


def apdl_snippet(E: float, nu: float, table: pd.DataFrame, mat_id: int = 1) -> str:
    lines = [
        "! Units: N, mm, MPa",
        f"MP,EX,{mat_id},{E:.6g}",
        f"MP,PRXY,{mat_id},{nu:.15g}",
    ]
    if len(table) == 0:  # brittle: elastic only
        return "\n".join(lines)
    lines.append(f"TB,PLAS,{mat_id},1,{len(table)},MISO")
    lines += [f"TBPT,DEFI,{ep:.6g},{sg:.6g}" for ep, sg in table[COLS].itertuples(index=False)]
    return "\n".join(lines)
