"""Round tensile specimen: axisymmetric, large-strain plasticity, run past the force peak."""
from __future__ import annotations

import numpy as np

from simlink import fracture, pictures, scene3d
from simlink.materials import COLS, Material
from simlink.references import elastic_force
from simlink.sweep import ParamSpec
from simlink.templates.base import ConvergenceError, TargetNotReached, at_least

DROP = 0.98  # curve ends once F falls below 98 % of the peak
RUN_TO_MARGIN = 1.05  # run_to mode: curve ends 5 % past the target strain
CRACK_STEP = 0.35  # each extra load step towards ε_f, as a share of the grip travel so far planned
MAX_CRACK_STEPS = 10
CRACK_MARGIN = 1.01  # stop pulling a little past ε_f, so the crack lies inside the curve

EXPLANATION = """
**Ne çözülüyor?** Yuvarlak bir çekme numunesi, laboratuvardaki çekme testi gibi
yavaş yavaş uzatılıyor. Çıktı kuvvet–uzama eğrisi; malzemeyi bir çekme testi dosyasından
yüklediysen bu eğri testle karşılaştırılır.

**Model nasıl kuruluyor?**
- Numune bir eksen etrafında dönen şekil olduğu için sadece yarım kesiti çiziliyor
  (**eksenel simetri**, PLANE183). Boyda da yarısı modelleniyor: ortada simetri sınır koşulu var.
- Ortada çapı biraz daha ince bir "kusur" var (varsayılan %0,1, "Orta kusur" kutusundan değişir);
  boyun verme (necking) gerçek numunede olduğu gibi ortada başlasın diye.
- Malzeme: Malzeme adımının çok-doğrulu pekleşme tablosu (MISO), **büyük şekil değiştirme**
  açık (NLGEOM), yani numune incelirken geometri güncelleniyor.
- Yükleme **yer değiştirme kontrollü**: tutucu ucu adım adım çekiliyor; eğri, kuvvetin tepe değerinin
  %98'inin altına indiği ilk noktada bitiyor. "Çatlak başlangıcı" açıkken ve ters çözümde daha uzağa çekilir.
- Uzama, laboratuvardaki ekstensometre gibi L0 ölçü boyu üzerinden ölçülüyor.

**Kontroller:** Elastik bölgede kuvvet, el hesabı F = E·A0·ΔL/L0 ile karşılaştırılır;
test eğrisi varsa iki eğri akma ile UTS arasında karşılaştırılır.
""".strip()


def _uniform_elongation(m: Material) -> float:
    """Engineering strain at UTS: from the test curve, else Considère on the hardening table."""
    if m.eng_strain is not None:
        return float(m.eng_strain[int(np.argmax(m.eng_stress))])
    ep, s = m.table[COLS[0]].to_numpy(float), m.table[COLS[1]].to_numpy(float)
    et = ep + s / m.E
    slope = np.diff(s) / np.diff(et)
    k = np.nonzero(slope <= s[1:])[0]
    k = k[k >= int(np.argmax(s * np.exp(-et))) - 1]  # a yield plateau is flat too: only at the highest force
    eu = et[k[0] + 1] if len(k) else et[-1]
    return float(np.expm1(eu))


def compare_to_test(eng_curve, material: Material) -> dict:
    """Simulated vs test engineering curve, between yield and the test's UTS, as far as both curves go.

    uts_diff_pct only when the simulation has a peak to compare: its force fell again, or it went past the
    strain of the test's UTS. Empty if there is no test curve or it never reaches the yield stress."""
    if material.eng_strain is None or len(eng_curve) < 2:
        return {}
    se, ss = np.asarray(eng_curve, float).T
    te, ts = np.asarray(material.eng_strain, float), np.asarray(material.eng_stress, float)
    i_uts = int(np.argmax(ts))
    rp = float(material.table[COLS[1]].iloc[0])
    yielded = np.nonzero(ts >= rp)[0]
    if not len(yielded):
        return {}
    sel = np.arange(int(yielded[0]), i_uts + 1)
    sel = sel[te[sel] <= se.max()]
    if len(sel) == 0:
        return {}
    sim = np.interp(te[sel], se, ss)
    out = {"max_diff_pct": float(np.max(np.abs(sim - ts[sel]) / ts[sel]) * 100.0)}
    if int(np.argmax(ss)) < len(ss) - 1 or se.max() >= te[i_uts]:
        out["uts_diff_pct"] = float((ss.max() - ts[i_uts]) / ts[i_uts] * 100.0)
    return out


