"""The accuracy that README.md claims must be what the result files in validation/ say: a new run that changes a number
there fails here until the text follows. README.tr.md has the same numbers (test_readme.py).

A largest difference may be rounded up, never down; a median is rounded to the nearest."""
import csv
import math
import re
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
V = ROOT / "validation"
LINES = [q.replace("−", "-") for q in (ROOT / "README.md").read_text(encoding="utf-8").splitlines() if q.startswith("|")]


def rows(path: str) -> list[dict]:
    with (V / path).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def column(table: list[dict], name: str) -> np.ndarray:
    return np.array([float(q[name]) for q in table if q[name] not in ("", "None")])


def line(starts: str) -> str:
    """What the README says found, in the one row of its tables that has `starts`."""
    found = [q for q in LINES if starts in q]
    assert len(found) == 1, (starts, len(found))
    return found[0].split("|")[2]


def says(text: str, pattern: str) -> list[float]:
    m = re.search(pattern, text)
    assert m, f"{pattern!r} is not in: {text}"
    return [float(v) for v in m.groups()]


def most(said: float, true: float, step=0.1) -> None:
    assert true <= said + 1e-9 < true + step + 1e-9, f"the README says at most {said}, the results {true:.3f}"


def near(said: float, true: float, half=0.056) -> None:
    """`half`: of the last digit, and what the files themselves were rounded by."""
    assert abs(said - true) <= half + 1e-9, f"the README says {said}, the results {true:.3f}"


HARD = {"thin", "rivals", "tiny", "ellipse", "skew", "cross"}


def hard(one_body: bool) -> list[dict]:
    return [q for q in rows("random/hard_parts.csv") if q["stress_diff_pct"] not in ("", "None") and (q["part"].split()[0] in HARD) == one_body]


@pytest.mark.parametrize(("starts", "table", "move"), [
    ("36 random parts of six kinds", lambda: rows("random/random_parts.csv"), True),
    ("49 parts made to mislead it", lambda: hard(True), True),
    ("22 of two metals", lambda: hard(False), True),
    ("90 random directions on 15 misleading parts", lambda: rows("random/other_turned.csv"), False),
    ("12 random brackets and lugs with pin clearance", lambda: rows("random/play_parts.csv"), False),
])
def test_parts_against_finer_meshes(starts, table, move):
    text, t = line(starts), table()
    stress = abs(column(t, "stress_diff_pct"))
    near(says(text, r"median ([\d.]+) %")[0], np.median(stress))
    most(says(text, r"never more than ([\d.]+) %")[0], stress.max(), 0.3)
    if "95 of 100" in text:
        most(says(text, r"95 of 100 within ([\d.]+) %")[0], np.percentile(stress, 95))
    if move:
        most(says(text, r"displacement within ([\d.]+) %")[0], abs(column(t, "move_diff_pct")).max())


def test_the_number_of_parts():
    assert len(rows("random/random_parts.csv")) == 36
    assert len(hard(False)) == 22
    assert sum(q["settled"] == "True" for q in hard(True)) == 49


def test_round_parts_and_changed_sizes():
    text, t = line("flat axisymmetric elements"), rows("random/other_axis.csv")
    low, high = says(text, r"([\d.]+) to ([\d.]+) % too high")
    s = column(t, "stress_diff_pct")
    assert low <= s.min() < low + 0.1
    most(high, s.max())
    most(says(text, r"displacement within ([\d.]+) %")[0], abs(column(t, "move_diff_pct")).max())
    text, t = line("with sizes changed in SimLink"), rows("random/other_sizes.csv")
    most(says(text, r"stress within ([\d.]+) %")[0], abs(column(t, "stress_diff_pct")).max())
    most(says(text, r"displacement within ([\d.]+) %")[0], abs(column(t, "move_diff_pct")).max())


def test_pins():
    text, t = line("five cases without clearance"), [q for q in rows("random/pin_contact.csv") if float(q["gap"]) < 0.01]
    assert len(t) == 5
    low, high = says(text, r"(-\d+) to \+(\d+) %")
    near(low, column(t, "pin_off_pct").min(), 0.5)
    near(high, column(t, "pin_off_pct").max(), 0.5)
    text, t = line("24 random flat lugs"), rows("random/pin_play.csv")
    off = column(t, "persson_off_pct")
    low, high = says(text, r"(-\d+) to \+(\d+) %")
    assert low <= off.min() < low + 1 and high - 1 < off.max() <= high
    assert says(text, r"(\d+) of (\d+) within 10 %") == [(abs(off) <= 10).sum(), len(t)]
    near(says(text, r"up to (\d+) % too low")[0], -column(t, "cos_off_pct").min(), 0.5)


