"""Tables of the four tools from raw/: results.csv (every check with its limit) and cases.csv (every single solve).
raw/before and raw/after: what the detective of before and after its correction says of new directions (run.py fresh, again).

python validation/tools/report.py [RAW FOLDER]   (no ANSYS needed)"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent


def angle(a, b) -> float:
    return float(np.degrees(np.arccos(np.clip(np.dot(a, b) / np.linalg.norm(a) / np.linalg.norm(b), -1, 1))))


def by_chance(n: int, seed=1) -> float:
    """How often one of `n` directions, 60° or more apart as the detective's are, is within 45° without knowing anything."""
    rng, hit = np.random.default_rng(seed), 0
    for _ in range(20_000):
        said: list = []
        while len(said) < n:
            q = rng.normal(size=3)
            q /= np.linalg.norm(q)
            if all(q @ p < 0.5 for p in said):
                said.append(q)
        hit += max(q[2] for q in said) >= np.cos(np.radians(45))
    return hit / 20_000


def main(raw: Path) -> int:
    of = {k: [json.loads(p.read_text(encoding="utf-8")) for p in sorted(raw.glob(f"{k}_*.json"))] for k in ("live", "many", "doctor")}
    rows, cases = [], []

    def check(id_, what, value, limit, unit, ok, n, tool=""):
        rows.append({"check": id_, "what": what, "detective": tool, "value": f"{value:.4g}", "limit": limit, "unit": unit, "result": "-" if ok is None else "passed" if ok else "MISSED", "n": n})

    if of["live"]:
        got = {k: [] for k in ("same_s", "same_u", "field", "other_s", "other_u", "alu_s", "alu_u", "worst")}
        first, best, tap, truth, opens, vague, said, chance, late = [], [], [], [], [], [], [], [], []
        for d in of["live"]:
            app, ways = d["app"], np.array(d["ways"])
            err = {f"{k}_{q}": np.abs(np.array(app[q]) / np.array(d[k][q]) - 1) * 100 for k in ("same", "other") for q in "su"}
            for k, v in err.items():
                got[k] += v.tolist()
            got["field"] += [100 * v for v in d["field"]]
            n = len(d["alu"]["s"])
            got["alu_s"] += (np.abs(np.array(app["s"][:n]) / d["alu"]["s"] - 1) * 100).tolist()
            got["alu_u"] += (np.abs(np.array(app["u"][:n]) * 3 / d["alu"]["u"] - 1) * 100).tolist()  # 210 / 70 GPa
            got["worst"].append(abs(d["worst_said"] / d["worst_by_trying"] - 1) * 100)
            late.append(d["direct_seconds"])
            for k, way in enumerate(ways):
                exact, off = d["crack"][2 * k], d["crack"][2 * k + 1]
                a = [angle(q["dir"], way) for q in exact["suspects"]]
                first.append(a[0]), best.append(min(a)), tap.append(min(angle(q["dir"], way) for q in off["suspects"]))
                truth.append(exact["true_match"]), opens.append(exact["true_opens"]), vague.append(exact["fits"]), said.append(len(a))
                cases.append({"tool": "live", "part": d["name"], "case": k + 1, "dir": " ".join(f"{v:.4f}" for v in way), "app": f"{app['s'][k]:.3f}", "same_mesh": f"{d['same']['s'][k]:.3f}",
                              "other_mesh": f"{d['other']['s'][k]:.3f}", "breaks_at_fixed_edge": int(d["breaks_at_edge"][k]), "first_answer_deg": f"{a[0]:.0f}", "best_answer_deg": f"{min(a):.0f}",
                              "best_answer_tap_off_deg": f"{tap[-1]:.0f}", "true_match": f"{truth[-1]:.3f}"})
        n, p95 = len(first), lambda v: float(np.percentile(v, 95))
        check("L1", "highest stress, same mesh: largest difference", max(got["same_s"]), 0.1, "%", max(got["same_s"]) <= 0.1, n)
        check("L1", "largest displacement, same mesh: largest difference", max(got["same_u"]), 0.1, "%", max(got["same_u"]) <= 0.1, n)
        check("L2", "stress of every surface point: largest difference", max(got["field"]), 0.5, "% of the highest", max(got["field"]) <= 0.5, n)
        check("L3", "highest stress, another mesh: median", float(np.median(got["other_s"])), 2, "%", np.median(got["other_s"]) <= 2, n)
        check("L3", "highest stress, another mesh: 95 of 100", p95(got["other_s"]), 5, "%", p95(got["other_s"]) <= 5, n)
        check("L4", "largest displacement, another mesh: 95 of 100", p95(got["other_u"]), 1, "%", p95(got["other_u"]) <= 1, n)
        check("L5", "worst direction: largest difference", max(got["worst"]), 0.1, "%", max(got["worst"]) <= 0.1, len(got["worst"]))
        check("L6", "another material, stress: largest difference", max(got["alu_s"]), 2, "%", max(got["alu_s"]) <= 2, len(got["alu_s"]))
        check("L6", "another material, displacement: largest difference", max(got["alu_u"]), 2, "%", max(got["alu_u"]) <= 2, len(got["alu_u"]))
        share = lambda v: 100 * float(np.mean(v))  # noqa: E731
        first, best, tap = np.array(first) <= 45, np.array(best) <= 45, np.array(tap) <= 45
        check("D1", "the hidden direction explains the place", share(np.array(truth) >= 0.9), 95, "of 100", share(np.array(truth) >= 0.9) >= 95, n)
        check("D2", "first answer within 45°", share(first), 50, "of 100", share(first) >= 50, n)
        check("D3", "one of the answers within 45°", share(best), 75, "of 100", share(best) >= 75, n)
        check("D4", "D3 lost when the tap is off", share(best) - share(tap), 10, "points", share(best) - share(tap) <= 10, n)
        luck = {k: by_chance(k) for k in set(said)}
        print(f"by chance: first {50 * (1 - np.cos(np.radians(45))):.0f}, one of the answers {100 * np.mean([luck[k] for k in said]):.0f} of 100; answers given {np.mean(said):.1f}")
        print(f"opens the place {share(opens):.0f}; more than 15 % of all directions fit: {share(np.array(vague) > 0.15):.0f}; breaks at the fixed edge {share([v for d in of['live'] for v in d['breaks_at_edge']]):.0f} of 100; one direct solve {np.mean(late):.1f} s")
        for d in of["live"]:
            k = [i for i, c in enumerate(cases) if c["part"] == d["name"] and c["tool"] == "live"]
            print(f"  {d['name']:8} first {share(first[k]):.0f} best {share(best[k]):.0f} explains {share(np.array(truth)[k] >= 0.9):.0f}  L3 {np.median(np.array(got['other_s'])[k]):.2f} / {p95(np.array(got['other_s'])[k]):.2f} %  nodes {d['nodes']} / {d['other_nodes']} {d['flags']}")
    for tool in ("before", "after"):  # directions nobody had looked at when the detective was corrected
        new = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((raw / tool).glob("fresh_*.json"))]
        if not new:
            continue
        got = {"pull": [], "yield": []}
        for d in new:
            for k, way in enumerate(d["ways"]):
                for j, kind in enumerate(got):
                    c = d["crack"][2 * k + j]
                    a = [angle(q["dir"], way) for q in c["suspects"]]
                    if kind == "yield":  # a place that yields does not tell a pull from a push
                        a = [min(v, 180 - v) for v in a]
                    got[kind].append((c["true_match"] >= 0.9, a[0] <= 45, min(a) <= 45))
                    if kind == "pull":
                        cases.append({"tool": f"detective {tool}", "part": d["name"], "case": k + 1, "dir": " ".join(f"{v:.4f}" for v in way), "first_answer_deg": f"{a[0]:.0f}", "best_answer_deg": f"{min(a):.0f}", "true_match": f"{c['true_match']:.3f}"})
        n = len(got["pull"])
        for kind, name in (("pull", "place of the largest pull"), ("yield", "place that yields first")):
            v = 100 * np.mean(got[kind], axis=0)
            for q, id_, what, limit in zip(v, ("D1", "D2", "D3"), ("the hidden direction explains the place", "first answer within 45°", "one of the answers within 45°"), (95, 50, 75)):
                check(id_, f"new directions, {name}: {what}", float(q), limit if kind == "pull" else "none set", "of 100", q >= limit if kind == "pull" else None, n, tool)
        each = {d["name"]: 100 * np.mean(got["pull"][40 * i:40 * i + 40], axis=0) for i, d in enumerate(new)}
        print(f"  new directions, {tool}: " + ", ".join(f"{k} {v[1]:.0f} / {v[2]:.0f}" for k, v in each.items()))
    if of["many"]:
        off, gap, n = [], [], 0
        for d in of["many"]:
            app, true = (np.array([q[k] if q["s"] else np.nan for q in d["parts"]], float) for k in ("app", "s"))
            true = true / d["s"]
            for k, q in enumerate(d["parts"]):
                cases.append({"tool": "many", "part": d["name"], "case": k + 1, "dir": f"± {q['wide']:.3g} mm: " + " ".join(f"{v:.3f}" for v in q["mm"]), "app": f"{q['app']:.4f}", "same_mesh": f"{q['s'] / d['s']:.4f}" if q["s"] else q["why"]})
            ok = np.isfinite(true)
            off += (np.abs(app[ok] / true[ok] - 1) * 100).tolist()
            rng, half = np.random.default_rng(7), len(app) // 2
            for part in (slice(0, half), slice(half, None)):
                a, t = app[part][ok[part]], true[part][ok[part]]
                y, f = (np.clip(rng.normal(size=(200_000 // len(a), len(a))), -4, 4) for _ in range(2))
                free = np.maximum(0.01, 1 + y * 0.12 / 2) / np.maximum(0.01, 1 + f * 0.20 / 2)
                for q in (1, 10, 50):
                    at = np.percentile(free / a, q)
                    gap.append((abs(float(np.mean(free / t < at)) * 100 - q), d["name"], q))
            print(f"  {d['name']:8} ± {d['reach']:.2f} mm, {len(d['said']['sizes'])} sizes, solved {ok.sum()} of {len(ok)}, stress {np.nanmin(true):.2f} to {np.nanmax(true):.2f} of the drawing, off {np.median(np.abs(app[ok] / true[ok] - 1)) * 100:.2f} %")
        check("M1", "stress of a part with all sizes changed: median", float(np.median(off)), 1.5, "%", np.median(off) <= 1.5, len(off))
        check("M1", "stress of a part with all sizes changed: 95 of 100", float(np.percentile(off, 95)), 4, "%", np.percentile(off, 95) <= 4, len(off))
        check("M2", "share of parts that yield: largest difference", max(gap)[0], 3, "points", max(gap)[0] <= 3, len(gap))
    if (raw / "faces.json").exists():
        off = [q["off"] for q in json.loads((raw / "faces.json").read_text(encoding="utf-8"))]
        check("P5", "added later: planes and hole axes of those faces moved by at most", max(off), 0.001, "mm", max(off) <= 0.001, len(off))
    if of["doctor"]:
        off, sign, vol, moved, grown = [], [], [], [], []
        for d in of["doctor"]:
            b = d["tries"][0]
            for k, q in enumerate(d["tries"]):
                vol.append(abs(q["volume_again"] / q["volume"] - 1) * 100), moved.append(q["face_moved"]), grown.append(q["face_grown"] * 100)
                a, t = q["s"] / b["s"], q["s_again"] / b["s_again"]
                if k:
                    off.append(abs(a / t - 1) * 100)
                    if abs(a - 1) > 0.05:
                        sign.append((a > 1) == (t > 1))
                cases.append({"tool": "doctor", "part": d["name"], "case": k, "dir": "; ".join(f"{w} {o:g} -> {v:g}" for w, o, v in q["what"]) or "as drawn", "app": f"{a:.4f}", "other_mesh": f"{t:.4f}"})
            print(f"  {d['name']:8} tried {len(d['tries']) - 1}, left out {d['left_out']}")
        check("P1", "stress after / before, another mesh: 95 of 100", float(np.percentile(off, 95)), 5, "%", np.percentile(off, 95) <= 5, len(off))
        check("P2", "better or worse as said", 100 * float(np.mean(sign)), 100, "of 100", all(sign), len(sign))
        check("P3", "volume: largest difference", max(vol), 0.5, "%", max(vol) <= 0.5, len(vol))
        check("P4", "fixed and loaded faces moved by at most", max(moved), 0.001, "mm", max(moved) <= 0.001, len(moved))
        check("P4", "their size changed by at most", max(grown), 0.1, "%", max(grown) <= 0.1, len(grown))
    for r in rows:
        print(f"{r['result']:7} {r['check']} {r['what']}: {r['value']} {r['unit']} (limit {r['limit']}, n {r['n']})")
    where = HERE if raw == HERE / "raw" else raw
    for name, table in (("results.csv", rows), ("cases.csv", cases)):
        with open(where / name, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, list(dict.fromkeys(k for r in table for k in r)))
            w.writeheader()
            w.writerows(table)
    return sum(r["result"] == "MISSED" for r in rows)


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "raw"))
