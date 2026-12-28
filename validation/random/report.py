"""The tables of README.md from raw/ (run.py): python validation/random/report.py"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def raw(what: str) -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted((HERE / "raw").glob(f"{what}_*.json"))]


def random() -> None:
    rows = []
    for d in raw("random"):
        r = d["ref"][-1]
        rows.append({"part": f"{d['kind']} {d['i'] + 1}", "says": d["code"], "settled": d["settled"], "stress": round(d["s"], 2), "reference": round(r["s"], 2), "stress_diff_pct": round(100 * (d["s"] / r["s"] - 1), 2),
                     "move_diff_pct": round(100 * (d["u"] / r["u"] - 1), 2), "nodes": d["nodes"], "reference_nodes": r["nodes"], "reference_meshes": len(d["ref"]), "date": d["date"], "ansys": d["ansys"], "commit": d["commit"]})
    if not rows:
        return
    with (HERE / "random_parts.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, rows[0])
        w.writeheader()
        w.writerows(rows)
    s = np.array([q["stress_diff_pct"] for q in rows if q["settled"]])
    u = np.array([q["move_diff_pct"] for q in rows])
    print(f"{len(rows)} parts, {len(s)} settled")
    print(f"R1 stress: median {np.median(abs(s)):.2f} %, 95 of 100 within {np.percentile(abs(s), 95):.2f} %, from {s.min():+.2f} to {s.max():+.2f} %")
    print(f"R2 too low by more than 10 %: {(s < -10).sum()}")
    print(f"R3 displacement: at most {abs(u).max():.2f} %")
    for q in rows:
        if not q["settled"] or abs(q["stress_diff_pct"]) > 2:
            print("  ", q["part"], q["says"], q["stress_diff_pct"], "%")


def play() -> None:
    rows = [{"part": f"{d['kind']} {d['i'] + 1}", "hole": d["hole"], "play": d["play"], "force": d["force"], "settled": d["settled"], "stress": round(d["s"], 2), "reference": round(d["ref"][-1]["s"], 2),
             "stress_diff_pct": round(100 * (d["s"] / d["ref"][-1]["s"] - 1), 2), "nodes": d["nodes"], "reference_nodes": d["ref"][-1]["nodes"], "reference_meshes": len(d["ref"]), "date": d["date"], "ansys": d["ansys"], "commit": d["commit"]}
            for d in raw("play")]
    if not rows:
        return
    with (HERE / "play_parts.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, rows[0])
        w.writeheader()
        w.writerows(rows)
    s = np.array([q["stress_diff_pct"] for q in rows if q["settled"]])
    print(f"B3 pin with play in {len(rows)} parts, {len(s)} settled: median {np.median(abs(s)):.2f} %, 95 of 100 within {np.percentile(abs(s), 95):.2f} %, from {s.min():+.2f} to {s.max():+.2f} %")


def beyond_yield() -> None:
    """yield.csv from raw/yield (more.py yield): the app and its reference, and how far they are apart."""
    rows = []
    for p in sorted((HERE / "raw" / "yield").glob("*_app.json")):
        a, b = (json.loads(p.with_name(f"{p.stem.removesuffix('_app')}_{q}.json").read_text(encoding="utf-8")) for q in ("app", "finer"))
        row = {"part": p.stem.removesuffix("_app"), "settled": a["settled"], "nodes": a["nodes"], "reference_nodes": b["nodes"], "reference_meshes": len(b["meshes"])}
        for key, name in (("u_max", "move"), ("limit", "carries"), ("u_left", "stays"), ("yielded_pct", "yielded")):
            row |= {name: a[key] if a[key] is None else round(a[key], 5), f"reference_{name}": b[key] if b[key] is None else round(b[key], 5),
                    f"{name}_diff_pct": round(100 * (a[key] / b[key] - 1), 2) if a[key] is not None and b[key] else None}
        rows.append(row)
        print("yield", row)
    if rows:
        with (HERE / "yield.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, rows[0])
            w.writeheader()
            w.writerows(rows)


def rest() -> None:
    for d in raw("step"):
        print(f"step {d['high']:g} mm: page {d['s']:.0f} MPa, {d['code']}; the corner on finer and finer meshes " + " → ".join(f"{v:.0f}" for _, v in d["corner"]))
    for d in raw("buckle"):
        print("pressed bar", "×".join(map(str, d["section"])), f"buckles at {d['buckles_N']:.0f} N (Euler {d['euler_N']:.0f}), yields at {d['yields_N']:.0f} N")
    for d in raw("pin"):
        print("pin instead of an even load,", d["kind"], d["i"] + 1, ", ".join(f"{'XYZ'[int(np.argmax(np.abs(w['way'])))]}{'+' if sum(w['way']) > 0 else '−'} stress × {w['pin'] / w['whole']:.2f}" for w in d["ways"]))


if __name__ == "__main__":
    random()
    play()
    beyond_yield()
    rest()
