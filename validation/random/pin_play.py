"""A pin with play in its hole: the closed solution of Persson against a real pin in contact.
python validation/random/pin_play.py [PART OF PARTS]   e.g. 0 3, 1 3, 2 3 at the same time, then without anything for the summary

Random flat lugs (plane stress), held at the far end. (1) a pin in contact, without friction; (2) the pressure of Persson's solution
for a pin with play in an endless plate; (3) p0 cos over one half, as for a tight pin. Highest von Mises of the lug."""
from __future__ import annotations

import csv
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]
import pin_contact as pc  # noqa: E402

SEED, N = 20261230, 24
KEYS = ("case", "width", "hole", "to_end", "play", "way_deg", "E", "E_pin", "force", "half_deg", "contact_MPa", "persson_MPa", "cos_MPa", "persson_off_pct", "cos_off_pct")

_g, _w = np.polynomial.legendre.leggauss(200)


def _log(b, t):
    r, q = np.sqrt(np.maximum(b * b - t * t, 0)), math.sqrt(b * b + 1)
    return np.log((q + r) / (q - r))


def play_of(half: float) -> float:
    """E ΔR t / F at which the pin leans on ± half, rad."""
    b = math.tan(half / 2)
    t = b * np.sin(_g * np.pi / 2)
    i9 = float(np.sum(_w * np.pi / 2 * b * np.cos(_g * np.pi / 2) * _log(b, t) / (1 + t * t)))
    return 2 / math.pi * (1 - b * b) / (b * b) - i9 / (math.pi ** 2 * b * b * (1 + b * b))


def half_of(play: float) -> float:
    lo, hi = math.radians(1), math.radians(84.8)
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if play_of(mid) > play else (lo, mid)
    return lo


def pressure(half: float, a) -> np.ndarray:
    """p R t / F at the angle a from the force's direction."""
    b, t = math.tan(half / 2), np.tan(np.asarray(a) / 2)
    in_ = np.abs(a) < half
    t = np.where(in_, t, 0)
    return np.where(in_, 2 * np.sqrt(np.maximum(b * b - t * t, 0)) / (math.pi * math.sqrt(b * b + 1) * (1 + t * t)) + _log(b, t) / (2 * math.pi * b * b * (1 + b * b)), 0)


def cases() -> list[tuple]:
    rng, out = np.random.default_rng(SEED), []
    for k in range(N):
        d = round(float(rng.uniform(8, 40)), 1)
        w, e = round(d * float(rng.uniform(1.7, 3.5)), 1), round(d * float(rng.uniform(0.9, 2)), 1)
        play = round(math.exp(rng.uniform(math.log(0.02), math.log(0.6))), 3)  # of the diameter, mm
        out.append((k, w, d, e, play, int(rng.choice([0, 45, 90, 135, 180])), int(rng.choice([210000, 70000])), 210000, round(d * float(rng.uniform(5, 60)), 0)))
    return out


def one(m, case) -> dict:
    k, w, d, e, play, deg, E, Ep, F = case
    way, half = math.radians(deg), half_of(2 / (1 / E + 1 / Ep) * play / 2 / F)
    pc.E, pc.F = E, F
    real = pc.contact(m, w, d, e, play / 2, way, Ep, free=True)
    pc.lug(m, w, d, e)
    persson = pc.spread(m, d, way, True, lambda a: pressure(half, (a + math.pi) % (2 * math.pi) - math.pi))
    pc.lug(m, w, d, e)
    cos = pc.spread(m, d, way, True)
    return dict(zip(KEYS, (*case, round(math.degrees(half), 1), *(round(v, 2) for v in (real, persson, cos)), *(round(100 * (v / real - 1), 1) for v in (persson, cos)))))


def main() -> None:
    if len(sys.argv) == 3:
        from ansys.mapdl.core import launch_mapdl
        part, of = map(int, sys.argv[1:])
        m = launch_mapdl(port=50170 + 2 * part, nproc=2, override=True, loglevel="ERROR", run_location=str(HERE / f"_play{part}"))
        try:
            rows = []
            for c in cases()[part::of]:
                try:
                    rows.append(one(m, c))
                except Exception as exc:  # noqa: BLE001: said at the end, the others go on
                    print("NOT SOLVED", c, str(exc)[-400:], flush=True)
                    m.finish()
                    continue
                print(rows[-1], flush=True)
        finally:
            m.exit()
        write(HERE / f"_play{part}.csv", rows)
        return
    parts = sorted(HERE.glob("_play*.csv"))
    rows = sorted((r for p in parts for r in csv.DictReader(p.open(encoding="utf-8"))), key=lambda r: int(r["case"]))
    if parts and len(rows) != N:
        raise SystemExit(f"{len(rows)} of {N} cases solved; solve the missing ones first")
    if rows:
        write(HERE / "pin_play.csv", rows)
        for p in parts:
            p.unlink()
    rows = list(csv.DictReader((HERE / "pin_play.csv").open(encoding="utf-8")))
    for key in ("persson_off_pct", "cos_off_pct"):
        v = np.array([float(r[key]) for r in rows])
        print(f"{key}: median {np.median(np.abs(v)):.1f} %, 90 of 100 {np.percentile(np.abs(v), 90):.1f} %, from {v.min():+.1f} to {v.max():+.1f} %")


def write(path: Path, rows: list[dict]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, KEYS)
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
