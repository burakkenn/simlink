"""Flat (sheet, ASTM E8 type) tensile specimen: 3D, one eighth, large-strain plasticity, run past the force peak.

Everything after the model is built — load steps, trimming the curve, `run_to`, the test comparison — is the
round tensile template's; only the geometry, the mesh, the force on the full section and the pictures differ.
"""
from __future__ import annotations

import math

from simlink.materials import COLS, Material
from simlink.sweep import ParamSpec
from simlink.templates.base import at_least
from simlink.templates.tensile import TensileTemplate

TENSILE_KEYS = ("tensile", "flat")  # templates that pull a smooth specimen: test comparison, ters çözüm
LAYERS = 3  # elements through the half thickness on the coarsest mesh (the neck also thins the sheet)
ACROSS = 12  # elements across the half width on the coarsest mesh
ASPECT = 3.0  # thickness layer / in-plane brick edge, at most (thick bars; a thin sheet's bricks stay flat)
REFINE = 2 ** 0.5  # element size ratio between mesh steps: halving costs ~8× in 3D


def mesh_plan(p: dict, level: int) -> tuple[float, int]:
    """(in-plane element size, layers through the half thickness) for this mesh step.

    The planform mesh follows the width, the layers follow the thickness, so a thin sheet does not get a
    planform mesh many times finer (and an hour-long solve) and a thick bar still has bricks of sane shape."""
    f = REFINE ** level
    h = p["W"] / 2 / ACROSS / f
    layers = max(round(LAYERS * f), math.ceil(p["t"] / 2 / (ASPECT * h) - 1e-9))
    return h, layers

EXPLANATION = """
**Ne çözülüyor?** Yassı (levha) bir çekme numunesi, laboratuvardaki çekme testi gibi yavaş yavaş
uzatılıyor. Çıktı kuvvet–uzama eğrisi; malzemeyi bir çekme testi dosyasından yüklediysen bu eğri testle karşılaştırılır.

**Model nasıl kuruluyor?**
- Yassı numune bir eksen etrafında dönen şekil değil: çekince genişliği ve kalınlığı farklı incelir, boyun
  hem enden hem kalınlıktan oluşur. Bu yüzden model **3B**. Numune genişlikte, boyda ve kalınlıkta simetrik
  olduğu için **sekizde biri** çiziliyor; üç simetri düzlemi gerisini tamamlıyor.
- Elemanlar katı tuğla elemanlar (**SOLID185**, artırılmış gerinimli; 20 düğümlü SOLID186 ile hemen hemen
  aynı tepe kuvvetini daha hızlı verir); kalınlığın yarısında en az 3 katman var, boyun kalınlıkta da görünebilsin diye.
- Ortada genişliği biraz daha dar bir "kusur" var (varsayılan %0,1, "Orta kusur" kutusundan değişir); boyun verme
  gerçek numunede olduğu gibi ortada başlasın diye.
- Malzeme: Malzeme adımının çok-doğrulu pekleşme tablosu (MISO), **büyük şekil değiştirme** açık (NLGEOM).
- Yükleme **yer değiştirme kontrollü**: tutucu ucu adım adım çekiliyor; eğri, kuvvetin tepe değerinin
  %98'inin altına indiği ilk noktada bitiyor. "Çatlak başlangıcı" açıkken ve ters çözümde daha uzağa çekilir.
- Uzama, laboratuvardaki ekstensometre gibi L0 ölçü boyu üzerinden ölçülüyor.

**Kontroller:** Elastik bölgede kuvvet, el hesabı F = E·W·t·ΔL/L0 ile karşılaştırılır;
test eğrisi varsa iki eğri akma ile UTS arasında karşılaştırılır.
""".strip()


