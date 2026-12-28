"""1000 parça: how far a small error in a size moves the highest stress, solved a bit smaller and a bit larger.
The spread of the parts themselves is counted on the page (web/src/part/many.svelte.ts). bin_parca.json in the run folder."""
from __future__ import annotations

import json
import math
import os
import time
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np

from simlink import runner
from simlink.part import doctor, mesher, verdict
from simlink.part.doctor import Change
from simlink.part.template import Setup, balls_name
from simlink.templates.base import CaseError, ConvergenceError

NAME = "bin_parca.json"
MOST = 4  # sizes looked at, those nearest to the highest stress
STEPS = (0.2, 0.1, 0.05)  # of the size, down and up; the smaller ones where the larger does not fit


def problem(setup: Setup) -> str | None:
    """Why it cannot be done; web/src/part/store.svelte.ts (manyFits) asks the same."""
    if setup.materials or setup.sweep or setup.weight or not setup.material.sy:
        return "1000 parça tek parçalı dosyada, akma gerilmesi girilmiş bir malzemeyle, kendi ağırlığı ve ölçü aralığı kapalıyken çalışır."
    if any(q.play for q in setup.loads):
        return "Pim boşluğu varken 1000 parça çalışmaz: gerilme kuvvetle doğru orantılı büyümez."
    return None


def sizes_of(part: mesher.Part, setup: Setup, hot: np.ndarray) -> list[Change]:
    """The sizes nearest to the highest stress, each once."""
    out: list[Change] = []
    for c in doctor.ideas(part, setup, [], hot, keep=("edge",)):
        if len(out) < MOST and not any(set(c.keys) & set(q.keys) or c.what in ("wall", "extent") and {c.face, c.other} & {q.face, q.other} for q in out):
            out.append(c)
    return out


def put_of(c: Change, size: float) -> float:
    """What the keys of `c` get for this size; the two ends of an extent share the difference."""
    return round(c.base + (size - c.old) / len(c.keys) if c.what in ("wall", "extent") else size, 6)


class Many:
    def __init__(self, folder: Path, work: Path, part: mesher.Part, setup: Setup, row: dict, put, make, tell, stop):
        """`put`, `make`, `tell`, `stop`, `row`: as Doctor has them."""
        self.folder, self.work, self.part, self.setup, self.row = Path(folder), Path(work), part, setup, row
        self.put, self.make, self.tell, self.stop = put, make, tell, stop
        self.work.mkdir(parents=True, exist_ok=True)

    def solve(self, m) -> dict:
        self.tell("many 0 0")
        bad = problem(self.setup)
        if bad:
            raise CaseError(bad)
        try:
            hot = np.array(json.loads((self.folder / balls_name(1)).read_text(encoding="utf-8"))[-1][1:4], float)
        except (OSError, ValueError, IndexError, TypeError) as exc:
            raise CaseError("Bu çalışma eski bir sürümde çözülmüş. Parçayı bir kez daha çözüp yeniden dene.") from exc
        found = sizes_of(self.part, self.setup, hot)
        # the changed parts stop at the study's finest mesh: after a refine the part itself is compared on that one too
        mine = next((q["value"] for q in self.row.get("mesh") or () if q["level"] == runner.MAX_LEVEL and q["value"]), None)
        now = self.row["outputs"]["s_watch"]
        share = now / mine if mine and (self.row.get("mesh_level") or 0) > runner.MAX_LEVEL else 1.0
        sure = bool((self.row.get("say") or {}).get("settled", True))
        rows, left_out = [], 0
        for i, c in enumerate(found):
            pair = []
            for k, way in enumerate((-1, 1)):
                self.tell(f"many {2 * i + k + 1} {2 * len(found)}")
                got = self._at(m, c, way)
                if got is None:
                    break
                pair.append(got)
            if len(pair) < 2:
                left_out += 1
                continue
            rows.append({**asdict(c), "at": [pair[0][0], c.old, pair[1][0]], "s": [pair[0][1] * share, now, pair[1][1] * share],
                         "settled": sure and pair[0][2] and pair[1][2]})
        if not rows:
            raise CaseError("Bu parçada etkisi hesaplanabilecek bir ölçü bulunamadı. Malzeme ve yük farkı yine çalışır.")
        out = {"v": 1, "stamp": int(time.time()), "s": self.row["outputs"]["s_watch"], "sizes": rows, "left_out": left_out}
        half = self.folder / (NAME + ".part")
        half.write_text(json.dumps(out, allow_nan=False), encoding="utf-8")
        os.replace(half, self.folder / NAME)
        return head(out)

    def _at(self, m, c: Change, way: int) -> tuple[float, float, bool] | None:
        """The part with this size a bit off: the size, its highest stress, whether the mesh was fine enough."""
        for share in STEPS:
            self.stop()
            size = c.old * (1 + way * share)
            sizes, step = {**self.setup.sizes, **dict.fromkeys(c.keys, put_of(c, size))}, self.work / "size.step"
            try:
                part, _ = self.put(sizes, step)
            except mesher.PartError:
                continue
            if any(part.face(q) is None for q in (*self.setup.fixed, *(q.face for q in self.setup.loads))):
                continue
            setup = replace(self.setup, sizes=sizes)
            t = self.make(step, part, setup, self.work, self.stop)
            t.buckling = False
            try:
                bad = t.validate({})
                if bad:
                    raise CaseError(bad)
                res = runner._solve_case(t, m, {"E": setup.material.E, "nu": setup.material.nu})
            except (CaseError, ConvergenceError):
                return None
            s = (res.outputs or {}).get("s_watch")
            if res.status != "tamam" or not s or not math.isfinite(s):
                return None
            say = verdict.summary(res.outputs, [q["value"] for q in res.mesh if q["value"] is not None], setup.material.sy, 2 * part.volume / part.area)
            return size, float(s), bool(say["settled"])
        return None


def head(d: dict) -> dict:
    """What the page gets: all of it, it is small."""
    rows = [{**{k: q[k] for k in ("what", "keys", "face", "old", "new", "put", "axis", "other", "base")}, "at": [float(v) for v in q["at"]],
             "s": [float(v) for v in q["s"]], "settled": bool(q["settled"])} for q in d["sizes"]]
    if not rows or any(len(q["at"]) != 3 or len(q["s"]) != 3 or min(q["s"]) <= 0 or not 0 < q["at"][0] < q["at"][1] < q["at"][2] for q in rows):
        raise ValueError(NAME)
    return {"stamp": int(d["stamp"]), "s": float(d["s"]), "sizes": rows, "left_out": int(d["left_out"])}


def read(folder: Path | str) -> dict | None:
    """What the status says of it; None: it was never made."""
    path = Path(folder) / NAME
    try:
        return head(json.loads(path.read_text(encoding="utf-8"))) if path.exists() else None
    except (OSError, ValueError, KeyError, TypeError):
        return None
