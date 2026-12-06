"""Round notched tensile specimen (SNTT): the tensile model with a circumferential notch at mid-length."""
from __future__ import annotations

import math

import numpy as np

from simlink.sweep import ParamSpec
from simlink.templates.tensile import TensileTemplate

KEEP = 0.9  # a test counts as "not yet breaking" while its force stays above 90 % of its peak

EXPLANATION = """
**Ne çözülüyor?** Ortasında çepeçevre bir çentik olan yuvarlak çekme numunesi yavaş yavaş
uzatılıyor. Çıktı kuvvet–uzama eğrisi; bunu yüklediğin çentikli test eğrileriyle karşılaştırıyoruz.

**Model nasıl kuruluyor?**
- Çekme numunesiyle aynı: **eksenel simetri** (PLANE183), boyda yarısı, MaterialFit'in sertleşme
  tablosu (MISO), **büyük şekil değiştirme** (NLGEOM), deplasman kontrolü.
- Çentik: dibi d çaplı, r yarıçaplı bir yay. r çentik derinliğinden küçükse çentik **U şeklinde**
  (yuvarlak dip + düz yanaklar).
- Orta kusur yok: boyun verme zaten çentikte başlıyor.
- Uzama, laboratuvardaki ekstensometre gibi çentiğin iki yanını kapsayan **ölçüm boyu** üzerinden.
- Kopma modellenmiyor. Çekme, ölçüm boyundaki uzama "Çekme miktarı"na ulaşınca bitiyor; bu değer
  test eğrilerinden, numune kopmaya başlamadan önceki son uzama olarak alınıyor.

**Kontroller:** Elastik bölgede kuvvet, ölçüm boyunu çentik profiliyle ince dilimlere bölen el
hesabıyla karşılaştırılır (kaba bir hesap, %5 tolerans). Tepe kuvveti test eğrilerinin tepe
kuvvetleriyle karşılaştırılır.
""".strip()


def _peak(test: dict) -> float:
    return max(float(f) for _, f in test["points"])


def pull_from_tests(tests) -> float | None:
    """Largest elongation at which a test still carries ≥ 90 % of its peak force (before it breaks)."""
    best = None
    for t in tests or []:
        pts = np.asarray(t["points"], float)
        if len(pts) == 0:
            continue
        keep = pts[pts[:, 1] >= KEEP * pts[:, 1].max(), 0]
        x = float(keep.max())
        best = x if best is None else max(best, x)
    return best


