"""One background study at a time: runs runner.run_study in a thread, reports progress, stops."""
from __future__ import annotations

import threading

from simlink import runner
from simlink.runner import STOPPED_MSG, CaseResult
from simlink.session import MapdlUnavailable

from .serialize import case_json

IDLE, OPENING, SOLVING = "boşta", "ANSYS açılıyor", "çözülüyor"
DONE, STOPPED, FAILED = "bitti", "durduruldu", "hata"
BUSY_MSG = "Zaten bir çözüm sürüyor."


class StopRequested(Exception):
    """Raised from on_update when the user pressed Durdur; run_study then keeps finished cases."""


class Job:
    def __init__(self):
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._set(IDLE, n=0, template=None)
        self.extra: dict = {"test_curve": None}

    def _set(self, state, n=None, template=None):
        self.state = state
        if n is not None:
            self.n, self.i, self.rows, self.folder, self.error = n, 0, [], None, None
            self.template = template

    @property
    def busy(self) -> bool:
        return self.state in (OPENING, SOLVING)

    def start(self, template, cases: list[dict], mapdl_factory, out_root=None, extra: dict | None = None,
              meta: dict | None = None) -> None:
        with self._lock:
            if self.busy:
                raise RuntimeError(BUSY_MSG)
            self._stop.clear()
            self._set(OPENING, n=len(cases), template=template.key)
            self.extra = {"test_curve": None, **(extra or {})}
            self._thread = threading.Thread(target=self._run, args=(template, cases, mapdl_factory, out_root, meta),
                                            daemon=True)
            self._thread.start()

    def _run(self, template, cases, mapdl_factory, out_root, meta=None):
        def on_update(results, folder):
            with self._lock:
                self.rows = [case_json(r) for r in results]
                self.folder, self.i, self.state = str(folder), len(results), SOLVING
            if self._stop.is_set() and len(results) < len(cases):
                raise StopRequested()

        try:
            runner.run_study(template, cases, mapdl_factory=mapdl_factory, out_root=out_root,
                             on_update=on_update, meta=meta)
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
        with self._lock:
            self.state = final

    def stop(self) -> None:
        if self.busy:
            self._stop.set()

    def wait(self, timeout: float | None = None) -> None:
        if self._thread is not None:
            self._thread.join(timeout)

    def status(self) -> dict:
        with self._lock:
            return {"state": self.state, "i": self.i, "n": self.n, "rows": list(self.rows),
                    "folder": self.folder, "error": self.error, "template": self.template,
                    "stopping": self._stop.is_set() and self.busy, **self.extra}
