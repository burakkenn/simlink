"""Çatlak başlangıcı: the crack starts where and when the largest plastic strain in the model reaches ε_f.

Testten bul reads ε_f off a solve pulled to the elongation at which the test broke; Elle gir pulls until ε_f is
reached and reports the elongation, the force and the place. One number for the whole specimen: it does not know
that a sharp notch breaks at a smaller strain (stress triaxiality)."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from simlink.calibrate import target_range

EPS_MIN, EPS_MAX = 0.01, 3.0


@dataclass
class Fracture:
    eps_f: float | None = None  # None: find it from the tests
    # where each test broke, in its own units: (engineering strain, stress) or (elongation mm, force N)
    tests: list[tuple[float, float]] = field(default_factory=list)

    @property
    def find(self) -> bool:
        return self.eps_f is None

    def to_json(self) -> dict:
        return {"mode": "test" if self.find else "manual", "eps_f": self.eps_f, "tests": [list(t) for t in self.tests]}


def smooth_test_point(material) -> tuple[float, float] | None:
    """Last point of the material's test before fracture; None if the test has no post-peak part."""
    r = target_range(material)
    return None if r is None else (float(r[0][-1]), float(r[1][-1]))


def notched_test_points(tests, keep: float) -> list[tuple[float, float]]:
    """Per test the last point that still carries `keep` of the peak force."""
    out = []
    for t in tests or []:
        pts = np.asarray(t["points"], float)
        if len(pts):
            x, y = pts[np.nonzero(pts[:, 1] >= keep * pts[:, 1].max())[0][-1]]
            out.append((float(x), float(y)))
    return out


def first_reach(curve, strains, eps_f: float):
    """(index, (ΔL, F)) where the largest strain first reaches eps_f, interpolated; None if it never does."""
    e = np.asarray(strains, float)
    hit = np.nonzero(e >= eps_f)[0]
    if not len(hit):
        return None
    i = int(hit[0])
    if i == 0:
        return 0, tuple(map(float, curve[0]))
    w = (eps_f - e[i - 1]) / (e[i] - e[i - 1])
    a, b = np.asarray(curve[i - 1], float), np.asarray(curve[i], float)
    return i, tuple(map(float, a + w * (b - a)))


def strain_at(curve, strains, dl: float) -> float | None:
    """Largest plastic strain at elongation dl; None past the end of the curve."""
    x = np.asarray(curve, float)[:, 0]
    if dl > x.max() * (1 + 1e-9):
        return None
    return float(np.interp(dl, np.maximum.accumulate(x), strains))
