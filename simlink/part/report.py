"""Raporu kaydet for Kendi parçan: built from its run folder alone, as simlink/report.py does for the specimens."""
from __future__ import annotations

import base64
import io
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from simlink import i18n, pictures
from simlink.part.loads import AXES, G, way_of, weight_of
from simlink.part import assembly, beyond
from simlink.part.verdict import BUCKLES, assembly_summary, summary

BANDS = ("#1f3fa8", "#1f78d1", "#1fb0d8", "#2cc9a0", "#8bd646", "#f0e13a", "#fbb02a", "#f4702a", "#d42a2a")  # as in web/src/stage/shading.ts
GREY, FIX, LOAD = (0.80, 0.83, 0.85), (0.247, 0.329, 0.722), (1.0, 0.42, 0.17)
WARP, MOST = 0.05, 0.25  # the largest move drawn, as a share of the diagonal (web/src/part/shape.ts)
FRONT, TILT = math.radians(-54.5), math.radians(20)  # where the page looks from
SIZE = (1200, 850)
FACE = {"plane": "Düz yüzey {a} × {b} mm", "hole": "Delik Ø{a} mm", "cylinder": "Silindir Ø{a} mm",
        "inner": "İç yuvarlatma R{a} mm", "outer": "Dış yuvarlatma R{a} mm", "curved": "Eğri yüzey"}

# outputs of a case; the last four are not in a run of before
READ = ("s_watch", "s_edge", "u_max", "all_near", "nodes", "buckle", "buckle_ok", "s_corner", "corner_flat")


def short(v: float, lang: str) -> str:
    """Three digits, whole numbers from 100 on: the numbers of the result screen."""
    if abs(v) < 5e-7:
        return "0"
    return local(f"{v:.0f}" if abs(v) >= 100 else np.format_float_positional(float(f"{v:.3g}"), trim="-"), lang)


def local(text: str, lang: str) -> str:
    return text if lang == "en" else text.replace(".", ",")


def _whole(v: float) -> str:
    return f"{v:,.0f}".replace(",", " ")


def face_name(f: dict, lang: str) -> str:
    a, b = (*(short3(v, lang) for v in f["dims"]), "", "")[:2]
    return i18n.t(lang, FACE[f["kind"]], a=a, b=b)


def size_rows(faces: list[dict], sizes: dict[str, float], lang: str) -> list[list[str]]:
    """What was changed (changesOf in web/src/part/sizes.svelte.ts)."""
    def num(v):
        return local(np.format_float_positional(round(v, 3), trim="-"), lang)

    def rounding(v):
        return f"R{num(v)}" if v else i18n.t(lang, "keskin")

    of, out = {f"f{f['id']}": f for f in faces}, []
    for key, v in sizes.items():
        f = of.get(key)
        if f is None:
            out.append([i18n.t(lang, "Yeni yuvarlatma"), rounding(0), rounding(v)])
        elif f["kind"] == "plane":
            out.append([face_name(f, lang), "–", "0 mm" if round(v, 3) == 0 else i18n.t(lang, "{v} mm dışarı" if v > 0 else "{v} mm içeri", v=num(abs(v)))])
        elif f["kind"] in ("hole", "cylinder"):
            out.append([face_name(f, lang), f"Ø{num(f['dims'][0])}", f"Ø{num(v)}"])
        else:
            out.append([face_name(f, lang), rounding(f["dims"][0]), rounding(v)])
    return out


