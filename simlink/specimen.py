"""The tested specimen (entered once in the material card) and which template boxes it fills.

prefill() is the single place that says "this test value goes into that template parameter";
a new template adds its own mapping here.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, fields
from typing import Literal

MISSING = "varsayılan — testte yok"
FLAT = "varsayılan — test yassı"
ROUND = "varsayılan — test yuvarlak"

# the card's names of the fields, for messages
LABELS = {"D": "çap D", "width": "genişlik", "thickness": "kalınlık", "L0": "ölçü boyu L₀", "Lc": "ince bölge Lc",
          "R": "geçiş R"}

# (template box, Specimen field, shape the box belongs to or None if both); `defect` is a model setting
TENSILE_SPECIMEN = (("D", "D", "round"), ("L0", "L0", None), ("Lc", "Lc", None), ("R", "R", None),
                    ("Dg", "Dg", "round"))
FLAT_SPECIMEN = (("W", "width", "flat"), ("t", "thickness", "flat"), ("L0", "L0", None), ("Lc", "Lc", None),
                 ("R", "R", None), ("Wg", "Dg", "flat"))  # Specimen.Dg holds the grip size of either shape


@dataclass
class Specimen:
    shape: Literal["round", "flat"] = "round"
    D: float | None = None  # mm, round
    width: float | None = None  # mm, flat
    thickness: float | None = None  # mm, flat
    L0: float | None = None  # gauge length, mm
    Lc: float | None = None  # parallel length, mm
    R: float | None = None  # transition radius, mm
    Dg: float | None = None  # grip diameter, mm

    def area(self) -> float | None:
        if self.shape == "round":
            return math.pi * self.D ** 2 / 4 if self.D else None
        return self.width * self.thickness if self.width and self.thickness else None

    def validate(self) -> str | None:
        for f in fields(self):
            v = getattr(self, f.name)
            if f.name != "shape" and v is not None and v <= 0:
                grip = "tutucu çapı Dg" if self.shape == "round" else "tutucu genişliği"
                return f"Numune bilgisi: {LABELS.get(f.name, grip)} sıfırdan büyük olmalı."
        return None


@dataclass
class Notch:
    """The notched specimen of the comparison test (Karşılaştırma testi card), mm."""
    D: float | None = None
    d: float | None = None
    r: float | None = None
    Le: float | None = None


NOTCH_FILLS = ("D", "d", "r", "Le")
NOTCH_DEFAULTED = ("Lc", "R", "Dg")  # never in the comparison card: always template defaults


def prefill_notched(notch: Notch | None, pull: float | None) -> tuple[dict[str, float], dict[str, str]]:
    """Notched template boxes from the comparison card; nothing at all when the card is empty."""
    if notch is None and pull is None:
        return {}, {}
    fills: dict[str, float] = {}
    missing: dict[str, str] = {}
    for name in NOTCH_FILLS:
        v = getattr(notch, name) if notch is not None else None
        if v is None:
            missing[name] = MISSING
        else:
            fills[name] = v
    if pull is None:
        missing["pull"] = MISSING
    else:
        fills["pull"] = pull
    for name in NOTCH_DEFAULTED:
        missing[name] = MISSING
    return fills, missing


def prefill(template_key: str, specimen: Specimen | None, E: float | None, nu: float | None
            ) -> tuple[dict[str, float], dict[str, str]]:
    """(values to put into the template's boxes, reason for each specimen box left at its default)."""
    fills: dict[str, float] = {}
    missing: dict[str, str] = {}
    if template_key == "plate":
        if E is not None:
            fills["E"] = E
        if nu is not None:
            fills["nu"] = nu
    elif template_key in ("tensile", "flat") and specimen is not None:
        boxes, other = (TENSILE_SPECIMEN, FLAT) if template_key == "tensile" else (FLAT_SPECIMEN, ROUND)
        for name, attr, shape in boxes:
            if shape is not None and specimen.shape != shape:
                missing[name] = other  # the test's size of the other shape says nothing about this box
                continue
            v = getattr(specimen, attr)
            if v is None:
                missing[name] = MISSING
            else:
                fills[name] = v
    return fills, missing
