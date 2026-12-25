"""The Material step on made-up tensile tests with known answers: python validation/random/known.py [SEED] (no ANSYS)."""
from __future__ import annotations

import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from materialfit.io import CurveData  # noqa: E402
from materialfit.pipeline import analyze  # noqa: E402

SEED, N = 20261227, 300


def test(k: int, seed: int = SEED) -> dict:
    """One test: what was put in, and what the step says."""
    rng = np.random.default_rng([seed, k])
    E, rp = rng.uniform(70e3, 210e3), np.exp(rng.uniform(np.log(120), np.log(900)))
    ep = np.concatenate([[0], np.geomspace(1e-9, 0.6, 60000)])
    if k % 2:
        kind, n = "Ramberg-Osgood", rng.uniform(8, 30)
        sig = rp * (ep / 0.002) ** (1 / n)
    else:
        kind, q, b = "Voce", rng.uniform(0.2, 0.9), rng.uniform(6, 30)
        sig = rp * (1 + q * (1 - np.exp(-b * ep)))
    e, s = np.expm1(sig / E + ep), sig / np.exp(sig / E + ep)
    if kind == "Voce":  # straight up to the yield
        e, s = np.concatenate([[0], e]), np.concatenate([[0], s])
    top = int(np.argmax(s))
    uts, eu = s[top], e[top]
    off = s - E * (e - 0.002)  # engineering, as the standard has it
    j = int(np.nonzero((e > 0.002) & (off < 0))[0][0])
    w = off[j - 1] / (off[j - 1] - off[j])
    true_rp = s[j - 1] + w * (s[j] - s[j - 1])
    # the record: half of its points in the first 1 %, then on to a force 15 % below the peak
    m = int(np.exp(rng.uniform(np.log(60), np.log(1500))))
    last = eu + rng.uniform(0.02, 0.08)
    at = np.concatenate([np.linspace(0, 0.01, m // 2, endpoint=False), np.linspace(0.01, last, m - m // 2)])
    neck = uts * (1 - 0.15 * np.clip((at - eu) / (last - eu), 0, 1) ** 2)
    clean = np.where(at <= eu, np.interp(at, e[:top + 1], s[:top + 1]), neck)
    slack = rng.uniform(0, 0.0008)
    x = at + slack * (1 - np.exp(-clean / (0.06 * rp)))  # the grips settle at the start
    noise_e, noise_s = np.exp(rng.uniform(np.log(1e-6), np.log(3e-5))), np.exp(rng.uniform(np.log(2e-4), np.log(3e-3)))
    x, y = x + rng.normal(0, noise_e, m), clean + rng.normal(0, noise_s * uts, m)
    row = {"case": k, "kind": kind, "points": m, "noise_strain": f"{noise_e:.1e}", "noise_stress_pct": f"{100 * noise_s:.2f}", "slack_pct": f"{100 * slack:.3f}",
           "E": E, "rp02": true_rp, "uts": uts}
    try:
        a = analyze(CurveData(x, y))
        row |= {"E_off": 100 * (a.elastic.E / E - 1), "uts_off": 100 * (a.props.uts / uts - 1), "warned": len(a.warnings)}
        row["rp02_off"] = 100 * (a.yld.rp02 / true_rp - 1) if a.yld else np.nan
        t = a.table.to_numpy()[:, :2].astype(float)
        look = np.linspace(0.01, np.log1p(eu) - uts * (1 + eu) / E, 50)
        want = np.interp(look, ep, sig)
        row["table_off"] = float(100 * np.abs(np.interp(look, t[:, 0], t[:, 1]) / want - 1).max()) if look[-1] > look[0] else np.nan
        row["pm_E"] = 100 * a.unc[0] / a.elastic.E if a.unc else np.nan
    except Exception as exc:  # noqa: BLE001: what the app would refuse
        row["refused"] = f"{type(exc).__name__}: {exc}"
    return row


def main() -> None:
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else SEED
    with ProcessPoolExecutor(4) as pool:
        rows = list(pool.map(test, range(N), [seed] * N, chunksize=10))
    ok = [r for r in rows if "refused" not in r]
    print(f"refused {len(rows) - len(ok)}", {r["refused"] for r in rows if "refused" in r})
    for name, key, limits in (("K1 E", "E_off", (1, 5)), ("K2 Rp0.2", "rp02_off", (0.5, 2)), ("K3 UTS", "uts_off", (None, 1)), ("K4 table", "table_off", (None, 1.5))):
        v = np.array([r[key] for r in ok], float)
        a = np.abs(v)
        print(f"{name}: median {np.nanmedian(a):.3f} %, 95 of 100 {np.nanpercentile(a, 95):.3f} %, worst {np.nanmax(a):.2f} %, mean of the signed {np.nanmean(v):+.3f} %, missing {int(np.isnan(v).sum())}, limits {limits}")
    bad = np.array([abs(r["E_off"]) > 5 for r in ok])
    print(f"E off by more than 5 %: {bad.sum()}, of them with a ± below 3 %: {sum(b and not r['pm_E'] > 3 for b, r in zip(bad, ok))}")
    for r in sorted(ok, key=lambda r: -abs(r["E_off"]))[:8]:
        print("  ", {k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()})
    with open(HERE / f"known_{seed}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader()
        w.writerows({k: (f"{v:.4g}" if isinstance(v, float) else v) for k, v in r.items()} for r in rows)


if __name__ == "__main__":
    main()