def test_the_four_tools():
    t = {(q["check"], q["what"], q["detective"]): float(q["value"]) for q in rows("tools/results.csv")}

    def value(check, what, detective=""):
        return next(v for (c, w, d), v in t.items() if c == check and what in w and d == detective)
    text = line("240 random directions on six parts")
    near(says(text, r"median ([\d.]+) %")[0], value("L3", "median"))
    most(says(text, r"95 of 100 within ([\d.]+) %")[0], value("L3", "95 of 100"))
    text = line("90 random parts with all sizes changed")
    near(says(text, r"median ([\d.]+) %")[0], value("M1", "median"))
    most(says(text, r"95 of 100 within ([\d.]+) %")[0], value("M1", "95 of 100"))
    near(says(line("34 changes on three parts"), r"95 of 100 within ([\d.]+) %")[0], value("P1", "95 of 100"))
    first, one = says(line("240 hidden random loads"), r"in (\d+) of 100, .* in (\d+) of 100")
    near(first, value("D2", "largest pull", "after"), 0.5)
    near(one, value("D3", "largest pull", "after"), 0.5)
    page = (ROOT / "web/src/part/CrackPage.svelte").read_text(encoding="utf-8")  # the app says it too
    assert re.search(rf"100 seferin {first:.0f}’\w+, listedeki yönlerden biri {one:.0f}’\w+ doğru", page)  # the ending follows the number


def test_known_answers_of_your_own_part():
    t = rows("part/results.csv")
    found, exact = says(next(q["what"] for q in t if q["check"] == "cavity"), r"([\d.]+), wanted ([\d.]+)")
    near(says(line("ball-shaped hollow and others"), r"hollow: ([\d.]+) % too high")[0], 100 * (found / exact - 1))
    inside, outside = says(line("against Lamé's formula"), r"inside ([\d.]+) %, outside ([\d.]+) %")
    a, b = (says(q["what"], r": ([\d.]+), theory ([\d.]+) MPa") for q in t if q["check"] == "tube" and "hoop" in q["what"])
    near(inside, 100 * (1 - a[0] / a[1]))
    near(outside, 100 * (1 - b[0] / b[1]), 0.005)
    page = (V / "README.md").read_text(encoding="utf-8")  # the misses are named there
    kinds, bad = {q["check"] for q in t}, {q["check"] for q in t if q["result"] != "passed"}
    assert says(page, r"(\d+) problems with a known answer") == [len(kinds)]
    assert says(page, r"(\d+) stay within the limits") == [len(kinds) - len(bad)]


def test_the_material_step():
    t = [q for f in sorted((V / "random").glob("known_*.csv")) for q in rows(f"random/{f.name}")]
    text = next(q for q in (ROOT / "README.md").read_text(encoding="utf-8").replace("\n  ", " ").splitlines() if "made-up" in q and "2700" in q)
    assert len(t) == 2700
    good = [q for q in t if q["refused"] in ("", "0") and q["E_off"] not in ("", "nan")]
    off, pm = abs(column(good, "E_off")), column(good, "pm_E")
    assert f"{math.ceil(10 * np.percentile(off, 95) - 0.5) / 10:.1f} %" in text
    assert f"{round(100 * float((off <= pm).mean()))} of 100" in text


def test_your_own_part_beyond_yield():
    t = rows("random/yield.csv")
    move, carries, stays, rough = says(line("six random parts at twice the load"), r"at most ([\d.]+) % off.*at most ([\d.]+) %; .*at most ([\d.]+) % where .* ([\d.]+) % on a thin")
    assert len(t) == 6
    off = lambda name, some: max(abs(float(q[f"{name}_diff_pct"])) for q in some)
    near(move, off("move", t))
    near(carries, off("carries", t))
    near(stays, off("stays", [q for q in t if q["settled"] == "True"]))
    near(rough, off("stays", t), 0.5)
