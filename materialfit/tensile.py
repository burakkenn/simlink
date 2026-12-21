"""UTS, elongations and true stress-strain conversion."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from materialfit.elastic import ElasticResult


@dataclass
class TensileProps:
    uts: float
    uniform_elongation: float
    fracture_elongation: float
    idx_uts: int


def _plastic(strain, stress, E, intercept):
    """Plastic strain = total strain minus elastic strain of the fitted line.

    The intercept removes any toe (grip slack) offset from the strain origin.
    """
    return strain - (stress - intercept) / E


FRACTURE_DROP = 0.03  # a single step falling more than 3 % of UTS starts the fracture event


def fracture_index(stress, idx_uts: int) -> int:
    """Index of the last point before the fracture drop.

    Machines often sample the fracture itself over several points (load collapsing while
    the crosshead still moves); those points are not part of the material response.
    Necking drops far more gradually than 3 % of UTS per step. Falls back to the last point.
    """
    s = np.asarray(stress, float)
    d = np.diff(s[idx_uts:])
    big = np.nonzero(-d > FRACTURE_DROP * float(s[idx_uts]))[0]
    return idx_uts + int(big[0]) if len(big) else len(s) - 1


PEAK_DROP = 0.02  # the load must fall this far below its peak before the peak counts as passed


def open_ended(stress, idx_uts: int, end: str) -> bool:
    """True when the record stops before the load clearly falls: UTS and fracture are then unconfirmed.

    A record cut where the extensometer stopped has its own warning already.
    """
    s = np.asarray(stress, float)
    return bool(end == "open" and fracture_index(s, idx_uts) == len(s) - 1 and s[idx_uts:].min() >= (1 - PEAK_DROP) * s[idx_uts])


def tensile_props(strain, stress, elastic: ElasticResult) -> TensileProps:
    strain, stress = np.asarray(strain, float), np.asarray(stress, float)
    i = int(np.argmax(stress))
    f = fracture_index(stress, i)
    E, b = elastic.E, elastic.intercept
    return TensileProps(
        uts=float(stress[i]),
        uniform_elongation=float(_plastic(strain[i], stress[i], E, b)),
        fracture_elongation=float(_plastic(strain[f], stress[f], E, b)),
        idx_uts=i,
    )


def true_curve(strain, stress, idx_uts: int, eps0: float = 0.0):
    """True strain/stress up to UTS. eps0 = toe offset (where the elastic line hits zero
    stress), removed first so grip slack does not inflate true values."""
    strain = np.asarray(strain, float)[: idx_uts + 1] - eps0
    stress = np.asarray(stress, float)[: idx_uts + 1]
    return np.log1p(strain), stress * (1.0 + strain)


def plastic_true(true_strain, true_stress, E: float, rp02: float, intercept: float = 0.0,
                 luders: tuple[float, float] | None = None):
    """Points beyond yield as (true plastic strain, true stress), starting at (0, rp02).

    luders = (lower_yield, plateau_end_engineering_strain): the table then starts at
    (0, lower yield) and skips the upper-yield spike and the plateau, so the plateau
    becomes a near-flat first segment instead of being overstated.
    Non-increasing plastic strains (noise) are dropped so the table is monotonic.
    """
    ts, tt = np.asarray(true_strain, float), np.asarray(true_stress, float)
    ep = ts - (tt - intercept) / E
    start = float(rp02)
    m = (tt >= rp02) & (ep > 0)
    out_e, out_s = [0.0], [start]
    if luders is not None:
        low, end = float(luders[0]), float(luders[1])
        t_end, s_end = np.log1p(end), low * (1.0 + end)  # plateau end in true values
        out_e, out_s = [0.0, t_end - (s_end - intercept) / E], [low, s_end]
        m = (ts > t_end) & (tt > s_end) & (ep > out_e[-1])
    ep, sp = ep[m], tt[m]
    for e, s in zip(ep, sp):
        if e > out_e[-1]:
            out_e.append(float(e))
            out_s.append(float(s))
    return np.array(out_e), np.array(out_s)