def sweep_blocks(folder: Path, setup: dict, faces: list[dict], res: pd.DataFrame, lang: str) -> list:
    """A range of sizes: every size in a table, stress and displacement over the size."""
    from simlink.report import Image, Para, Table, _chart

    def t(key, **kw):
        return i18n.t(lang, key, **kw)

    keys, values, mat = setup["sweep"]["keys"], setup["sweep"]["values"], setup["material"]
    mesh = pd.read_csv(folder / "ag_gecmisi.csv", encoding="utf-8-sig") if (folder / "ag_gecmisi.csv").exists() else pd.DataFrame(columns=["durum", "deger"])
    rows, points, rough, notes = [], [], False, {}
    for i, (v, (_, r)) in enumerate(zip(values, res.iterrows(), strict=True), 1):
        name, _, text = size_rows(faces, {keys[0]: v}, lang)[0]
        view = json.loads((folder / f"olcu_{i:03d}.json").read_text(encoding="utf-8"))
        grams = f"{short(mat['rho'] * view['volume'] / 1000, lang)} g" if mat["rho"] else "–"
        if r["durum"] != "tamam":
            rows.append([text, "–", "–", "–", grams])
            continue
        o = {k: None if pd.isna(r.get(k)) else float(r[k]) for k in READ}
        solved = mesh[(mesh["durum"] == i) & mesh["deger"].notna()]
        say = summary(o, solved["deger"].tolist(), mat["sy"], 2 * view["volume"] / view["area"])
        moves = solved["u_max"].tolist() if "u_max" in solved else []
        still = len(moves) > 1 and abs(moves[-1] - moves[-2]) <= 0.02 * abs(moves[-2])
        rough |= not (say["settled"] and still)
        points.append((v, o["s_watch"], o["u_max"], say))
        said = verdict_lines(say, o, lang)[:1] if say["code"] in ("bent", "close", "edge", "sharp") else []
        for line in said + shape_lines(say, t, lang) + ([t("Şekil değişimi parçanın kalınlığına göre büyük; bu doğrusal hesap şaşabilir.")] if say["large"] else []):
            notes.setdefault(line, []).append(text)
        rows.append([text, f"{'' if say['settled'] else '≈ '}{short(o['s_watch'], lang)} MPa", f"{'' if still else '≈ '}{short(o['u_max'], lang)} mm", "–" if say["factor"] is None else short(say["factor"], lang), grams])
    held, n = [p for p in points if p[3]["code"] in ("holds", "close")], len(points)
    out = [Para(t("{ad}: {n} ölçü çözüldü.", ad=name + (f" ({t('{n} tane', n=len(keys))})" if len(keys) > 1 else ""), n=n))]
    if n and mat["sy"]:
        out.append(Para(t("Bütün ölçülerde dayanıyor.") if len(held) == len(values) else t("Hiçbir ölçüde kesin olarak dayanıyor denemiyor.") if not held else t("{n} ölçünün {m} tanesi dayanıyor.", n=len(values), m=len(held))))
    if n < len(values):
        out.append(Para(t("{n} ölçü çözülemedi.", n=len(values) - n), muted=True))
    out.append(Table([t("Ölçü"), t("Gerilme"), t("Yer değiştirme"), t("Güvenlik"), t("Kütle")], rows))
    if rough:
        out.append(Para(t("≈: ağ yetersiz, sonuç yaklaşık."), muted=True))
    for line, sizes in notes.items():
        out.append(Para(f"{'; '.join(sizes)}: {line}", muted=True))
    if n > 1:
        x = [p[0] for p in points]
        lines = [{"x": x, "y": [p[1] for p in points], "name": t("En yüksek gerilme"), "marker": "o", "own": True}]
        if mat["sy"]:
            lines.append({"x": [x[0], x[-1]], "y": [mat["sy"]] * 2, "name": t("Akma gerilmesi"), "ls": "--", "color": "#c22", "lw": 1.5, "own": True})
        for series, label, title in ((lines, "gerilme (MPa)", "Ölçüye göre gerilme"), ([{"x": x, "y": [p[2] for p in points], "name": t("En çok yer değiştirme"), "marker": "o", "own": True}], "yer değiştirme (mm)", "Ölçüye göre yer değiştirme")):
            out.append(Image(_chart(series, t("Ölçü (mm)"), t(label), lang=lang, comma=lang == "tr"), t(title), 11))
    return out


def short3(v: float, lang: str) -> str:
    return local(np.format_float_positional(float(f"{v:.3g}"), trim="-"), lang)


def shape_lines(say: dict, t, lang: str) -> list[str]:
    """Buckling and sharp inner corners (sayShape in web/src/part/words.ts)."""
    out, b = [], say["buckle"]
    if say["code"] == "bent":
        out.append(t("İnce ve uzun parçalar basılınca akmadan önce burkulur. Parçayı kalınlaştır, kısalt ya da yükü azalt."))
    elif say["code"] == "close":
        out.append(t("Gerilme düşük, ama ince ve uzun parçalar basılınca akmadan önce burkulur. Gerçek parça kusursuz olmadığından biraz daha erken de burkulabilir."))
    elif b is not None and b <= 1:
        out.append(t("Parça bu yükte ayrıca burkulur (yana kaçıp çöker)."))
    elif b is not None and b < BUCKLES:
        out.append(t("Yük {n} katına çıkarsa parça burkulur (yana kaçıp çöker).", n=short(b, lang)))
    if say["buckle_ok"] is False:
        out.append(t("Burkulma hesaplanamadı. İnce bir parçaya basılıyorsa burkulup burkulmayacağını ayrıca kontrol et."))
    if say["corner"]:
        out.append(t("Yuvarlatılmamış bir iç köşe var. Oradaki gerilme bu hesapta görünenden yüksek olabilir."))
    return out


def verdict_lines(say: dict, o: dict, lang: str) -> list[str]:
    """The sentences of the result screen (sayPart in web/src/part/words.ts)."""
    def t(key, **kw):
        return i18n.t(lang, key, **kw)

    s, y = short(o["s_watch"], lang), local(f"{say['yield']:.10g}", lang) if say["yield"] else ""
    e = "" if o.get("s_edge") is None else short(o["s_edge"], lang)
    p = short(100 * o["s_watch"] / say["yield"], lang) if say["yield"] else ""
    code = say["code"]
    if code == "no_yield":
        main = t("Akma gerilmesi girilmedi, dayanıp dayanmadığını söyleyemem.")
    elif code == "over":
        main = t("Akma aşıldı: {s} MPa, sınır {y} MPa. Bu hesap akmaya kadar geçerli, sonuca güvenme.", s=s, y=y)
    elif code == "sharp":
        main = t("Bu nokta keskin bir köşe olabilir; gerilme ağla artıyor, gerçek değer olarak alma.")
    elif code == "rough":
        main = t("Ağ yetersiz: gerilme yaklaşık, kesin karar verme.")
    elif code == "edge":
        main = t("Kenardan uzakta dayanıyor, ama sabit kenarda hesaplanan gerilme ({e} MPa) akmanın üstünde. Orası için kesin karar verilemez.", e=e)
    elif code == "bent":
        main = t("Dayanmıyor: parça bu yükte burkulur (yana kaçıp çöker).")
    elif code == "close":
        main = t("Dayanıyor, ama pay az: yük {n} katına çıkarsa parça burkulur (yana kaçıp çöker).", n=short(say["buckle"], lang))
    elif say["edge_higher"]:
        main = t("Dayanıyor: kenardan uzakta en yüksek gerilme, akmanın %{p} kadarı.", p=p)
    else:
        main = t("Dayanıyor: en yüksek gerilme, akmanın %{p} kadarı.", p=p)
    out = [main, *shape_lines(say, t, lang)]
    if say["edge_higher"] and code != "edge":
        out.append(t("En yüksek değer ({e} MPa) sabitlediğin yüzeyin kenarında. Orada ağ sıklaştıkça gerilme artabilir, gerçek değer olarak alma.", e=e))
    if not say["settled"] and code in ("no_yield", "over", "bent"):
        out.append(t("Ağ yetersiz: gerilme yaklaşık."))
    if say["all_near"]:
        out.append(t("Parçanın tamamı sabit yüzeye çok yakın; gerilme sabit kenarın etkisini de içeriyor."))
    if say["large"]:
        out.append(t("Şekil değişimi parçanın kalınlığına göre büyük; bu doğrusal hesap şaşabilir."))
    return out


