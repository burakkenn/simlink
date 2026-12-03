"""SimLink: Python'dan ANSYS'e parametre çalışması. Çalıştırma: SimLink masaüstü kısayolu."""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from simlink import materials, runner, session
from simlink.references import kt_net_heywood
from simlink.sweep import MAX_SWEPT, grid
from simlink.templates.plate import PLATE
from simlink.templates.tensile import make_tensile

ROOT = Path(__file__).resolve().parent
MF_SAMPLE = ROOT.parent / "materialfit" / "samples" / "ornek_celik.csv"
UPLOADS = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "SimLink" / "uploads"
STATUS_COLORS = {"tamam": "#d9f2d9", "geçersiz": "#eeeeee", "hata": "#f8d0d0", "yakınsamadı": "#fbe7c6"}

st.set_page_config(page_title="SimLink", page_icon="🔗", layout="wide")
st.title("SimLink")
st.caption("Python'dan ANSYS'e: modeli kod kurar, çözer, el hesabıyla karşılaştırır. "
           "ANSYS lisansı için **İTÜ VPN açık olmalı.**")

choice = st.radio("Analiz", ["Delikli plaka", "Çekme numunesi"], horizontal=True)


def param_inputs(template, key_prefix: str) -> dict:
    """One number box per parameter, three per row."""
    values = {}
    cols = st.columns(3)
    for i, ps in enumerate(template.params):
        values[ps.name] = cols[i % 3].number_input(
            f"{ps.label} [{ps.unit}]", min_value=float(ps.min), max_value=float(ps.max),
            value=float(ps.default), key=f"{key_prefix}_{ps.name}", format="%g")
    return values


def save_upload(up) -> Path:
    UPLOADS.mkdir(parents=True, exist_ok=True)
    path = UPLOADS / Path(up.name).name
    path.write_bytes(up.getvalue())
    return path


def material_section():
    """Returns a Material or None (with the reason shown on screen)."""
    st.subheader("Malzeme")
    src = st.radio("Malzeme kaynağı", ["Çekme testi dosyası (MaterialFit)", "Workbench CSV tablosu"],
                   horizontal=True)
    try:
        if src.startswith("Çekme"):
            from materialfit.io import guess_columns, load_table
            up = st.file_uploader("Test dosyası (CSV, TXT, Excel)", type=["csv", "txt", "xlsx", "xls"],
                                  key="test_file")
            sample = up is None and MF_SAMPLE.exists()
            if up is None and not sample:
                st.info("Bir test dosyası yükle.")
                return None
            path = MF_SAMPLE if sample else save_upload(up)
            if sample:
                st.caption("Dosya yüklenmedi; MaterialFit örnek çelik verisi kullanılıyor.")
            cols = list(load_table(path.read_bytes(), path.name).columns)
            mode_label = st.radio("Veri türü", ["Kuvvet–uzama", "Gerilme–gerinim"], horizontal=True)
            mode = "force_extension" if mode_label == "Kuvvet–uzama" else "stress_strain"
            xi, yi = guess_columns(cols)
            c1, c2, c3, c4, c5 = st.columns(5)
            x_col = c1.selectbox("Uzama (mm)" if mode == "force_extension" else "Gerinim", cols, index=xi)
            y_col = c2.selectbox("Kuvvet (N)" if mode == "force_extension" else "Gerilme (MPa)", cols, index=yi)
            A0 = L0 = None
            if mode == "force_extension":
                A0 = c3.number_input("Test A₀ (mm²)", min_value=0.0, value=78.5 if sample else 0.0, format="%g")
                L0 = c4.number_input("Test L₀ (mm)", min_value=0.0, value=50.0 if sample else 0.0, format="%g")
            nu = c5.number_input("Poisson oranı ν", min_value=0.0, max_value=0.49, value=0.30, key="nu_t")
            mat = materials.material_from_test(path, mode, x_col, y_col, nu=nu, A0=A0, L0=L0)
        else:
            up = st.file_uploader("MaterialFit'in Workbench CSV çıktısı", type=["csv"], key="wb_csv")
            c1, c2 = st.columns(2)
            E = c1.number_input("E (MPa)", min_value=1.0, value=200000.0, format="%g")
            nu = c2.number_input("Poisson oranı ν", min_value=0.0, max_value=0.49, value=0.30, key="nu_c")
            if up is None:
                st.info("CSV tablosunu yükle. Bu yolda test eğrisi olmadığı için karşılaştırma grafiği çizilmez.")
                return None
            mat = materials.material_from_csv(save_upload(up), E=E, nu=nu)
    except ValueError as exc:
        st.error(str(exc))
        return None
    st.success(f"Malzeme hazır: E = {mat.E / 1000:.0f} GPa, akma ≈ {mat.table.iloc[0, 1]:.0f} MPa "
               f"({mat.source})")
    return mat