class FlatTensileTemplate(TensileTemplate):
    mesh_dim = 3
    key = "flat"
    title = "Yassı çekme numunesi"
    explanation_md = EXPLANATION
    params = [
        ParamSpec("W", "Ölçü bölgesi genişliği W", "mm", 12.5, 3.0, 40.0),
        ParamSpec("t", "Kalınlık t", "mm", 3, 0.5, 20.0),
        ParamSpec("L0", "Ölçü boyu L0", "mm", 50, 10, 200),
        ParamSpec("Lc", "İnce bölge boyu Lc", "mm", 57, 10, 250),
        ParamSpec("R", "Geçiş yarıçapı R", "mm", 12.5, 1, 50),
        ParamSpec("Wg", "Tutucu genişliği Wg", "mm", 20, 5, 80),
        ParamSpec("defect", "Orta kusur (0,001 = ortası %0,1 daha dar)", "-", 0.001, 0.0, 0.01),
    ]
    reference_label = "elastik el hesabı E·W·t·ΔL/L₀"
    FORCE_SCALE = 4.0  # a quarter of the cross-section is modelled
    PICTURE_LAYOUT = {"mirror": ("x", "y", "z"), "solid": True}
    SCENE_LAYOUT = {"shape": "solid", "mirror": ("x", "y", "z")}

    def validate(self, p: dict) -> str | None:
        if min(p["W"], p["t"], p["L0"], p["R"]) <= 0:
            return "Geçersiz: W, t, L0 ve R sıfırdan büyük olmalı."
        if p["Lc"] < p["L0"]:
            return f"Geçersiz: ince bölge (Lc={p['Lc']:g}) ölçü boyundan (L0={p['L0']:g}) kısa olamaz."
        if p["Lc"] - p["L0"] < p["W"] / 6:
            return (f"Geçersiz: ince bölge (Lc={p['Lc']:g}) ölçü boyundan (L0={p['L0']:g}) en az "
                    f"{at_least(p['W'] / 6)} mm uzun olmalı; yoksa ölçü noktası geçiş bölgesine çok yakın kalır.")
        if p["Wg"] <= p["W"]:
            return "Geçersiz: tutucu genişliği Wg, ölçü genişliği W'den büyük olmalı."
        if (p["Wg"] - p["W"]) / 2 > p["R"] + 1e-9:
            return (f"Geçersiz: geçiş yarıçapı R={p['R']:g}, tutucuya ulaşmak için en az (Wg − W)/2 = "
                    f"{(p['Wg'] - p['W']) / 2:g} mm olmalı; yoksa omuzda yay yerine çentik oluşur.")
        if not 0 <= p["defect"] <= 0.01:
            return "Geçersiz: kusur 0 ile 0,01 (%1) arasında olmalı."
        return None

    @staticmethod
    def area(p: dict) -> float:
        return float(p["W"] * p["t"])

    def _place(self, p, spot) -> str:
        x, y, z = spot[0] / (p["W"] / 2), spot[1], spot[2] / (p["t"] / 2)
        section = self._section_name(y, p["W"] / 2)
        if max(x, z) > 0.9:
            return f"{section} " + ("köşesi" if min(x, z) > 0.9 else "kenarı (yan yüzey)" if x > 0.9 else "ön yüzeyi")
        return f"{section} " + ("merkezi (içeride)" if max(x, z) < 0.15 else "içi")

    def _build(self, m, p, level):
        """x: half width, y: half length, z: half thickness; symmetry planes x=0, y=0, z=0."""
        W, t, L0, Lc, R, Wg, dfc = (float(p[k]) for k in ("W", "t", "L0", "Lc", "R", "Wg", "defect"))
        r, rg, r0 = W / 2, Wg / 2, W / 2 * (1 - dfc)
        hc, ytop = Lc / 2, Lc / 2 + max(R, rg - r) + Wg
        h, layers = mesh_plan(p, level)
        mat = self.material
        m.clear()
        m.prep7()
        m.et(1, "MESH200")
        m.keyopt(1, 1, 6)  # 4-node quads in 3D space: the face mesh that is extruded into the bricks
        # 8-node bricks with enhanced strain: same F_max as 20-node SOLID186 (0.02 %) in 40 % of the time
        m.et(2, "SOLID185")
        m.keyopt(2, 2, 2)
        m.mp("EX", 1, mat.E)
        m.mp("PRXY", 1, mat.nu)
        rows = list(mat.table[COLS].itertuples(index=False))
        m.tb("PLAS", 1, 1, len(rows), "MISO")
        for ep, sg in rows:
            m.tbpt("DEFI", float(ep), float(sg))
        # planform (z = 0), as the round model's half section: tapered gauge, fillet, grip
        rm = r0 + (r - r0) * (L0 / 2) / hc
        k = [m.k("", x, y) for x, y in [(0, 0), (r0, 0), (rm, L0 / 2), (0, L0 / 2), (r, hc), (0, hc)]]
        a1 = m.a(k[0], k[1], k[2], k[3])
        a2 = m.a(k[3], k[2], k[4], k[5])
        a_box = m.rectng(0, rg, hc, ytop)
        a_cut = m.cyl4(r + R, hc, R)
        m.asba(a_box, a_cut)
        m.aglue("ALL")
        m.esize(h)
        m.type(1)
        m.mshape(0, "2D")
        m.mshkey(1)  # regular quads in the gauge, where the neck forms
        m.asel("S", "AREA", "", a1, a2, a2 - a1)
        m.amesh("ALL")
        m.mshkey(0)
        m.asel("INVE")
        m.amesh("ALL")
        m.allsel()
        # extrude the face mesh through the half thickness
        m.type(2)
        m.mat(1)
        m.extopt("ESIZE", layers, 0)
        m.extopt("ACLEAR", 1)  # drop the MESH200 faces once the solids exist
        m.vext("ALL", "", "", 0, 0, t / 2)
        m.allsel()
        for axis, dof in (("Y", "UY"), ("X", "UX"), ("Z", "UZ")):
            m.nsel("S", "LOC", axis, 0)
            m.d("ALL", dof, 0)
        m.allsel()
        return hc, ytop


def make_flat(material: Material, run_to: float | None = None) -> FlatTensileTemplate:
    return FlatTensileTemplate(material, run_to)
