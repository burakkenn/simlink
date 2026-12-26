"""Plate with a central hole under tension: quarter-symmetry 2D model, checked against Heywood."""
from __future__ import annotations

from simlink import pictures, scene3d
from simlink.references import kt_net_heywood
from simlink.sweep import ParamSpec

EXPLANATION = """
**Ne çözülüyor?** Ortasında delik olan bir plaka iki ucundan çekiliyor. Deliğin kenarında
gerilme yığılır; bu yığılmanın ne kadar büyük olduğunu **Kt** (gerilme yığılma katsayısı) söyler.

**Model nasıl kuruluyor?**
- Plaka hem yatayda hem dikeyde simetrik olduğu için sadece dörtte biri çiziliyor
  (**çeyrek simetri**). Kesilen iki kenara simetri sınır koşulu uygulanıyor.
- Eleman: **PLANE183** (2 boyutlu, ikinci dereceden; üçgen ağ), kalınlıklı **düzlem gerilme** seçeneğiyle.
- Uzak uca F/(W·t) büyüklüğünde, dışa doğru çekme yükü uygulanıyor (ANSYS'te PRES = −F/(W·t)).
- İlk ağda eleman boyutu delik kenarında d/128, uzakta W/40; her sıklaştırmada yarıya iner.

**Kt_net nasıl hesaplanıyor?** σ_max (delik kenarındaki en büyük SX) ÷ σ_net,
σ_net = F / ((W − d)·t). Referans: Heywood formülü Kt_net = 2 + (1 − d/W)³.
""".strip()


class PlateTemplate:
    key = "plate"
    local_outputs: list = []  # Kt is already the local value (the stress at the hole's edge)
    mesh_dim = 2
    title = "Delikli plaka (çekme)"
    explanation_md = EXPLANATION
    params = [
        ParamSpec("W", "Plaka genişliği W", "mm", 50, 5, 1000),
        ParamSpec("L", "Plaka uzunluğu L", "mm", 200, 10, 5000),
        ParamSpec("t", "Kalınlık t", "mm", 5, 0.1, 200),
        ParamSpec("d", "Delik çapı d", "mm", 10, 0.5, 900),
        ParamSpec("F", "Çekme kuvveti F", "N", 10000, 1, 1e8),
        ParamSpec("E", "Elastisite modülü E", "MPa", 210000, 1000, 1e6),
        ParamSpec("nu", "Poisson oranı ν", "-", 0.3, 0.0, 0.49),
    ]
    main_output = "kt_net"
    reference_label = "Heywood formülü"
    tolerance = 0.03

    def validate(self, p: dict) -> str | None:
        W, L, t, d, F, E, nu = (p[k] for k in ("W", "L", "t", "d", "F", "E", "nu"))
        if not 0 < d < W:
            return f"Geçersiz: delik çapı d={d:g} mm, 0 ile plaka genişliği W={W:g} mm arasında olmalı."
        if L < 2 * W:
            return f"Geçersiz: plaka çok kısa (L={L:g} < 2·W={2 * W:g}); uç etkileri sonucu bozar."
        if t <= 0 or F <= 0 or E <= 0:
            return "Geçersiz: kalınlık, kuvvet ve E sıfırdan büyük olmalı."
        if not 0 <= nu < 0.5:
            return "Geçersiz: Poisson oranı 0 ile 0,5 arasında olmalı (0,5 hariç)."
        return None

    def reference(self, p: dict) -> float | None:
        return kt_net_heywood(p["d"], p["W"])

    def solve(self, mapdl, p: dict, mesh_level: int) -> dict:
        W, L, t, d, F, E, nu = (float(p[k]) for k in ("W", "L", "t", "d", "F", "E", "nu"))
        r, hx, hy = d / 2, L / 2, W / 2
        h_hole, h_far = d / 128 / 2 ** mesh_level, W / 40 / 2 ** mesh_level
        m = mapdl
        m.clear()
        m.prep7()
        m.et(1, "PLANE183")
        m.keyopt(1, 3, 3)  # plane stress with thickness
        m.r(1, t)
        m.mp("EX", 1, E)
        m.mp("PRXY", 1, nu)
        m.rectng(0, hx, 0, hy)
        m.cyl4(0, 0, r)
        m.asba(1, 2)
        m.lsel("S", "RADIUS", "", r)
        m.lesize("ALL", h_hole)
        m.allsel()
        m.esize(h_far)
        m.mshape(1, "2D")  # triangles grade smoothly from the fine hole edge
        m.amesh("ALL")
        n_elem = int(m.get_value("ELEM", 0, "COUNT"))
        m.nsel("S", "LOC", "X", 0)
        m.d("ALL", "UX", 0)
        m.nsel("S", "LOC", "Y", 0)
        m.d("ALL", "UY", 0)
        m.lsel("S", "LOC", "X", hx)
        m.sfl("ALL", "PRES", -F / (W * t))
        m.allsel()
        m.finish()
        m.slashsolu()
        m.antype("STATIC")
        m.solve()
        m.finish()
        m.post1()
        m.set("LAST")
        m.csys(1)
        m.nsel("S", "LOC", "X", r * 0.999, r * 1.001)
        m.csys(0)
        m.nsort("S", "X")
        sigma_max = float(m.get_value("SORT", 0, "MAX"))
        m.nsel("S", "LOC", "X", hx)
        m.nsort("U", "X")
        u_end = float(m.get_value("SORT", 0, "MAX"))
        m.allsel()
        m.finish()
        sigma_net = F / ((W - d) * t)
        return {"sigma_max": sigma_max, "sigma_net": sigma_net,
                "kt_net": sigma_max / sigma_net, "u_end": u_end, "n_elem": n_elem}

    picture_kinds = ("vonmises", "deform")

    def save_pictures(self, mapdl, p: dict, folder, index: int) -> dict[str, str]:
        """Contour PNGs of the last solve, the quarter model mirrored to the whole plate."""
        mapdl.post1()
        mapdl.set("LAST")
        try:
            return pictures.save_all(mapdl, self.picture_kinds, folder, index,
                                     warp=pictures.PLATE_WARP, mirror=("x", "y"))
        finally:
            mapdl.finish()

    def save_scene(self, mapdl, p: dict, folder, index: int) -> str | None:
        """3D data of the last solve; linear, so one moment is enough."""
        mapdl.post1()
        mapdl.set("LAST")
        try:
            return scene3d.save(mapdl, [(0, None)], folder, index, kinds=self.picture_kinds, shape="plane",
                                mirror=("x", "y"), thickness=float(p["t"]))
        finally:
            mapdl.finish()


PLATE = PlateTemplate()
