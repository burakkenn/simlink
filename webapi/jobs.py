"""One background study at a time: runs runner.run_study in a thread, reports progress, stops."""
from __future__ import annotations

import threading

from simlink import runner
from simlink.runner import STOPPED_MSG, CaseResult
from simlink.session import MapdlUnavailable
from simlink.templates.base import CaseError

from .serialize import case_json

IDLE, OPENING, SOLVING = "boşta", "ANSYS açılıyor", "çözülüyor"
DONE, STOPPED, FAILED = "bitti", "durduruldu", "hata"
BUSY_MSG = "Zaten bir çözüm sürüyor."
NOTHING_MSG = "Sıklaştırılacak bir durum yok."
OTHER_MSG = "Bu çalışma SimLink'te artık açık değil. Geçmiş'ten yeniden açıp tekrar dene."
NO_OLD_MSG = "Açık eski bir çalışma yok."


class StopRequested(BaseException):
    """No Exception, so what catches one bad case lets it through. Raised from on_update when the user pressed Durdur; run_study then keeps finished cases."""


class Job:
    def __init__(self):
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._set(IDLE, n=0, template=None)
        self.extra: dict = {"test_curve": None}
        self._on_folder = self._on_end = None
        self._last: dict | None = None  # the finished study a refine continues: template, cases, results, folder, meta
        self.old: str | None = None  # label of an old run shown from its folder (Geçmiş → Aç)
        self._saved: dict | None = None  # the latest run, kept while an old one is shown ("Son çözüme dön")

    def _set(self, state, n=None, template=None):
        self.state = state
        if n is not None:
            self.n, self.i, self.rows, self.folder, self.error = n, 0, [], None, None
            self.template = template
            self.mode, self.stage = "solve", None
            self.old, self._saved = None, None  # a new solve closes the old-run view

    @property
    def busy(self) -> bool:
        return self.state in (OPENING, SOLVING)

    def start(self, template, cases: list[dict], mapdl_factory, out_root=None, extra: dict | None = None,
              meta: dict | None = None, test_params: dict | None = None, on_folder=None, on_end=None) -> None:
        """`on_folder(folder)`: once, when the run folder is there; `on_end()`: when the run or a refine of it is over."""
        with self._lock:
            if self.busy:
                raise RuntimeError(BUSY_MSG)
            self._stop.clear()
            self._set(OPENING, n=len(cases), template=template.key)
            self._last = None
            self._on_folder, self._on_end = on_folder, on_end
            self.extra = {"test_curve": None, **(extra or {})}
            self._thread = threading.Thread(target=self._run, args=(template, cases, mapdl_factory, out_root, meta, test_params),
                                            daemon=True)
            self._thread.start()

    def _run(self, template, cases, mapdl_factory, out_root, meta=None, test_params=None):
        def on_update(results, folder):
            keep, self._on_folder = self._on_folder, None
            if keep:
                keep(folder)
            with self._lock:
                self.rows = [case_json(r) for r in results]
                self.folder, self.i, self.state = str(folder), len(results), SOLVING
            if self._stop.is_set() and len(results) < len(cases):
                raise StopRequested()

        try:
            results, folder = runner.run_study(template, cases, mapdl_factory=mapdl_factory, out_root=out_root,
                                               on_update=on_update, meta=meta, test_params=test_params)
            with self._lock:
                self._last = {"template": template, "cases": cases, "results": results, "folder": folder,
                              "meta": meta}
            final = DONE
        except StopRequested:
            with self._lock:
                self.rows += [case_json(CaseResult(p, "hata", message=STOPPED_MSG))
                              for p in cases[len(self.rows):]]
            final = STOPPED
        except MapdlUnavailable as exc:
            self.error, final = str(exc), FAILED
        except Exception as exc:  # noqa: BLE001 — shown to the user, never crashes the server
            self.error, final = f"Beklenmeyen hata: {type(exc).__name__}: {exc}", FAILED
        self._ended()
        with self._lock:
            self.state = final

    def refine(self, mapdl_factory) -> None:
        """One more mesh for the last study's cases that offer it (runner.refine_study), in the background."""
        with self._lock:
            if self.busy:
                raise RuntimeError(BUSY_MSG)
            last = self._last
            n = sum(r.can_refine for r in last["results"]) if last else 0
            if n == 0:
                raise RuntimeError(NOTHING_MSG)
            self._stop.clear()
            self.state, self.mode, self.n, self.i, self.error = OPENING, "refine", n, 0, None
            self._thread = threading.Thread(target=self._refine, args=(last, mapdl_factory), daemon=True)
            self._thread.start()

    def _refine(self, last, mapdl_factory):
        def factory():
            m = mapdl_factory()
            if self._stop.is_set():  # stopped while ANSYS was opening: nothing changed yet
                runner._close(m)
                raise StopRequested()
            with self._lock:
                self.state = SOLVING
            return m

        def on_update(results, folder):
            with self._lock:
                self.rows = [case_json(r) for r in results]
                self.i += 1
                more = self.i < self.n
            if self._stop.is_set() and more:
                raise StopRequested()

        results = last["results"]
        try:
            runner.refine_study(last["template"], last["cases"], results, last["folder"], mapdl_factory=factory,
                                meta=last["meta"], on_update=on_update)
            final = DONE
        except StopRequested:
            final = STOPPED
        except MapdlUnavailable as exc:
            self.error, final = str(exc), FAILED
        except Exception as exc:  # noqa: BLE001 — shown to the user, never crashes the server
            self.error, final = f"Beklenmeyen hata: {type(exc).__name__}: {exc}", FAILED
        if final == DONE and any(r.message == runner.REFINE_DIED_MSG for r in results):
            self.error = "ANSYS kapandı; sıklaştırılamayan durumlar önceki ağdaki sonuçlarıyla kaldı."
            final = FAILED
        self._ended()
        with self._lock:
            self.rows = [case_json(r) for r in results]  # every case, refined or kept on its previous mesh
            self.state = final

    def task(self, mode: str, folder: str, work, mapdl_factory, on_end=None) -> None:
        """Something more from the finished study in `folder`, while that is the one on screen, in the background: `work(mapdl, tell)`; its rows stay as they are.
        `tell(stage)` says how far it is; what `work` returns is merged into the status."""
        with self._lock:
            if self.busy:
                raise RuntimeError(BUSY_MSG)
            if self.folder != folder:  # another run was opened meanwhile
                raise RuntimeError(OTHER_MSG)
            self._stop.clear()
            self.state, self.mode, self.stage, self.error = OPENING, mode, None, None
            self._thread = threading.Thread(target=self._task, args=(work, mapdl_factory, on_end), daemon=True)
            self._thread.start()

    def _task(self, work, mapdl_factory, on_end):
        def tell(stage):
            with self._lock:
                self.state, self.stage = SOLVING, stage

        m = None
        try:
            m = mapdl_factory()
            if self._stop.is_set():
                raise StopRequested()
            more = work(m, tell)
            with self._lock:
                self.extra = {**self.extra, **more}
            final = DONE
        except StopRequested:
            final = STOPPED
        except (MapdlUnavailable, CaseError) as exc:
            self.error, final = str(exc), FAILED
        except Exception as exc:  # noqa: BLE001 — shown to the user, never crashes the server
            self.error, final = (runner.DIED_MSG if runner._died(exc) else f"Beklenmeyen hata: {type(exc).__name__}: {exc}"), FAILED
        finally:
            if m is not None:
                runner._close(m)
            if on_end:
                on_end()
        with self._lock:
            self.state = final

    def _ended(self) -> None:
        if self._on_end:
            self._on_end()

    @property
    def stop_asked(self) -> bool:
        return self._stop.is_set()

    def stop(self) -> None:
        if self.busy:
            self._stop.set()

    def wait(self, timeout: float | None = None) -> None:
        if self._thread is not None:
            self._thread.join(timeout)

    _VIEW = ("state", "mode", "stage", "n", "i", "rows", "folder", "error", "template", "extra", "_last")

    def show_old(self, st: dict, label: str) -> None:
        """Show a finished run rebuilt from its folder (history.load_run); the latest run is kept for back()."""
        with self._lock:
            if self.busy:
                raise RuntimeError(BUSY_MSG)
            if self.old is None:
                self._saved = {k: getattr(self, k) for k in self._VIEW}
            self.state, self.mode, self.stage, self.error = DONE, "solve", None, None
            self.n = self.i = len(st["rows"])
            self.rows, self.folder, self.template = list(st["rows"]), st["folder"], st["template"]
            self.extra = {k: st[k] for k in ("test_curve", "test_curves", "specimen_curves", "fracture", "inputs", "part", "beyond", "live", "doctor", "many") if k in st}
            self._last, self.old = None, label

    def back(self) -> None:
        """Son çözüme dön: the run that was shown before the old one."""
        with self._lock:
            if self.busy:
                raise RuntimeError(BUSY_MSG)
            if self.old is None or self._saved is None:
                raise RuntimeError(NO_OLD_MSG)
            for k, v in self._saved.items():
                setattr(self, k, v)
            self.old, self._saved = None, None

    def status(self) -> dict:
        with self._lock:
            return {"state": self.state, "i": self.i, "n": self.n, "rows": list(self.rows),
                    "folder": self.folder, "error": self.error, "template": self.template,
                    "stopping": self._stop.is_set() and self.busy, "mode": self.mode, "stage": self.stage, "old": self.old,
                    **self.extra}
