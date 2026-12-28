"""Ters çözüm in the background: one ANSYS session, the old tail first, then the search for w."""
from __future__ import annotations

import json
import threading
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from simlink import calibrate as cal
from simlink.materials import COLS, Material
from simlink.session import MapdlUnavailable, close_mapdl
from simlink.templates.flat import make_flat
from simlink.templates.tensile import make_tensile

from . import fake
from .jobs import BUSY_MSG, DONE, FAILED, IDLE, OPENING, SOLVING, STOPPED

NONE_SOLVED = "Hiçbir deneme testle karşılaştırılamadı: çözümler testin tepe sonrası bölümünün yeterli kısmına ulaşamadı."


MAKERS = {"tensile": make_tensile, "flat": make_flat}


def _fd(eng, p, a0: float) -> list:
    """Engineering curve → force–elongation [mm, kN] of a specimen with cross-section a0."""
    return [[float(e) * p["L0"], float(s) * a0 / 1000] for e, s in eng]


def _table(t: pd.DataFrame | None) -> list:
    return [] if t is None else t[COLS].to_numpy(float).tolist()


class CalibJob:
    def __init__(self):
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.state = IDLE
        self._reset(None, {}, None)
        self.key = "tensile"

    def _reset(self, material, p, folder):
        self.material: Material | None = material  # the material the search started from
        self.applied: Material | None = None
        self.p, self.folder = p, folder
        self.trials: list[cal.Trial] = []
        self.fit: cal.Fit | None = None
        self.old_pct: float | None = None
        self.old_eng: list = []
        self.error: str | None = None

    @property
    def busy(self) -> bool:
        return self.state in (OPENING, SOLVING)

    def start(self, material: Material, p: dict, level: int, folder: Path, mapdl_factory,
              key: str = "tensile") -> None:
        with self._lock:
            if self.busy:
                raise RuntimeError(BUSY_MSG)
            self._stop.clear()
            self._reset(material, dict(p), Path(folder))
            self.key = key
            self.state = OPENING
            self._thread = threading.Thread(target=self._run, args=(level, mapdl_factory), daemon=True)
            self._thread.start()

    def _run(self, level, mapdl_factory):
        m, p = self.material, self.p
        run_to = float(cal.target_range(m)[0][-1])
        mapdl, final, error = None, FAILED, None
        try:
            mapdl = mapdl_factory()
            if self._stop.is_set():
                raise cal.StopFit()
            for name in ("egri.csv", "denemeler.csv", "ozet.json"):  # an earlier search's would mix with this one's
                (self.folder / name).unlink(missing_ok=True)

            def solve(mat):
                t = MAKERS[self.key](mat, run_to=run_to)
                t = fake.FakeSolve(t) if fake.enabled() else t
                return t.solve(mapdl, p, level)["eng_curve"]

            with self._lock:
                self.state = SOLVING
            # the tail the Malzeme step guessed, pulled just as far: the "eski tahmin" line
            old_eng, pct = cal.solve_and_score(solve, m, cal.target_range(m))
            with self._lock:
                self.old_eng = old_eng
                self.old_pct = None if pct >= cal.FAIL else pct  # stopped short of the test: no comparison
            if self._stop.is_set():
                raise cal.StopFit()
            fit = cal.fit(m, solve, on_trial=self._on_trial)
            with self._lock:
                self.fit = fit
            if fit.stopped:
                final = STOPPED
            elif fit.ok:
                final = DONE
            else:
                error = NONE_SOLVED
        except cal.StopFit:
            final = STOPPED
        except MapdlUnavailable as exc:
            error = str(exc)
        except Exception as exc:  # noqa: BLE001 — shown to the user, never crashes the server
            error = f"Beklenmeyen hata: {type(exc).__name__}: {exc}"
        finally:
            if mapdl is not None:
                close_mapdl(mapdl)
        with self._lock:  # not before ANSYS is closed: the next start would open a second one
            self.error, self.state = error, final

    def _on_trial(self, trial: cal.Trial) -> None:
        with self._lock:
            self.trials.append(trial)
        self._write()
        if self._stop.is_set():
            raise cal.StopFit()

    def _best(self) -> cal.Trial | None:
        good = [t for t in self.trials if t.pct < cal.FAIL]
        return min(good, key=lambda t: t.pct) if good else None

    def _write(self) -> None:
        """Every trial so far and the best tail, so a stopped or crashed search keeps its work.

        A file held open elsewhere (Excel on Windows) must not end the search: the next trial writes again.
        """
        try:
            self._write_files()
        except OSError:
            pass

    def _write_files(self) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        pd.DataFrame([{"deneme": i, "w": t.w, "fark_yuzde": None if t.pct >= cal.FAIL else t.pct}
                      for i, t in enumerate(self.trials, start=1)]).to_csv(
            self.folder / "denemeler.csv", index=False, encoding="utf-8-sig")
        (self.folder / "ozet.json").write_text(json.dumps({"eski_fark_yuzde": self.old_pct}), encoding="utf-8")
        best = self._best()
        if best is not None:
            cal.tail_table(self.material, best.w).to_csv(self.folder / "egri.csv", index=False)

    def stop(self) -> None:
        if self.busy:
            self._stop.set()

    def wait(self, timeout: float | None = None) -> None:
        if self._thread is not None:
            self._thread.join(timeout)

    def new_material(self) -> Material | None:
        best = self._best()
        if best is None:
            return None
        m = self.material
        return replace(cal.with_table(m, cal.tail_table(m, best.w), f" + ters çözüm (w={best.w:.2f})"), came_from=(*m.came_from, m.digest))

    def is_worse(self) -> bool:
        """The found tail misses the test more than the material's own tail: never offer it."""
        best = self._best()
        return best is not None and self.old_pct is not None and best.pct >= self.old_pct

    def is_stale(self, current: Material | None) -> bool:
        return self.material is not None and current is not self.material and current is not self.applied

    def is_for(self, material_id: str) -> bool:
        """The page shows the material of this search (or the curve found from it)."""
        return any(m is not None and m.id == material_id for m in (self.material, self.applied))

    def status(self, current: Material | None) -> dict:
        with self._lock:
            best = self._best()
            m, p = self.material, self.p
            out = {"state": self.state, "i": len(self.trials), "max": cal.MAX_EVALS, "error": self.error,
                   "trials": [{"w": t.w, "pct": None if t.pct >= cal.FAIL else t.pct} for t in self.trials],
                   "best": None, "old_pct": self.old_pct, "old_fd": [], "new_fd": [], "test_fd": [],
                   "old_table": [], "new_table": [], "folder": str(self.folder) if self.folder else None,
                   "stale": self.is_stale(current), "stopping": self._stop.is_set() and self.busy, "template": self.key}
            if m is None:
                return out
            out["old_table"] = _table(m.table)
            a0 = MAKERS[self.key](m)._a0(p)
            out["test_fd"] = _fd(zip(m.eng_strain, m.eng_stress), p, a0)
            out["old_fd"] = _fd(self.old_eng, p, a0)
            if best is not None:
                out["best"] = {"w": best.w, "pct": best.pct, "settled": best.pct <= cal.FIT_LIMIT_PCT,
                               "edge": best.w <= 0.02 or best.w >= 0.98, "worse": self.is_worse()}
                out["new_fd"] = _fd(best.eng_curve, p, a0)
                out["new_table"] = _table(cal.tail_table(m, best.w))
            return out
