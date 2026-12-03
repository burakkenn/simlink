"""Hand-calculation references each template is checked against."""
from __future__ import annotations


def kt_net_heywood(d: float, W: float) -> float:
    """Net-section stress concentration factor of a central hole in a finite-width
    plate under uniaxial tension: Kt = 2 + (1 - d/W)**3 (Heywood, tabulated in
    Peterson's Stress Concentration Factors). Kt = sigma_max / (F / ((W - d) t))."""
    if not 0.0 < d < W:
        raise ValueError("Delik çapı 0'dan büyük ve plaka genişliğinden küçük olmalı.")
    return 2.0 + (1.0 - d / W) ** 3


def elastic_force(E: float, A0: float, dL: float, L0: float) -> float:
    """Force of a bar in the linear-elastic range: F = E * A0 * dL / L0."""
    return E * A0 * dL / L0