def body_name(b: dict, lang: str) -> str:
    return b["name"] or i18n.t(lang, "{n}. parça", n=b["id"])


def factor_text(f: float | None, lang: str) -> str:
    return "–" if f is None else i18n.t(lang, "10 kattan fazla") if f > 10 else i18n.t(lang, "{n} kat", n=short(f, lang))


def assembly_lines(say: dict, bodies: list[dict], glued: bool, lang: str) -> list[str]:
    """The sentences of an assembly's result (sayBodies in web/src/part/bodies.ts)."""
    def t(key, **kw):
        return i18n.t(lang, key, **kw)

    code, mine, ad = say["code"], say["bodies"][say["body"] - 1], body_name(bodies[say["body"] - 1], lang)
    s, y = short(mine["s"], lang), local(f"{say['yield']:.10g}", lang) if say["yield"] else ""
    p = short(100 * mine["s"] / say["yield"], lang) if say["yield"] else ""
    if code == "over":
        main = t("{ad} parçasında akma aşıldı: {s} MPa, sınır {y} MPa. Bu hesap akmaya kadar geçerli, sonuca güvenme.", ad=ad, s=s, y=y)
    elif code == "no_yield":
        main = t("{ad} için akma gerilmesi girilmedi, montajın dayanıp dayanmadığını söyleyemem.", ad=ad)
    elif code == "sharp":
        main = t("{ad} parçasında gerilme ağla artıyor. Orası keskin bir köşe olabilir, gerçek değer olarak alma.", ad=ad)
    elif code == "rough":
        main = t("Ağ yetersiz: {ad} parçasındaki gerilme yaklaşık, kesin karar verme.", ad=ad)
    elif code == "edge":
        main = t("Kenarlardan uzakta dayanıyor, ama {ad} parçasının tutulduğu ya da birleştiği kenarda gerilme ({e} MPa) akmanın üstünde. Orası için kesin karar verilemez.", ad=ad, e=short(mine["edge"], lang))
    elif code == "bent":
        main = t("Dayanmıyor: montaj bu yükte burkulur (yana kaçıp çöker).")
    elif code == "close":
        main = t("Dayanıyor, ama pay az: yük {n} katına çıkarsa montaj burkulur (yana kaçıp çöker).", n=short(say["buckle"], lang))
    else:
        main = t("Dayanıyor. En çok zorlanan parça {ad}: gerilmesi akmasının %{p} kadarı.", ad=ad, p=p)
    out = [main, *shape_lines(say, t, lang), t("Bütün parçalar yapışık sayıldı. Cıvatalı bir montaj gerçekte daha çok esner ve cıvatalar burada görünenden çok daha fazla zorlanır.") if glued else
           t("Ayrılabilir yüzeyleri birbirine bastıran kuvvet (cıvatanın sıkılması) hesapta yok.")]
    if say["edge_higher"] and code != "edge":
        out.append(t("En yüksek değer ({e} MPa) tutulan ya da birleşen bir yüzeyin kenarında, tabloya alınmadı. Orada ağ sıklaştıkça gerilme artabilir, gerçek değer olarak alma.", e=short(say["edge"], lang)))
    if say["large"]:
        out.append(t("Şekil değişimi parçanın kalınlığına göre büyük; bu doğrusal hesap şaşabilir."))
    return out


# ---------------------------------------------------------------- pictures
def _array(text: str, kind: str, width: int = 1) -> np.ndarray:
    a = np.frombuffer(base64.b64decode(text), kind)
    return a.reshape(-1, width) if width > 1 else a


def _poly(points, tris):
    import pyvista as pv
    return pv.PolyData(np.asarray(points, float), np.c_[np.full(len(tris), 3), tris].ravel())


def _normals(points, tris):
    n = np.cross(points[tris[:, 1]] - points[tris[:, 0]], points[tris[:, 2]] - points[tris[:, 0]])
    return n / np.maximum(np.linalg.norm(n, axis=1), 1e-30)[:, None]


def _look(body, targets: list[list[tuple]]) -> tuple[np.ndarray, np.ndarray]:
    """(towards the eye, up) of the view, near the page's usual one, that shows the most of `targets`: for each
    the places (point, outward normal) of which one must be seen. A long part is not looked at from its end."""
    b = np.array(body.bounds).reshape(3, 2)
    diagonal, (a, c) = float(np.linalg.norm(b[:, 1] - b[:, 0])), (b[:, 1] - b[:, 0])[:2]
    best, chosen = math.inf, None
    for tilt in (TILT, 0.7, -0.5):
        for k in range(-12, 12):
            q = FRONT + k * math.pi / 12
            eye = np.array([math.cos(tilt) * math.cos(q), math.cos(tilt) * math.sin(q), math.sin(tilt)])
            cost = (1 - (a * abs(math.sin(q)) + c * abs(math.cos(q))) / math.hypot(a, c)) * 6 + abs(k) * 0.08 + (0 if tilt == TILT else 0.3)
            for places in targets:
                worst = 5.0
                for at, normal in places:
                    facing = float(normal @ eye)
                    this = max(0.0, 0.3 - facing) * 4
                    if facing > 0 and this < worst and not len(body.ray_trace(at + 1e-3 * diagonal * eye, at + 2 * diagonal * eye)[0]):
                        worst = this
                cost += worst
            if cost < best:
                best, chosen = cost, eye
    side = np.cross([0.0, 0.0, 1.0], chosen)
    return chosen, np.cross(chosen, side / np.linalg.norm(side))


