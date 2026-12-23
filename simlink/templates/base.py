"""Shared template interface: every analysis template (plate, tensile, ...) looks like this."""
from __future__ import annotations

import math
from typing import Protocol

from simlink.sweep import ParamSpec


class ConvergenceError(RuntimeError):
    """Solver did not converge; `outputs` holds whatever was computed before it stopped."""

    def __init__(self, message: str, outputs: dict | None = None):
        super().__init__(message)
        self.outputs = outputs or {}


class CaseError(RuntimeError):
    """Why a case has no result, already in words for the user."""


class TargetNotReached(ConvergenceError):
    """The solver converged, but the specimen was not pulled as far as asked; the curve is a partial one."""


def at_least(v: float) -> str:
    """A minimum for a message, rounded up to 0.1: the value shown is accepted when typed in."""
    return f"{math.ceil(v * 10 - 1e-9) / 10:.1f}"


class Template(Protocol):
    key: str
    title: str
    explanation_md: str
    params: list[ParamSpec]
    main_output: str
    tolerance: float
    reference_label: str  # what reference() is, as the results table explains it
    # optional: `can_mesh(level)`, asked before a finer mesh is solved, and `room_for_more(mesh)`, before one is offered
    # optional: `reference_output` names the output compared to reference(); defaults to main_output

    def validate(self, p: dict) -> str | None: ...

    def solve(self, mapdl, p: dict, mesh_level: int) -> dict: ...

    def reference(self, p: dict) -> float | None: ...