def sweep_section(template, base: dict) -> list[dict]:
    st.subheader("Parametre taraması")
    names = {ps.label: ps for ps in template.params}
    picked = st.multiselect(f"Taranacak parametreler (en fazla {MAX_SWEPT}; boş bırakırsan tek çözüm)",
                            list(names), max_selections=MAX_SWEPT)
    sweep = {}
    for label in picked:
        ps = names[label]
        c1, c2, c3 = st.columns(3)
        a = c1.number_input(f"{ps.name} başlangıç", value=float(ps.default) / 2, format="%g", key=f"a_{ps.name}")
        b = c2.number_input(f"{ps.name} bitiş", value=float(ps.default) * 2, format="%g", key=f"b_{ps.name}")
        n = c3.number_input(f"{ps.name} adım sayısı", min_value=1, max_value=20, value=5, key=f"n_{ps.name}")
        sweep[ps.name] = (a, b, int(n))
    cases = grid(base, sweep)
    st.caption(f"Toplam {len(cases)} durum çözülecek (her biri ağ kontrolü için iki kez).")
    return cases


def fmt(v):
    """Plain numbers (39740, not 3.974e+04); small ones with 4 significant digits."""
    if not isinstance(v, float):
        return v
    if v.is_integer() or 1000 <= abs(v) < 1e9:
        return f"{v:.0f}"
    return f"{v:.4g}"


# ------------------------------------------------------------------ inputs
material = None
if choice == "Delikli plaka":
    template = PLATE
else:
    material = material_section()
    template = make_tensile(material) if material is not None else None

if template is not None:
    st.subheader("Geometri ve yük")
    with st.expander("Model nasıl kuruldu?"):
        st.markdown(template.explanation_md)
    base = param_inputs(template, template.key)
    cases = sweep_section(template, base) if template.key == "plate" else [base]

    if st.button("Çöz", type="primary"):
        bar = st.progress(0.0, text="ANSYS başlatılıyor…")
        try:
            results, folder = runner.run_study(
                template, cases, mapdl_factory=session.start_mapdl,
                progress=lambda i, n: bar.progress(i / n, text=f"{i}/{n} durum çözüldü"))
        except session.MapdlUnavailable as exc:
            bar.empty()
            st.error(str(exc))
        else:
            bar.empty()
            st.session_state["run"] = {"key": template.key, "results": results, "folder": folder,
                                       "material": material}

# ------------------------------------------------------------------ results
run = st.session_state.get("run")
if run and template is not None and run["key"] == template.key:
    results, folder = run["results"], run["folder"]
    st.subheader("Sonuçlar")
    n_ok = sum(r.status == "tamam" for r in results)
    st.write(f"{n_ok}/{len(results)} durum başarıyla çözüldü. Klasör: `{folder}`")
    rows = []
    for r in results:
        row = {"durum": r.status, "uyarılar": ", ".join(r.flags)}
        row.update(r.params)
        row.update({k: v for k, v in r.outputs.items() if not isinstance(v, (list, tuple))})
        row.update({"referans": r.reference, "referans sapma %": r.ref_error_pct,
                    "ağ değişimi %": r.mesh_change_pct, "mesaj": r.message})
        rows.append(row)
    df = pd.DataFrame(rows)
    paint = lambda color: f"background-color: {color}; color: #111" if color else ""  # noqa: E731
    st.dataframe(df.style.format(fmt, na_rep="")
                 .map(lambda v: paint(STATUS_COLORS.get(v, "")), subset=["durum"])
                 .map(lambda v: paint("#fbe7c6" if v else ""), subset=["uyarılar"]),
                 hide_index=True, use_container_width=True)
    csv = folder / "results.csv"
    if csv.exists():
        st.download_button("Sonuç tablosunu indir (CSV)", csv.read_bytes(), file_name="results.csv",
                           mime="text/csv")

    ok = [r for r in results if r.status in ("tamam", "yakınsamadı") and r.outputs]
    if run["key"] == "plate" and ok:
        xs = [r.params["d"] / r.params["W"] for r in ok]
        fig = go.Figure()
        fig.add_scatter(x=xs, y=[r.outputs["kt_net"] for r in ok], mode="markers+lines", name="ANSYS (SimLink)",
                        line=dict(color="#e8833a"))
        dw = np.linspace(0.02, 0.9, 100)
        fig.add_scatter(x=dw, y=[kt_net_heywood(v, 1.0) for v in dw], mode="lines", name="Heywood (el hesabı)",
                        line=dict(dash="dash", color="#9aa0a6"))
        fig.update_layout(xaxis_title="d/W", yaxis_title="Kt_net", height=420)
        st.plotly_chart(fig, use_container_width=True)
    if run["key"] == "tensile" and ok:
        r = ok[0]
        fig = go.Figure()
        e, s = zip(*r.outputs["eng_curve"])
        fig.add_scatter(x=e, y=s, mode="lines", name="ANSYS (SimLink)", line=dict(color="#e8833a"))
        mat = run["material"]
        if mat is not None and mat.eng_strain is not None:
            fig.add_scatter(x=mat.eng_strain, y=mat.eng_stress, mode="lines", name="Test",
                            line=dict(dash="dash", color="#9aa0a6"))
        fig.update_layout(xaxis_title="Mühendislik gerinimi [-]", yaxis_title="Mühendislik gerilmesi [MPa]",
                          height=420)
        st.plotly_chart(fig, use_container_width=True)
        if "max_diff_pct" in r.outputs:
            st.write(f"Test eğrisinden en büyük fark (UTS'ye kadar): **%{r.outputs['max_diff_pct']:.2f}**, "
                     f"UTS farkı: **%{r.outputs['uts_diff_pct']:.2f}**")