def picture_set_for(sets: list, n_kept: int) -> int:
    """Result set of the last curve point the study kept (the moment the curve ends)."""
    s = sets[n_kept - 1] if 0 < n_kept <= len(sets) else None
    return s if s is not None else next(x for x in reversed(sets) if x is not None)


class TensileTemplate:
    key = "tensile"
    title = "Yuvarlak çekme numunesi"
    explanation_md = EXPLANATION
    params = [
        ParamSpec("D", "Ölçü bölgesi çapı D", "mm", 12.5, 6.0, 20.0),
        ParamSpec("L0", "Ölçü boyu L0", "mm", 50, 10, 200),
        ParamSpec("Lc", "İnce bölge boyu Lc", "mm", 60, 10, 250),
        ParamSpec("R", "Geçiş yarıçapı R", "mm", 10, 1, 50),
        ParamSpec("Dg", "Tutucu çapı Dg", "mm", 20, 7, 40),
        ParamSpec("defect", "Orta kusur (0,001 = ortası %0,1 daha ince)", "-", 0.001, 0.0, 0.01),
    ]
    main_output = "F_max"
    reference_output = "F_elastic"
    reference_label = "elastik el hesabı E·A₀·ΔL/L₀"
    test_outputs = ("max_diff_pct", "uts_diff_pct", "crack_diff_pct")  # from the material's test curve: only at the test's size
    tolerance = 0.02
    # watched on every mesh next to F_max: (key, label, unit), read at the force peak
    local_outputs = [("seqv_max", "en yüksek von Mises gerilmesi", "MPa"), ("epeq_max", "en büyük eşdeğer plastik gerinim", "")]
    mesh_dim = 2
    FORCE_SCALE = 1.0  # modelled share of the cross-section → whole specimen (axisymmetric: full 360°)
    PICTURE_LAYOUT = {"mirror": ("y",), "revolve": True}
    SCENE_LAYOUT = {"shape": "revolve", "mirror": ("y",)}

    def __init__(self, material: Material, run_to: float | None = None):
        self.material = material
        self.run_to = run_to  # engineering strain to pull to (ters çözüm); None: stop after the peak
        self.rp = float(material.table[COLS[1]].iloc[0])
        self.ag = _uniform_elongation(material)
        self.picture_set: int | None = None  # set shown by save_pictures (last solve)
        self.scene_frames: list = []  # (curve index, result set) of save_scene (last solve)
        self.scene_curve: list | None = None  # the curve they were chosen from
        self.fracture: fracture.Fracture | None = None  # Çatlak başlangıcı card; None: off, nothing changes
        self._strain_gap = False  # a plastic strain could not be read after yielding: no crack can be judged
        self._at_crack = False  # the curve given to _outputs was cut where the crack starts
        self._cracked = False  # the mesh before this one got as far as the crack

    def validate(self, p: dict) -> str | None:
        if p["D"] <= 0 or p["L0"] <= 0 or p["R"] <= 0:
            return "Geçersiz: D, L0 ve R sıfırdan büyük olmalı."
        if p["Lc"] < p["L0"]:
            return f"Geçersiz: ince bölge (Lc={p['Lc']:g}) ölçü boyundan (L0={p['L0']:g}) kısa olamaz."
        if p["Lc"] - p["L0"] < p["D"] / 6 - 1e-9:
            return (f"Geçersiz: ince bölge (Lc={p['Lc']:g}) ölçü boyundan (L0={p['L0']:g}) en az "
                    f"{at_least(p['D'] / 6)} mm uzun olmalı; yoksa ölçü noktası geçiş bölgesine çok yakın kalır.")
        if p["Dg"] <= p["D"]:
            return "Geçersiz: tutucu çapı Dg, ölçü çapı D'den büyük olmalı."
        if not 0 <= p["defect"] <= 0.01:
            return "Geçersiz: kusur 0 ile 0,01 (%1) arasında olmalı."
        return None

    def extra_inputs(self) -> dict:
        """Material goes into inputs.json so the study can be rerun with the same inputs."""
        m = self.material
        return {"material": {"E": m.E, "nu": m.nu, "source": m.source,
                             "table": m.table[COLS].values.tolist()}}

    @staticmethod
    def area(p: dict) -> float:
        """Cross-section of the gauge, mm²."""
        return float(np.pi * p["D"] ** 2 / 4)

    def _a0(self, p):
        return self.area(p)

    def _dl_ref(self, p):
        return 0.5 * self.rp / self.material.E * p["L0"]

    def reference(self, p: dict) -> float | None:
        return elastic_force(self.material.E, self._a0(p), self._dl_ref(p), p["L0"])

    # ---------------------------------------------------------------- model
    def _build(self, m, p, level):
        D, L0, Lc, R, Dg, dfc = (float(p[k]) for k in ("D", "L0", "Lc", "R", "Dg", "defect"))
        r, rg, r0 = D / 2, Dg / 2, D / 2 * (1 - dfc)
        hc, ytop = Lc / 2, Lc / 2 + max(R, rg - r) + Dg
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
        # gauge half: tapered from r0 (mid-length) to r, with axis keypoint at L0/2 for the extensometer
        rm = r0 + (r - r0) * (L0 / 2) / hc
        k = [m.k("", x, y) for x, y in [(0, 0), (r0, 0), (rm, L0 / 2), (0, L0 / 2), (r, hc), (0, hc)]]
        a1 = m.a(k[0], k[1], k[2], k[3])  # mid-length to extensometer point
        a2 = m.a(k[3], k[2], k[4], k[5])  # extensometer point to fillet start
        a_box = m.rectng(0, rg, hc, ytop)
        if rg > r + R + 1e-6:  # a shoulder higher than R: straight step beyond the arc
            a_box = m.asba(a_box, m.rectng(r + R, rg, hc, hc + R))
        a_cut = m.cyl4(r + R, hc, R)
        m.asba(a_box, a_cut)
        m.aglue("ALL")
        m.esize(D / 12 / 2 ** level)
        m.mshape(0, "2D")
        m.mshkey(1)  # regular quads in the gauge, where the neck forms
        m.asel("S", "AREA", "", a1, a2, a2 - a1)
        m.amesh("ALL")
        m.mshkey(0)
        m.asel("INVE")
        m.amesh("ALL")
        m.allsel()
        m.nsel("S", "LOC", "Y", 0)
        m.d("ALL", "UY", 0)
        m.nsel("S", "LOC", "X", 0)
        m.d("ALL", "UX", 0)  # nodes on the axis stay on the axis
        m.allsel()
        return hc, ytop

    def _post(self, m, p, ytop):
        """(ΔL, F) for every converged substep, ΔL over L0 like an extensometer."""
        m.post1()
        n_ext = m.queries.node(0, self._gauge_y(p), 0)
        m.nsel("S", "LOC", "Y", ytop)
        top = [int(n) for n in m.mesh.nnum]
        m.allsel()
        curve = [(0.0, 0.0)]
        self._sets = [None]  # result set of every curve point
        self._strain_gap = False
        self._strains, self._spots = [0.0], [None]  # with the fracture card: largest plastic strain and where
        for i in range(1, m.post_processing.nsets + 1):
            m.set(nset=i)
            if int(m.get_value("ACTIVE", 0, "SET", "SBST")) == 999999:  # unconverged debug substep
                continue
            dl = 2 * float(m.get_value("NODE", n_ext, "U", "Y"))
            f = self.FORCE_SCALE * sum(float(m.get_value("NODE", n, "RF", "FY")) for n in top)
            curve.append((dl, abs(f)))
            self._sets.append(i)
            if self.fracture:
                e, node = self._max_strain(m)
                if e is None:  # normal while all is elastic, a lost value later
                    self._strain_gap = self._strain_gap or self._strains[-1] > 0
                    e = 0.0
                self._strains.append(max(e, self._strains[-1]))
                self._spots.append(None if node is None else tuple(
                    float(m.get_value("NODE", node, "LOC", ax)) for ax in "XYZ"))
        m.finish()
        return curve

    @staticmethod
    def _max_strain(m) -> tuple[float | None, int | None]:
        """Largest equivalent plastic strain of the set in memory and its node; (0, None) while all is elastic,
        (None, None) when ANSYS gives no value."""
        try:
            m.nsort("EPPL", "EQV")
            e, node = float(m.get_value("SORT", 0, "MAX")), int(m.get_value("SORT", 0, "IMAX"))
            return (e, node) if e > 0 and node > 0 else (0.0, None)
        except Exception:  # noqa: BLE001 — usually: no plastic strain in this set yet
            return None, None
        finally:
            m.nusort()

    # ---------------------------------------------------------------- çatlak başlangıcı
    def _test_dl(self, p, x: float) -> float:
        """Elongation of a test point given in the test's own unit (here engineering strain)."""
        return x * p["L0"]

    def _section_radius(self, p, y: float) -> float:
        return p["D"] / 2

    def _place(self, p, spot) -> str:
        """Where the crack starts, in words, from the node's place on the undeformed model."""
        x, y, _ = spot
        r = self._section_radius(p, y)
        if x < 0.15 * r:
            where = "merkezi (içeride)"
        elif x > 0.9 * r:
            where = "yüzeyi"
        else:
            where = f"içi (merkezden {x:.1f} mm)"
        return f"{self._section_name(y, r)} {where}"

    def _section_name(self, y: float, r: float) -> str:
        return "boyun kesitinin" if y < 0.2 * r else f"ortadan {y:.1f} mm uzaktaki kesitin"

    def _results(self, p, curve) -> tuple[dict, bool]:
        """_outputs, plus the crack when the fracture card is on."""
        f, self._at_crack = self.fracture, False
        if not f:
            return self._outputs(p, curve)
        dls = [self._test_dl(p, x) for x, _ in f.tests]
        mean = float(np.mean(dls)) if dls else None
        crack: dict = {}
        if self._strain_gap or max(self._strains) <= 0:
            crack = {"eps_max": 0.0}  # 0 = the plastic strain is not known: the card says so instead of "not reached"
        elif f.find:
            eps = fracture.strain_at(curve, self._strains, mean)
            if eps is not None:
                c = np.asarray(curve, float)
                crack = {"eps_f": eps, "crack_dl": mean, "crack_F": float(np.interp(mean, c[:, 0], c[:, 1]))}
                if len(dls) > 1:
                    for k, dl in (("eps_f_min", min(dls)), ("eps_f_max", max(dls))):
                        v = fracture.strain_at(curve, self._strains, dl)
                        if v is not None:
                            crack[k] = v
                i = int(np.searchsorted(c[:, 0], mean))
        else:
            hit = fracture.first_reach(curve, self._strains, f.eps_f)
            if hit:
                i, (dl, force) = hit
                curve = list(curve[:i]) + [(dl, force)]  # the model cannot go on past a crack
                self._at_crack = True
                crack = {"crack_dl": dl, "crack_F": force}
                if mean:
                    crack["crack_diff_pct"] = round((dl - mean) / mean * 100.0, 2) + 0.0  # no "1.2e-14 %", no -0
            else:
                crack = {"eps_max": float(max(self._strains))}
        out, reached = self._outputs(p, curve)
        if "crack_dl" in crack:
            spot = self._spots[min(i, len(self._spots) - 1)]
            if spot:
                crack["crack_place"] = self._place(p, spot)
            reached = True
        out.update(crack)
        return out, reached

    def _outputs(self, p, curve):
        c = np.asarray(curve, float)
        F = c[:, 1]
        if self._at_crack:
            reached = True
        elif self.run_to is not None:  # pull to a strain, not to a force drop
            after = np.nonzero(c[:, 0] / p["L0"] >= RUN_TO_MARGIN * self.run_to)[0]
            reached = len(after) > 0
            if reached:
                c = c[: after[0] + 1]
        else:
            peak = int(np.argmax(F))
            after = np.nonzero(F[peak:] < DROP * F[peak])[0]
            reached = len(after) > 0
            if reached:
                c = c[: peak + after[0] + 1]
        a0 = self._a0(p)
        eng = [(dl / p["L0"], f / a0) for dl, f in c]
        out = {"F_max": float(c[:, 1].max()),
               "F_elastic": float(np.interp(self._dl_ref(p), c[:, 0], c[:, 1])),
               "uts_sim": float(max(s for _, s in eng)),
               "curve": [tuple(map(float, row)) for row in c], "eng_curve": eng}
        out.update(compare_to_test(eng, self.material))
        return out, reached

    def _gauge_y(self, p) -> float:
        """Height of the extensometer point on the axis (half the gauge length)."""
        return p["L0"] / 2

    def _steps(self, p, hc, ytop) -> tuple[float, float, float]:
        """Grip displacement at the end of step 1 (elastic), 2 (yield knee), 3 (past the peak)."""
        u1 = 0.7 * self.rp / self.material.E * hc
        u_knee = 6 * self.rp / self.material.E * hc + u1
        u2 = max(1.5 * max(self.ag, 0.05) * hc + u1, 2 * u_knee)
        if self.run_to is not None:  # the whole parallel length stretched to the target, with margin
            u2 = max(u2, 1.1 * RUN_TO_MARGIN * self.run_to * hc + u1)
        return u1, u_knee, u2

    @staticmethod
    def _converged(m) -> bool:
        return int(m.get_value("ACTIVE", 0, "SOLU", "CNVG")) == 1

    def solve(self, mapdl, p: dict, mesh_level: int) -> dict:
        m = mapdl
        self.picture_set = None  # never show an earlier case's moment
        self.scene_frames, self.scene_curve = [], None
        hc, ytop = self._build(m, p, mesh_level)
        n_elem = int(m.get_value("ELEM", 0, "COUNT"))
        # step 1: small elastic step (the reference ΔL lies inside it)
        u1, u_knee, u2 = self._steps(p, hc, ytop)
        m.slashsolu()
        m.antype("STATIC")
        m.nlgeom("ON")
        m.outres("ALL", "ALL")
        m.autots("ON")
        m.lnsrch("ON")  # helps Newton through the force peak (neck onset)
        m.nsel("S", "LOC", "Y", ytop)
        m.d("ALL", "UY", u1)
        m.allsel()
        m.nsubst(2, 10, 1)
        m.time(1)
        # ANSYS prints recoverable *** ERROR *** lines while it bisects; PyMAPDL would raise on
        # them, so let the solver finish and ask it whether it converged.
        m.ignore_errors = True
        try:
            m.solve()
            converged = self._converged(m)
            # step 2: dense through the yield knee; step 3: on past the force peak
            for step, (u, nsub) in enumerate(((u_knee, (20, 200, 20)), (u2, (100, 2000, 50))), start=2):
                if not converged:
                    break
                m.nsel("S", "LOC", "Y", ytop)
                m.d("ALL", "UY", u)
                m.allsel()
                m.nsubst(*nsub)
                m.time(step)
                m.solve()
                converged = self._converged(m)
            if converged and self.fracture and not self.fracture.find:
                converged = self._pull_to_crack(m, ytop, u2)
        finally:
            m.ignore_errors = False
        m.finish()
        failed = not converged
        curve = self._post(m, p, ytop)
        out, reached = self._results(p, curve)
        out["n_elem"] = n_elem
        lost = failed and self._cracked and mesh_level > 0 and not self._at_crack
        self._cracked = self._at_crack
        out.update(self._local_at_peak(m, out["curve"]))
        if len(self._sets) > 1:
            self.picture_set = picture_set_for(self._sets, len(out["curve"]))
            self.scene_curve = out["curve"]
            self.scene_frames = scene3d.frame_sets(self._sets, self.scene_curve)
        return self._finish(out, reached and not lost, failed)  # a finer mesh that broke off before the crack replaces nothing

    def _pull_to_crack(self, m, ytop, u) -> bool:
        """Extra load steps (restarts) until the largest plastic strain passes ε_f; False if one did not converge."""
        du = CRACK_STEP * u
        for step in range(4, 4 + MAX_CRACK_STEPS):
            m.finish()
            m.post1()
            m.set("LAST")
            e, _ = self._max_strain(m)
            m.finish()
            if e is not None and e >= CRACK_MARGIN * self.fracture.eps_f:
                return True
            m.slashsolu()
            m.antype("", "REST")
            u += du
            m.nsel("S", "LOC", "Y", ytop)
            m.d("ALL", "UY", u)
            m.allsel()
            m.nsubst(40, 1000, 20)
            m.time(step)
            m.solve()
            if not self._converged(m):
                return False
        return True

    def _local_at_peak(self, m, curve) -> dict:
        """Largest von Mises stress and equivalent plastic strain over the model at the force peak.

        Each value is read on its own: one that fails (say, no plastic strain) never costs the other,
        and a missing local value never costs the results."""
        try:
            k = int(np.argmax(np.asarray(curve, float)[:, 1]))
            nset = self._sets[k] if 0 <= k < len(self._sets) else picture_set_for(self._sets, k + 1)
            if nset is None:  # nothing converged; a bare SET would read the broken-off step
                return {}
            m.post1()
            m.set(nset=nset)
            m.allsel()
        except Exception:  # noqa: BLE001
            return {}
        out = {}
        try:
            for key, item in (("seqv_max", "S"), ("epeq_max", "EPPL")):
                try:
                    m.nsort(item, "EQV")
                    out[key] = float(m.get_value("SORT", 0, "MAX"))
                except Exception:  # noqa: BLE001
                    pass
        finally:
            for tidy in (m.nusort, m.finish):
                try:
                    tidy()
                except Exception:  # noqa: BLE001
                    pass
        return out

    def _finish(self, out, reached, failed):
        """The case result, or ConvergenceError carrying the partial curve."""
        if failed and not reached:
            raise ConvergenceError("Çözüm yakınsamadı; eğrinin çözülebilen kısmı kaydedildi.", out)
        c = out["curve"]
        if not reached and self.run_to is None and len(c) > 1 and max(f for _, f in c[:-1]) < c[-1][1]:
            raise TargetNotReached("Çekme bittiğinde kuvvet hâlâ artıyordu, tepe kuvvete ulaşılamadı; eğrinin çözülebilen kısmı "
                                   "kaydedildi. Tutucuyu genişletmeyi dene.", out)
        return out

    picture_kinds = ("vonmises", "plastic", "deform")

    def save_pictures(self, mapdl, p: dict, folder, index: int) -> dict[str, str]:
        """Contour PNGs at the moment the curve ends, the half section turned into a 3D specimen."""
        mapdl.post1()
        if self.picture_set is not None:
            mapdl.set(nset=self.picture_set)
        else:
            mapdl.set("LAST")
        try:
            return pictures.save_all(mapdl, self.picture_kinds, folder, index, **self.PICTURE_LAYOUT)
        finally:
            mapdl.finish()

    def save_scene(self, mapdl, p: dict, folder, index: int) -> str | None:
        """3D data at several moments of the curve; the last one is the pictures' moment."""
        if not self.scene_frames:
            return None
        mapdl.post1()
        try:
            return scene3d.save(mapdl, self.scene_frames, folder, index, kinds=self.picture_kinds,
                                curve=self.scene_curve, **self.SCENE_LAYOUT)
        finally:
            mapdl.finish()


def make_tensile(material: Material, run_to: float | None = None) -> TensileTemplate:
    return TensileTemplate(material, run_to)
