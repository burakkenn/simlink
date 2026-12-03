"""Shared template interface: every analysis template (plate, tensile, ...) looks like this."""
from __future__ import annotations

from typing import Protocol

from simlink.sweep import ParamSpec


class ConvergenceError(RuntimeError):
    """Solver did not converge; `outputs` holds whatever was computed before it stopped."""

    def __init__(self, message: str, outputs: dict | None = None):
        super().__init__(message)
        self.outputs = outputs or {}


class Template(Protocol):
    key: str
    title: str
    explanation_md: str
    params: list[ParamSpec]
    main_output: str
    tolerance: float
    # optional: `reference_output` names the output compared to reference(); defaults to main_output

    def validate(self, p: dict) -> str | None: ...

    def solve(self, mapdl, p: dict, mesh_level: int) -> dict: ...

    def reference(self, p: dict) -> float | None: ...
