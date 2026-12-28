"""Round notched tensile specimen (SNTT): the tensile model with a circumferential notch at mid-length."""
from __future__ import annotations

import math

import numpy as np

from simlink.materials import COLS
from simlink.sweep import ParamSpec
from simlink.templates.base import TargetNotReached, at_least
from simlink.templates.tensile import TensileTemplate

KEEP = 0.9  # a test counts as "not yet breaking" while its force stays above 90 % of its peak

EXPLANATION = """
**Ne çözülüyor?** Ortasında çepeçevre bir çentik olan yuvarlak çekme numunesi yavaş yavaş
uzatılıyor. Çıktı kuvvet–uzama eğrisi; bunu yüklediğin çentikli test eğrileriyle karşılaştırıyoruz.

**Model nasıl kuruluyor?**
- Çekme numunesiyle aynı: **eksenel simetri** (PLANE183), boyda yarısı, Malzeme adımının pekleşme
  tablosu (MISO), **büyük şekil değiştirme** (NLGEOM), yer değiştirme kontrolü.
- Çentik: dibi d çaplı, r yarıçaplı bir yay. r çentik derinliğinden küçükse çentik **U şeklinde**
  (yuvarlak dip + düz yanaklar).
- Orta kusur yok: boyun verme zaten çentikte başlıyor.
- Uzama, laboratuvardaki ekstensometre gibi çentiğin iki yanını kapsayan **ekstensometre boyu** üzerinden.
- "Çatlak başlangıcı" kapalıyken çekme, ekstensometre boyundaki uzama "Çekme miktarı"na ulaşınca bitiyor. Bu değer
  test eğrilerinden alınıyor: kuvvetin hâlâ tepe değerinin en az %90'ı olduğu en büyük uzama. Çatlağın
  ilerlemesi ve kopma modellenmiyor.

**Kontroller:** Referans, yüklediğin test eğrilerinin tepe kuvvetlerinin ortalaması; ANSYS'in
tepe kuvveti bundan %5'ten fazla saparsa uyarı çıkar. Çentikte basit bir el hesabı yok: çubuğu
dilimlere bölen hesap çentiğin yanındaki malzemeyi de taşıyıcı sayıyor ve %10–15 yanılıyor.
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
        ParamSpec("Le", "Ekstensometre boyu", "mm", 25.4, 5.0, 100.0),
        ParamSpec("Lc", "İnce bölge boyu Lc", "mm", 76.2, 10.0, 250.0),
        ParamSpec("R", "Geçiş yarıçapı R", "mm", 6.35, 1.0, 50.0),
        ParamSpec("Dg", "Tutucu çapı Dg", "mm", 25.4, 7.0, 60.0),
        ParamSpec("pull", "Çekme miktarı (uzama)", "mm", 1.0, 0.05, 20.0),
    ]
    main_output = "F_max"
    reference_output = "F_max"  # the reference is the tests' mean peak force
    reference_label = "testlerin ortalama tepe kuvveti"
    reference_from_tests = True  # so a swept size the tests are not of gets no reference
    test_outputs = ("peak_diff_pct", "test_peak_min", "test_peak_max", "crack_diff_pct")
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
            return "Geçersiz: D, d, r ve ekstensometre boyu sıfırdan büyük olmalı."
        if p["d"] >= p["D"]:
            return f"Geçersiz: çentik dibi çapı (d={p['d']:g}) dış çaptan (D={p['D']:g}) küçük olmalı."
        w = self.half_width(p)
        if p["Le"] / 2 <= w:
            return (f"Geçersiz: ekstensometre boyu (Le={p['Le']:g}) çentiğin genişliğinden ({at_least(2 * w)} mm) "
                    "uzun olmalı; ekstensometre çentiğin iki yanına takılır.")
        if p["Lc"] / 2 < p["Le"] / 2 + p["D"] / 6 - 1e-9:
            return (f"Geçersiz: ince bölge (Lc={p['Lc']:g}) ekstensometre boyundan (Le={p['Le']:g}) en az "
                    f"{at_least(p['D'] / 3)} mm uzun olmalı.")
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

    def reference(self, p: dict) -> float | None:
        """Mean peak force of the uploaded tests; no hand formula is good enough at a notch
        (a 1D bar through the notch profile is 10–15 % too stiff: the stress does not fill the
        section next to the notch)."""
        if not self.tests:
            return None
        return float(np.mean([_peak(t) for t in self.tests]))

    # ------------------------------------------------------------ model
    def _gauge_y(self, p) -> float:
        return p["Le"] / 2

    def _half_compliance(self, p, hc, ytop) -> float:
        """∫ dz / A(z) from the notch centre to the grip end (1D bar)."""
        a_d, a_g = math.pi * p["D"] ** 2 / 4, math.pi * p["Dg"] ** 2 / 4
        return self.gauge_compliance(p) + (hc - p["Le"] / 2) / a_d + (ytop - hc) / a_g

    def _pull(self, p) -> float:
        """How far to pull: `pull`, and where the limit is read off the tests at least as far as they broke."""
        f = self.fracture
        return max([p["pull"], *(x for x, _ in f.tests)]) if f and f.find else p["pull"]

    def _steps(self, p, hc, ytop) -> tuple[float, float, float]:
        """Grip displacement: notch section at 30 % of yield, then through the knee, then past `pull`."""
        per_stress = self._a_root(p) / self.material.E * self._half_compliance(p, hc, ytop)  # u per MPa net stress
        u1 = 0.3 * self.rp * per_stress
        u_knee = 3.0 * self.rp * per_stress + u1
        rest = self._half_compliance(p, hc, ytop) - self.gauge_compliance(p)
        u2 = 0.55 * self._pull(p) + 3.0 * self.rp * self._a_root(p) / self.material.E * rest  # the bar outside stays elastic
        return u1, u_knee, max(u2, 2 * u_knee)

    def _build(self, m, p, level):
        D, d, r, Le, Lc, R, Dg = (float(p[k]) for k in ("D", "d", "r", "Le", "Lc", "R", "Dg"))
        ro, rg, h = D / 2, Dg / 2, (D - d) / 2
        hc, ytop = Lc / 2, Lc / 2 + max(R, rg - ro) + Dg
        mat = self.material
        m.clear()
        m.prep7()
        m.et(1, "PLANE183")
        m.keyopt(1, 3, 1)  # axisymmetric
        m.mp("EX", 1, mat.E)
        m.mp("PRXY", 1, mat.nu)
        rows = list(mat.table[COLS].itertuples(index=False))
        m.tb("PLAS", 1, 1, len(rows), "MISO")
        for ep, sg in rows:
            m.tbpt("DEFI", float(ep), float(sg))
        # notch half of the gauge (y 0..Le/2) minus the notch; the axis keypoint at Le/2 is the extensometer
        a1 = m.rectng(0, ro, 0, Le / 2)
        m.rectng(0, ro, Le / 2, hc)
        cut = m.cyl4(d / 2 + r, 0, r)
        a1 = m.asba(a1, cut)
        if r < h - 1e-6:  # U notch: straight flanks from the round bottom out to the surface
            a1 = m.asba(a1, m.rectng(d / 2 + r, ro + 1.0, 0, r))
        a_box = m.rectng(0, rg, hc, ytop)
        if rg > ro + R + 1e-6:  # a shoulder higher than R: straight step beyond the arc
            a_box = m.asba(a_box, m.rectng(ro + R, rg, hc, hc + R))
        m.asba(a_box, m.cyl4(ro + R, hc, R))
        m.aglue("ALL")
        fine = min(D / 12, r / 4) / 2 ** level
        m.esize(D / 12 / 2 ** level)
        m.asel("S", "LOC", "Y", 0, Le / 2)
        m.aesize("ALL", fine)
        m.allsel()
        m.mshape(0, "2D")
        m.mshkey(0)
        m.amesh("ALL")
        m.nsel("S", "LOC", "Y", 0)
        m.d("ALL", "UY", 0)
        m.nsel("S", "LOC", "X", 0)
        m.d("ALL", "UX", 0)  # nodes on the axis stay on the axis
        m.allsel()
        return hc, ytop

    def _test_dl(self, p, x: float) -> float:
        return x  # the tests are already in mm over the gauge length

    def _section_radius(self, p, y: float) -> float:
        return self.radius_at(y, p)

    def _section_name(self, y: float, r: float) -> str:
        return "çentik kesitinin" if y < 0.2 * r else f"çentik ortasından {y:.1f} mm uzaktaki kesitin"

    def _finish(self, out, reached, failed):
        if not reached and not failed:  # converged, but the grip ran out before the gauge got to `pull`
            raise TargetNotReached("Çekme miktarına ulaşılamadı (tutucu yeterince çekilmedi); eğrinin "
                                      "çözülebilen kısmı kaydedildi. Çekme miktarını küçültmeyi dene.", out)
        return super()._finish(out, reached, failed)

    # ------------------------------------------------------------ outputs
    def _outputs(self, p, curve):
        c, pull = np.asarray(curve, float), self._pull(p)
        past = np.nonzero(c[:, 0] >= pull)[0]
        reached = self._at_crack or len(past) > 0
        if reached and not self._at_crack:
            i = int(past[0])
            if i > 0 and c[i, 0] > pull:
                f = float(np.interp(pull, c[i - 1:i + 1, 0], c[i - 1:i + 1, 1]))
                c = np.vstack([c[:i], [pull, f]])
            else:
                c = c[: i + 1]
        k = int(np.argmax(c[:, 1]))
        out = {"F_max": float(c[k, 1]), "dl_at_Fmax": float(c[k, 0]),
               "curve": [tuple(map(float, row)) for row in c]}
        if self.tests:
            peaks = [_peak(t) for t in self.tests]
            mean = float(np.mean(peaks))
            out.update({"peak_diff_pct": (out["F_max"] - mean) / mean * 100.0,
                        "test_peak_min": min(peaks), "test_peak_max": max(peaks)})
        return out, reached


def make_notched(material, tests=None) -> NotchedTemplate:
    return NotchedTemplate(material, tests)