class NotchedTemplate(TensileTemplate):
    key = "notched"
    title = "Çentikli çekme"
    explanation_md = EXPLANATION
    params = [
        ParamSpec("D", "Dış çap D", "mm", 12.7, 4.0, 40.0),
        ParamSpec("d", "Çentik dibi çapı d", "mm", 6.35, 2.0, 30.0),
        ParamSpec("r", "Çentik yarıçapı r", "mm", 3.18, 0.2, 20.0),
        ParamSpec("Le", "Ölçüm boyu", "mm", 25.4, 5.0, 100.0),
        ParamSpec("Lc", "İnce bölge boyu Lc", "mm", 76.2, 10.0, 250.0),
        ParamSpec("R", "Geçiş yarıçapı R", "mm", 6.35, 1.0, 50.0),
        ParamSpec("Dg", "Tutucu çapı Dg", "mm", 25.4, 7.0, 60.0),
        ParamSpec("pull", "Çekme miktarı (uzama)", "mm", 1.0, 0.05, 20.0),
    ]
    main_output = "F_max"
    reference_output = "F_elastic"
    tolerance = 0.05

    def __init__(self, material, tests: list[dict] | None = None):
        super().__init__(material)
        self.tests = list(tests or [])

    # ------------------------------------------------------------ geometry
    @staticmethod
    def half_width(p) -> float:
        """Half the notch's axial width at the outer surface."""
        h, r = (p["D"] - p["d"]) / 2, p["r"]
        return r if r <= h else math.sqrt(r ** 2 - (r - h) ** 2)

    def radius_at(self, z: float, p) -> float:
        """Section radius at axial distance z from the notch centre."""
        if abs(z) >= self.half_width(p):
            return p["D"] / 2
        return p["d"] / 2 + p["r"] - math.sqrt(p["r"] ** 2 - z ** 2)

    def gauge_compliance(self, p) -> float:
        """∫ dz / A(z) over half the gauge (1D bar through the notch profile)."""
        z = np.linspace(0.0, p["Le"] / 2, 2001)
        a = np.array([math.pi * self.radius_at(x, p) ** 2 for x in z])
        return float(np.trapezoid(1.0 / a, z))

    def validate(self, p: dict) -> str | None:
        if p["D"] <= 0 or p["d"] <= 0 or p["r"] <= 0 or p["Le"] <= 0:
            return "Geçersiz: D, d, r ve ölçüm boyu sıfırdan büyük olmalı."
        if p["d"] >= p["D"]:
            return f"Geçersiz: çentik dibi çapı (d={p['d']:g}) dış çaptan (D={p['D']:g}) küçük olmalı."
        w = self.half_width(p)
        if p["Le"] / 2 <= w:
            return (f"Geçersiz: ölçüm boyu (Le={p['Le']:g}) çentiğin genişliğinden ({2 * w:.1f} mm) "
                    "uzun olmalı; ekstensometre çentiğin iki yanına takılır.")
        if p["Lc"] / 2 < p["Le"] / 2 + p["D"] / 6:
            return (f"Geçersiz: ince bölge (Lc={p['Lc']:g}) ölçüm boyundan (Le={p['Le']:g}) en az "
                    f"{p['D'] / 3:.1f} mm uzun olmalı.")
        if p["Dg"] <= p["D"]:
            return "Geçersiz: tutucu çapı Dg, dış çap D'den büyük olmalı."
        if p["R"] <= 0:
            return "Geçersiz: geçiş yarıçapı R sıfırdan büyük olmalı."
        if p["pull"] <= 0:
            return "Geçersiz: çekme miktarı sıfırdan büyük olmalı."
        return None

    # ------------------------------------------------------------ reference
    def _a_root(self, p):
        return math.pi * p["d"] ** 2 / 4

    def _dl_ref(self, p):
        """Gauge elongation at which the notch section carries 20 % of yield (well elastic)."""
        return 0.2 * self.rp * self._a_root(p) / self.material.E * 2 * self.gauge_compliance(p)

    def reference(self, p: dict) -> float | None:
        return self.material.E * self._dl_ref(p) / (2 * self.gauge_compliance(p))

    # ------------------------------------------------------------ outputs
    def _outputs(self, p, curve):
        c = np.asarray(curve, float)
        past = np.nonzero(c[:, 0] >= p["pull"])[0]
        reached = len(past) > 0
        if reached:
            i = int(past[0])
            if i > 0 and c[i, 0] > p["pull"]:
                f = float(np.interp(p["pull"], c[i - 1:i + 1, 0], c[i - 1:i + 1, 1]))
                c = np.vstack([c[:i], [p["pull"], f]])
            else:
                c = c[: i + 1]
        k = int(np.argmax(c[:, 1]))
        out = {"F_max": float(c[k, 1]), "dl_at_Fmax": float(c[k, 0]),
               "F_elastic": float(np.interp(self._dl_ref(p), c[:, 0], c[:, 1])),
               "curve": [tuple(map(float, row)) for row in c]}
        if self.tests:
            peaks = [_peak(t) for t in self.tests]
            mean = float(np.mean(peaks))
            out.update({"peak_diff_pct": (out["F_max"] - mean) / mean * 100.0,
                        "test_peak_min": min(peaks), "test_peak_max": max(peaks)})
        return out, reached


def make_notched(material, tests=None) -> NotchedTemplate:
    return NotchedTemplate(material, tests)
