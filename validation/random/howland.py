"""Stress at a round hole in a plate of finite width and length under tension, without finite elements: a series of exact
solutions of the plane problem fitted to the edges (boundary collocation). python validation/random/howland.py"""
from __future__ import annotations

import csv
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def _terms(r, t, most: int):
    """Stresses (rr, tt, rt) of every symmetric biharmonic function, scaled to 1 at r = 1."""
    lnr = np.ones_like(r)
    out = [(1 / r ** 2, -1 / r ** 2, 0 * r), (2 * lnr, 2 * lnr, 0 * r)]
    for n in range(2, 2 * most + 1, 2):
        c, s = np.cos(n * t), np.sin(n * t)
        for p in (n, -n, n + 2, 2 - n):  # phi = r^p cos(n t)
            q = r ** (p - 2)
            out.append(((p - n * n) * q * c, p * (p - 1) * q * c, n * (p - 1) * q * s))
    return [np.stack([a[k] for a in out], 1) for k in range(3)]


def kt_net(d: float, W: float, L: float, most: int = 24, points: int = 400) -> tuple[float, float]:
    """(K_t of the net section, how well the edges are met as a share of the tension)."""
    a, w, h = 1.0, W / d, L / d  # lengths in hole radii
    t = np.linspace(0, np.pi / 2, points)
    rr, _, rt = _terms(np.full_like(t, a), t, most)
    rows, want = [rr, rt], [0 * t, 0 * t]
    x, y = np.full(points, h), np.linspace(0, w, points)
    top = np.linspace(0, h, 3 * points), np.full(3 * points, w)
    for (px, py), end in (((x, y), True), (top, False)):
        r, th = np.hypot(px, py), np.arctan2(py, px)
        srr, stt, srt = _terms(r, th, most)
        c, s = np.cos(th)[:, None], np.sin(th)[:, None]
        rows += [srr * c * c + stt * s * s - 2 * srt * s * c if end else srr * s * s + stt * c * c + 2 * srt * s * c, (srr - stt) * s * c + srt * (c * c - s * s)]
        want += [np.full(len(px), 1.0 if end else 0.0), np.zeros(len(px))]
    A, b = np.vstack(rows), np.concatenate(want)
    scale = np.abs(A).max(axis=0)
    k = np.linalg.lstsq(A / scale, b, rcond=1e-13)[0] / scale
    _, hoop, _ = _terms(np.array([a]), np.array([np.pi / 2]), most)
    return float((hoop @ k)[0]) * (1 - d / W), float(np.abs(A @ k - b).max())


if __name__ == "__main__":
    table = list(csv.DictReader((HERE.parent / "plate" / "plate_kt.csv").open(encoding="utf-8")))
    print(table[0])
    for d in (5, 10, 15, 20, 25):
        print(d, [tuple(round(v, 5) for v in kt_net(d, 50, 200, most)) for most in (12, 18, 24)], "infinite plate check" if d == 5 else "", round(kt_net(1, 200, 800, 10)[0], 4) if d == 5 else "")
