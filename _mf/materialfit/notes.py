"""Typed notes and input errors shared by the core, the API and the UI."""
from __future__ import annotations

from typing import Literal

Kind = Literal["bilgi", "uyarı"]
Area = Literal["genel", "uzatma", "E_sabit"]  # E_sabit: the screen shows it in its own card
Field = Literal["file", "columns", "A0", "L0", "nu", "Z", "range"]


class Note(str):
    """A user-facing message that is still a plain str (substring tests keep working)."""

    kind: Kind
    area: Area

    def __new__(cls, text: str, kind: Kind = "uyarı", area: Area = "genel"):
        obj = super().__new__(cls, text)
        obj.kind = kind
        obj.area = area
        return obj


def dec(v: float, fmt: str) -> str:
    """A number inside a Turkish message: decimal comma. i18n turns it into a point for English ({~name})."""
    return format(v, fmt).replace(".", ",")


class InputError(ValueError):
    """Bad user input; `field` names the input the UI should highlight."""

    def __init__(self, message: str, field: Field):
        super().__init__(message)
        self.field = field