def _shot(add, body, eye, up) -> np.ndarray:
    import pyvista as pv
    pl = pv.Plotter(off_screen=True, window_size=SIZE)
    try:
        pl.set_background("white")
        add(pl)
        edges = body.extract_feature_edges(30, boundary_edges=False, manifold_edges=False)
        if edges.n_points:
            pl.add_mesh(edges, color="#33424d", line_width=2, lighting=False)
        pl.enable_parallel_projection()
        b = np.array(pl.bounds).reshape(3, 2)
        middle = b.mean(axis=1)
        side = np.cross(up, eye)
        corners = np.array([[b[0, i], b[1, j], b[2, k]] for i in (0, 1) for j in (0, 1) for k in (0, 1)]) - middle
        half = max(np.abs(corners @ up).max(), np.abs(corners @ side).max() * SIZE[1] / SIZE[0])
        pl.camera.focal_point, pl.camera.up = middle, up
        pl.camera.position = middle + eye * 10 * np.linalg.norm(b[:, 1] - b[:, 0])
        pl.camera.parallel_scale = 1.03 * half
        pl.renderer.ResetCameraClippingRange()
        return pl.screenshot(return_img=True)
    finally:
        pl.close()


def _png(img: np.ndarray, scale: tuple[float, str] | None = None, lang: str = "tr") -> bytes:
    """`scale`: (largest value, unit) of the nine colours, drawn under the picture."""
    from PIL import Image as Pil, ImageDraw, ImageFont
    dark = np.nonzero(img.min(axis=2) < 250)
    img = img[max(0, dark[0].min() - 20):dark[0].max() + 21, max(0, dark[1].min() - 20):dark[1].max() + 21]
    width = max(img.shape[1], 700)
    out = Pil.new("RGB", (width, img.shape[0] + (100 if scale else 0)), "white")
    out.paste(Pil.fromarray(img), ((width - img.shape[1]) // 2, 0))
    if scale:
        draw, y = ImageDraw.Draw(out), img.shape[0] + 14
        font = ImageFont.truetype(str(pictures.FONT), 30) if pictures.FONT.exists() else ImageFont.load_default(30)
        left, long = 60, width - 120
        for k, c in enumerate(BANDS):
            draw.rectangle((left + k * long / 9, y, left + (k + 1) * long / 9, y + 26), fill=c)
        for k in range(4):
            text = short(scale[0] * k / 3, lang) + (f" {scale[1]}" if k == 3 else "")
            text = i18n.t(lang, "%{v}", v=short(scale[0] * k / 3, lang)) if k == 3 and scale[1] == "%" else text
            draw.text((left + k * long / 3 + (40 if k == 3 else 0), y + 34), text, fill="#333333", font=font, anchor="rt" if k == 3 else "mt")
    buf = io.BytesIO()
    out.save(buf, "PNG")
    return buf.getvalue()


def _places(points, tris, normals, center, n: int) -> list[tuple]:
    """Up to `n` places on some triangles, far from each other, the first the nearest to `center`."""
    at = points[tris].mean(axis=1)
    out = [int(np.argmin(np.linalg.norm(at - center, axis=1)))]
    away = np.linalg.norm(at - at[out[0]], axis=1)
    while len(out) < min(n, len(tris)) and away.max() > 1e-6:
        out.append(int(np.argmax(away)))
        away = np.minimum(away, np.linalg.norm(at - at[out[-1]], axis=1))
    return [(at[i], normals[i]) for i in out]


def arrows_of(setup: dict, faces: dict, places: dict, points: np.ndarray, own: dict) -> list[tuple]:
    """(tail, direction, length) of every arrow, as the page draws them."""
    low, high = points.min(axis=0), points.max(axis=0)
    long, out = 0.19 * float(np.linalg.norm(high - low)), []
    for q in setup["loads"]:
        f, spots = faces[q["face"]], places[q["face"]]
        if q["unit"] == "MPa":
            ways = [(at, -q["sign"] * normal, normal, 0.7 * long) for at, normal in spots[:5]]
        elif f["normal"]:
            way = way_of(q["dir"], q.get("way"), f["normal"])
            ways = [(spots[0][0], q["sign"] * way, np.array(f["normal"]), long)]
        else:  # on the line through the middle of a hole or a shaft, up to where it reaches the face
            way, middle = q["sign"] * way_of(q["dir"], q.get("way"), None), np.array(f["center"])
            back = min(0.0, float(((own[q["face"]] - middle) @ way).min()))
            ways = [(middle + back * way, way, -way, long)]
        out += [(at if way @ normal > 1e-6 else at - way * size, way, size) for at, way, normal, size in ways]
    if setup.get("weight"):
        w = setup["weight"]
        way = w["sign"] * np.eye(3)[AXES[w["dir"]]]
        out.append(((low + high) / 2 + way * float(np.abs(way) @ (high - low)) / 2, way, long))
    return out


def setup_picture(view: dict, setup: dict) -> bytes:
    """The unloaded part, its fixed faces blue, the loaded ones orange, with the loads as arrows."""
    import pyvista as pv
    points, tris, of = _array(view["points"], "<f4", 3).astype(float), _array(view["tris"], "<u4", 3).astype(int), _array(view["tri_face"], "<u4")
    faces, normals, body = {f["id"]: f for f in view["faces"]}, _normals(points, tris), _poly(points, tris)
    loaded = [q["face"] for q in setup["loads"]]
    places = {i: _places(points, tris[of == i], normals[of == i], np.array(faces[i]["center"]), 8) for i in (*setup["fixed"], *loaded)}
    rgb = np.tile(GREY, (len(tris), 1))
    rgb[np.isin(of, setup["fixed"])], rgb[np.isin(of, loaded)] = FIX, LOAD
    body.cell_data["rgb"] = rgb
    eye, up = _look(body, list(places.values()))

    def add(pl):
        pl.add_mesh(body, scalars="rgb", rgb=True, ambient=0.45, diffuse=0.6, specular=0.0)
        for tail, way, long in arrows_of(setup, faces, places, points, {i: points[tris[of == i]].reshape(-1, 3) for i in loaded}):
            pl.add_mesh(pv.Arrow(start=tail, direction=way, tip_length=0.3, tip_radius=0.14, shaft_radius=0.05, scale=long), color=LOAD, ambient=0.5)
    return _png(_shot(add, body, eye, up))


def result_pictures(path: Path, kinds: tuple, lang: str) -> tuple[dict[str, bytes], float]:
    """{kind: picture}: the colours of the page, from the same 3D file; and how many times the shape change is drawn."""
    from matplotlib.colors import ListedColormap
    data = json.loads(path.read_text(encoding="utf-8"))
    points, tris, frame = _array(data["points"], "<f4", 3).astype(float), _array(data["tris"], "<u4", 3).astype(int), [f for f in data["frames"] if f["i"] <= 100][-1]  # under the whole load
    u = _array(frame["u"], "<f4", 3).astype(float)
    share = float(np.linalg.norm(u, axis=1).max() / np.linalg.norm(np.ptp(points, axis=0)))
    warp = 1.0 if share <= 0 else WARP / share if share < WARP else MOST / share if share > MOST else 1.0
    moved = points + warp * u
    body, normals, out = _poly(moved, tris), _normals(moved, tris), {}
    stress = _array(frame["vonmises"], "<f4")
    top = int(np.argmax(stress))
    n = normals[(tris == top).any(axis=1)].sum(axis=0)
    eye, up = _look(body, [[(moved[top], n / max(np.linalg.norm(n), 1e-30))]])
    for kind in kinds:
        unit = {"vonmises": "MPa", "deform": "mm", "plastic": "%"}[kind]
        most = float(_array(frame[kind], "<f4").max())
        body.point_data["v"] = _array(frame[kind], "<f4").astype(float)
        out[kind] = _png(_shot(lambda pl: pl.add_mesh(body, scalars="v", cmap=ListedColormap(BANDS), n_colors=9, clim=(0, most or 1), show_scalar_bar=False,
                                                      ambient=0.6, diffuse=0.45, specular=0.0), body, eye, up), (most, unit), lang)
    return out, warp


# ---------------------------------------------------------------- drawn by a process of their own
NAMES = ("setup", "vonmises", "deform", "past_vonmises", "past_plastic")


def draw(folder: Path, lang: str, out: Path) -> None:
    view = json.loads((folder / "parca.json").read_text(encoding="utf-8"))
    setup = json.loads((folder / "inputs.json").read_text(encoding="utf-8"))["part"]

    def keep(name: str, data: bytes) -> None:
        (out / "part").write_bytes(data)
        (out / "part").replace(out / name)  # never a half-written one: this process may be stopped at any moment

    keep("setup.png", setup_picture(view, setup))
    warps = {}
    for name, prefix, kinds in (("case_001_scene.json", "", ("vonmises", "deform")), (beyond.SCENE, "past_", ("vonmises", "plastic"))):
        if (folder / name).exists():
            pics, warps[prefix] = result_pictures(folder / name, kinds, lang)
            keep("warp.json", json.dumps(warps).encode())
            for kind, png in pics.items():
                keep(f"{prefix}{kind}.png", png)


def drawn(folder: Path, lang: str) -> tuple[dict[str, bytes], dict[str, float]]:
    """The pictures there are. VTK takes the whole process down where it cannot draw (no graphics card): not this one."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        out = Path(d)
        try:
            subprocess.run([sys.executable, "-m", "simlink.part.report", str(folder.resolve()), lang, d], cwd=Path(__file__).resolve().parents[2], timeout=180,
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except subprocess.TimeoutExpired:
            pass
        warp = out / "warp.json"
        return ({k: (out / f"{k}.png").read_bytes() for k in NAMES if (out / f"{k}.png").exists()},
                json.loads(warp.read_text(encoding="utf-8")) if warp.exists() else {})


# ---------------------------------------------------------------- the document
def carries(b: dict, lang: str) -> str:
    """Never more than was found (carries in web/src/part/words.ts)."""
    if b["limit"] is None:
        return i18n.t(lang, "{n} kattan fazla", n=short(b["limit_tried"], lang))
    by = 100 if b["limit"] < 1 else 10
    return i18n.t(lang, "en az {n} kat" if b["limit_by"] is None and b["limit"] > 1 else "{n} kat", n=short(math.floor(b["limit"] * by + 1e-9) / by, lang))


def beyond_lines(b: dict, lang: str, slender: bool = False) -> tuple[list[str], str, str]:
    """(what is said, the name of the margin, the note about the curve): sayBeyond in web/src/part/words.ts.
    `slender`: the part buckles before it yields."""
    def t(key, **kw):
        return i18n.t(lang, key, **kw)

    p, s, torn = short(math.floor(100 * (b["limit"] or 0) + 1e-9), lang), short(100 * b["strain_limit"], lang), b["limit_by"] == beyond.STRETCH
    if b["code"] == beyond.YIELDS:
        out = [t("Parça yer yer kalıcı şekil değiştiriyor, ama yükü taşıyor.")]
    elif b["code"] == beyond.ELASTIC:
        out = [t("Akmanın tam sınırında: kalıcı şekil değişimi çıkmadı, parça yükü taşıyor.")]
    elif torn:
        out = [t("Parça bu yükü taşımıyor: yükün %{p} kadarından sonra malzemenin kalıcı uzaması bir yerde %{s} sınırını geçiyor.", p=p, s=s)]
    else:
        out = [t("Parça bu yükü taşımıyor: yükün %{p} kadarına gelince çöküyor.", p=p)]
    if slender:
        out.append(t("Bu ince parça akmadan önce burkulabilir (yana kaçıp çökebilir); bu bölüm yalnız akmaya bakıyor."))
    if not b["settled"] and b["code"] != beyond.BREAKS:
        out.append(t("Ağ yetersiz: bu sayılar yaklaşık."))
    if b["edge"]:
        out.append(t("Sabitlediğin yüzeyin kenarında kalıcı uzama %{s} sınırını geçiyor. Orası için kesin karar verilemez.", s=s))
    if b["large"]:
        out.append(t("Şekil değişimi parçanın kalınlığına göre büyük; bu hesap küçük şekil değişimi için, şaşabilir."))
    return (out, t("Taşıma payı: yük bu katına çıkınca malzeme bir yerde %{s}’ten çok uzar", s=s) if torn else t("Taşıma payı: yük bu katına çıkınca parça çöker"),
            t("Aktıktan sonrası için malzemenin çekme testindeki eğrisi kullanıldı.") if b["curve"] else
            t("Bu malzemenin çekme eğrisi yok. Aktıktan sonra hiç pekleşmediği kabul edildi, gerçek parça biraz daha dayanıklıdır."))


def _direction(q: dict, lang: str) -> str:
    if q["dir"] == "n":
        return i18n.t(lang, "Dik") if q["sign"] == 1 else i18n.t(lang, "Dik, dışarı doğru")
    if q["dir"] == "v":
        return "(" + "; ".join(local(f"{v + 0:.2f}", lang) for v in np.round(q["sign"] * way_of("v", q["way"], None), 2)) + ")"
    return ("+" if q["sign"] == 1 else "−") + q["dir"]


def build(folder: Path, lang: str = "tr"):
    from simlink.report import Heading, Image, Para, Report, Table, _chart, _when
    folder = Path(folder)

    def t(key, **kw):
        return i18n.t(lang, key, **kw)

    inputs = json.loads((folder / "inputs.json").read_text(encoding="utf-8"))
    view = json.loads((folder / "parca.json").read_text(encoding="utf-8"))
    res = pd.read_csv(folder / "results.csv", encoding="utf-8-sig")
    r = res.iloc[0]
    setup, mat = inputs["part"], inputs["part"]["material"]
    swept = bool(setup.get("sweep"))
    of_file = json.loads((folder / "parca_dosya.json").read_text(encoding="utf-8"))["faces"] if setup.get("sizes") else view["faces"]
    faces = {f["id"]: f for f in view["faces"]}
    mats, bodies = setup.get("materials") or [], view.get("bodies") or []
    many = bool(mats)

    def place(i: int) -> str:
        return (body_name(bodies[faces[i]["body"] - 1], lang) + ": " if many else "") + face_name(faces[i], lang)

    rep = Report(t("SimLink raporu — {şablon}", şablon=view["name"]), " · ".join(x for x in (_when(folder, lang), t("klasör: {ad}", ad=folder.name)) if x), lang=lang)
    add, n = rep.blocks.append, 0

    def head(text):
        nonlocal n
        n += 1
        add(Heading(f"{n}. {text}"))

    pics, warps = drawn(folder, lang)
    past = None

    def scaled(warp):
        add(Para(t("Şekil değişimi görünsün diye {k} kat büyütüldü.", k=short(warp, lang)) if warp > 1 else
                 t("Şekil değişimi gerçek ölçüsünde gösteriliyor.") if warp == 1 else t("Şekil değişimi ekrana sığsın diye küçültüldü."), muted=True))

    head(t("Sonuç"))
    if swept:
        for block in sweep_blocks(folder, setup, of_file, res, lang):
            add(block)
    elif r["durum"] != "tamam":
        add(Para(i18n.tr(lang, "" if pd.isna(r.get("mesaj")) else str(r["mesaj"]))))
    else:
        o = {k: None if pd.isna(r.get(k)) else float(r[k]) for k in READ}
        mesh = pd.read_csv(folder / "ag_gecmisi.csv", encoding="utf-8-sig")
        solved = mesh[mesh["deger"].notna()]
        each = assembly.read(folder) if many else []
        if many and not each:
            raise ValueError(f"{assembly.NAME} is missing")
        thick = 2 * view["volume"] / view["area"]
        say = assembly_summary(o, each, [m["sy"] for m in mats], thick) if each else summary(o, solved["deger"].tolist(), mat["sy"], thick)
        if not each and say["code"] == "over":  # a finer mesh may have brought it below yield since
            past = beyond.read(folder)
        lines = assembly_lines(say, bodies, not setup.get("loose"), lang) if each else verdict_lines(say, o, lang)
        add(Para(lines[0]))
        for line in lines[1:]:
            add(Para(line, muted=True))
        about = "" if say["settled"] else f" ({t('yaklaşık')})"
        moves = solved["u_max"].tolist() if "u_max" in solved else []
        still = len(moves) > 1 and abs(moves[-1] - moves[-2]) <= 0.02 * abs(moves[-2])
        if each:
            add(Table([t("Parça"), t("Gerilme"), t("Güvenlik")],
                      [[body_name(b, lang), f"{short(q['s'], lang)} MPa" + ("" if q["settled"] else f" ({t('yaklaşık')})"), factor_text(q["factor"], lang)] for b, q in zip(bodies, say["bodies"])]))
        rows = [[(t("Kenardan uzakta") if say["edge_higher"] else t("En yüksek gerilme")) + about, f"{short(o['s_watch'], lang)} MPa"]]
        if each:  # said body by body above
            rows = []
        elif say["edge_higher"]:
            rows.append([t("Sabit kenarda"), f"{short(o['s_edge'], lang)} MPa"])
        rows += [*([[t("Güvenlik katsayısı, burkulmaya göre"), short(say["buckle"], lang)]] if each and say["by_buckle"] else [] if each else [[t("Güvenlik katsayısı, burkulmaya göre") if say["by_buckle"] else t("Güvenlik katsayısı, kenardan uzakta") if say["code"] == "edge" else t("Güvenlik katsayısı"), "–" if say["factor"] is None else short(say["factor"], lang)]]),
                 [t("En çok yer değiştirme") + ("" if still else f" ({t('yaklaşık')})"), f"{short(o['u_max'], lang)} mm"],
                 [t("Ağ"), t("oturdu") if say["settled"] and still else t("yetersiz")]]
        add(Table([t("Sonuç"), t("Değer")], rows))
        if "deform" in pics:
            add(Image(pics["vonmises"], t("Gerilme (von Mises)"), 8.4))
            add(Image(pics["deform"], t("Yer değiştirme"), 8.4))
            scaled(warps[""])

    if past:
        head(t("Akmadan sonrası"))
        lines, margin, note = beyond_lines(past, lang, say["buckle"] is not None)
        add(Para(lines[0]))
        for line in lines[1:]:
            add(Para(line, muted=True))
        add(Table([t("Sonuç"), t("Değer")], [[margin, carries(past, lang)],
                                             [t("Taşıyabildiği son yükte yer değiştirme") if past["u_left"] is None else t("Tam yükte en çok yer değiştirme"), f"{short(past['u_max'], lang)} mm"],
                                             [t("Yük kalkınca kalan eğilme"), "–" if past["u_left"] is None else f"{short(past['u_left'], lang)} mm"],
                                             [t("Parçanın kalıcı şekil değiştiren kısmı"), t("%{v}", v=short(past["yielded_pct"], lang))],
                                             [t("En çok kalıcı şekil değişimi"), t("%{v}", v=short(100 * past["strain"], lang))]]))
        if "past_plastic" in pics:
            add(Image(pics["past_vonmises"], t("Gerilme (von Mises), akmadan sonrası hesabıyla"), 8.4))
            add(Image(pics["past_plastic"], t("Kalıcı şekil değişimi"), 8.4))
            scaled(warps["past_"])
        add(Para(note, muted=True))

    head(t("Parça ve malzeme"))
    if swept:
        add(Para(t("Boyutlar, hacim ve kütle, aralık uygulanmadan önceki parçanındır."), muted=True))
    rows = [[t("Ölçüler"), " × ".join(short3(v, lang) for v in view["size"]) + " mm"], [t("Hacim"), f"{_whole(view['volume'])} mm³"]]
    grams = (sum(m["rho"] * b["volume"] for m, b in zip(mats, bodies)) / 1000 if all(m["rho"] for m in mats) else None) if many else mat["rho"] * view["volume"] / 1000 if mat["rho"] else None
    if grams:
        rows.append([t("Kütle"), f"{short(grams / 1000, lang)} kg" if grams >= 1000 else f"{short(grams, lang)} g"])
    if many:
        add(Table([t("Özellik"), t("Değer")], list(rows)))  # what follows is of one material
        add(Table([t("Parça"), t("Malzeme"), "E (MPa)", "ν", t("Akma (MPa)")],
                  [[body_name(b, lang), i18n.tr(lang, m["name"]) if m["name"] else "–", _whole(m["E"]), local(f"{m['nu']:.4g}", lang), local(format(m["sy"], ".4g"), lang) if m["sy"] else t("girilmedi")]
                   for b, m in zip(bodies, mats)]))
        loose = {tuple(p) for p in setup.get("loose") or []}
        add(Table([t("Bağlantı"), t("Tür")], [[" – ".join(body_name(bodies[p[k] - 1], lang) for k in "ab"), t("Ayrılabilir") if (p["a"], p["b"]) in loose else t("Yapışık")] for p in view["pairs"]]))
        if view.get("lapped"):
            add(Para(t("Bazı parçalar iç içe geçiyor. Ortak yer küçük olan parçaya verildi."), muted=True))
    elif mat["name"]:
        rows.append([t("Malzeme"), i18n.tr(lang, mat["name"])])
    rows += [["E", f"{_whole(mat['E'])} MPa"], ["ν", local(f"{mat['nu']:.4g}", lang)],
             [t("Akma gerilmesi"), f"{local(format(mat['sy'], '.4g'), lang)} MPa" if mat["sy"] else t("girilmedi")]]
    if mat["rho"]:
        rows.append([t("Yoğunluk"), f"{local(format(mat['rho'], '.4g'), lang)} g/cm³"])
    if not many:
        add(Table([t("Özellik"), t("Değer")], rows))

    sizes = {k: v for k, v in (setup.get("sizes") or {}).items() if not swept or k not in setup["sweep"]["keys"]}
    if sizes:
        head(t("Değiştirilen ölçüler"))
        add(Table([t("Yer"), t("Dosyada"), t("Çözülen")], size_rows(of_file, sizes, lang)))

    head(t("Tutulan yer ve yükler"))
    rows = [[t("Sabit"), place(i), "–", "–", "–"] for i in setup["fixed"]]
    around = False
    for q in setup["loads"]:
        total = q["value"] * faces[q["face"]]["area"] if q["unit"] == "MPa" else q["value"]
        star = q["unit"] == "MPa" and not faces[q["face"]]["normal"]
        around |= star
        rows.append([t("Yük"), place(q["face"]), f"{short(q['value'], lang)} {q['unit']}", f"{short(total, lang)} N{' *' if star else ''}", _direction(q, lang)])
    if setup.get("weight"):
        w = weight_of(1000 * grams, 1.0) if many else weight_of(view["volume"], mat["rho"])
        rows.append([t("Kendi ağırlığı"), t("Bütün parçalar") if many else t("Bütün parça"), f"{short(w / G, lang)} kg", f"{short(w, lang)} N", _direction(setup["weight"], lang)])
    add(Table(["", t("Yüzey"), t("Büyüklük"), t("Toplam"), t("Yön")], rows))
    if around:
        add(Para(t("* Eğri yüzeye yayılan toplam. Basınç yüzeyi her yandan ittiği için bu kuvvetler birbirini kısmen ya da tamamen götürür."), muted=True))
    loose = [q["play"] for q in setup["loads"] if q.get("play")]
    if loose:
        add(Para(t("Pim boşluğu {mm} mm: pim deliğe kuvvetin yönünde, dar bir yerden yaslanır.", mm=" / ".join(short(v, lang) for v in loose)), muted=True))
    if any(q["unit"] == "N" and q.get("pin") and not q.get("play") and faces[q["face"]]["kind"] == "hole" for q in setup["loads"]):
        add(Para(t("Deliğe yana doğru verilen kuvvet, boşluksuz bir pimin yaslandığı yarıya biner."), muted=True))
    if "setup" in pics:
        add(Image(pics["setup"], t("Mavi: sabit yüzey, turuncu: yük"), 10))

    if r["durum"] == "tamam" and not swept:
        head(t("Ağ yakınsaması"))
        rows, before = [], None
        about = ""
        if each and len(each) == len(solved):  # the body the result is about, on every mesh the same one
            mesh, about = mesh.copy(), body_name(bodies[say["body"] - 1], lang) + ": "
            mesh.loc[solved.index, "deger"] = [float(row[say["body"] - 1]["s"]) for row in each]
            solved = mesh[mesh["deger"].notna()]
        for _, m in mesh.iterrows():
            v = None if pd.isna(m["deger"]) else float(m["deger"])
            change = "–" if v is None or not before else t("%{v}", v=short(100 * (v - before) / before, lang))
            rows.append([t("{n}. ağ", n=int(m["ag"])), "–" if pd.isna(m["eleman_sayisi"]) else _whole(m["eleman_sayisi"]), "–" if v is None else short(v, lang), change])
            before = v or before
        add(Table([t("ağ"), t("eleman"), about + t("gerilme (MPa)"), t("değişim")], rows))
        if len(solved) > 1:
            add(Image(_chart([{"x": solved["eleman_sayisi"], "y": solved["deger"], "name": about + (t("Kenardan uzakta en yüksek gerilme") if say["edge_higher"] else t("En yüksek gerilme")), "marker": "o", "own": True}],
                             t("Eleman sayısı"), t("gerilme (MPa)"), lang=lang, comma=lang == "tr"), t("Ağ sıklaştıkça gerilme"), 11))

    head(t("Bu hesap neyi kapsamıyor"))
    buckled = "buckle_ok" in res and (res["buckle_ok"][res["durum"] == "tamam"] == 1).all()
    add(Para(t("Akmadan sonrası küçük şekil değişimi kabulüyle hesaplandı. Tekrarlı yükte yorulma, burkulma ve parçalar arası temas hesaba katılmadı.") if past else
             t("Hesap akmaya kadar geçerlidir. Burkulma ideal, kusursuz parça için arandı. Tekrarlı yükte yorulma ve cıvataların sıkma kuvveti hesaba katılmadı. Birbirine tam değmeyen parçalar bağlı sayılmadı.") if many and buckled else
             t("Hesap akmaya kadar geçerlidir. Burkulma ideal, kusursuz parça için arandı. Tekrarlı yükte yorulma ve parçalar arası temas hesaba katılmadı.") if buckled else
             t("Hesap akmaya kadar geçerlidir. Tekrarlı yükte yorulma, burkulma ve cıvataların sıkma kuvveti hesaba katılmadı. Birbirine tam değmeyen parçalar bağlı sayılmadı.") if many else
             t("Hesap akmaya kadar geçerlidir. Tekrarlı yükte yorulma, burkulma ve parçalar arası temas hesaba katılmadı.")))
    if not setup.get("weight"):
        add(Para(t("Parçanın kendi ağırlığı da hesaba katılmadı.")))
    return rep


if __name__ == "__main__":
    draw(Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]))
