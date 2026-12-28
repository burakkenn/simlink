"""Units read from column names such as 'Load (kN)', 'Kraft [kN]' or 'Load ((kN))'."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

Kind = Literal["force", "stress", "length", "strain"]


@dataclass(frozen=True)
class Unit:
    kind: Kind
    factor: float  # to N, MPa, mm, or strain as a fraction
    label: str


_TABLE: dict[str, tuple[Kind, float]] = {
    "n": ("force", 1.0), "kn": ("force", 1000.0), "lbf": ("force", 4.448222), "kgf": ("force", 9.80665),
    "mpa": ("stress", 1.0), "n/mm²": ("stress", 1.0), "n/mm2": ("stress", 1.0), "n/mm^2": ("stress", 1.0),
    "gpa": ("stress", 1000.0), "kpa": ("stress", 1e-3), "pa": ("stress", 1e-6),
    "ksi": ("stress", 6.894757), "psi": ("stress", 6.894757e-3),
    "mm": ("length", 1.0), "m": ("length", 1000.0), "µm": ("length", 1e-3), "μm": ("length", 1e-3),
    "um": ("length", 1e-3), "in": ("length", 25.4), "inch": ("length", 25.4),
    "%": ("strain", 0.01), "mm/mm": ("strain", 1.0), "m/m": ("strain", 1.0), "in/in": ("strain", 1.0),
    "-": ("strain", 1.0), "µε": ("strain", 1e-6), "με": ("strain", 1e-6), "microstrain": ("strain", 1e-6),
}

_BRACKET = re.compile(r"[\(\[]+\s*([^()\[\]]+?)\s*[\)\]]+\s*$")


def low(text) -> str:
    """Lower case, also of a Turkish capital with its dot ("GERİNİM"), which Python would turn into two characters."""
    return str(text).replace("İ", "i").lower()


def column_unit(name: str) -> Unit | None:
    """The unit in the last bracket of a column name, or None if there is none we know."""
    m = _BRACKET.search(re.sub(r"\s*\(\d+\)$", "", str(name)))  # "Load (kN) (2)": the second column of that name
    if not m:
        return None
    raw = m.group(1).strip()
    hit = _TABLE.get(raw.lower().replace(" ", ""))
    return Unit(hit[0], hit[1], raw) if hit else None
