"""Robustness run: real public files of very different kinds, loaded the way a user would (see README)."""
import glob, os, re, sys
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)
from materialfit.io import load_table, load_tables, to_engineering
from materialfit.pipeline import analyze

RAW = os.path.join(ROOT, "validation", "material", "raw", "robust")
rows = []

def run(name, path, mode, x, y, A0=None, L0=None, ref=None, Z=None, x2=None, block=0):
    r = dict(test=name)
    try:
        df = load_tables(path, path)[block]
        xc = df.columns[x] if isinstance(x, int) else x
        yc = df.columns[y] if isinstance(y, int) else y
        x2c = (df.columns[x2] if isinstance(x2, int) else x2) if x2 is not None else None
        c = to_engineering(df, mode, xc, yc, A0=A0, L0=L0, x2_col=x2c)
        a = analyze(c, reduction_area=Z)
        r.update(n=len(c.stress), E_GPa=a.elastic.E / 1000, Rp02=a.yld.rp02 if a.yld else None, UTS=a.props.uts,
                 Ag=a.props.uniform_elongation * 100, A=a.props.fracture_elongation * 100,
                 ReH=a.yld.upper_yield if a.yld else None, ReL=a.yld.lower_yield if a.yld else None,
                 warn=" | ".join(str(w) for w in a.warnings))
    except Exception as e:
        r["warn"] = f"HATA {type(e).__name__}: {e}"
    if ref:
        r.update({f"ref_{k}": v for k, v in ref.items()})
    rows.append(r)

# 1) S355 (Zenodo 6778336): machine export, force kN, extensometer in %, crosshead mm; S0 & refs from protocol
s355 = {"Zx2": (120.443771, 379, 504, 199), "Zx3": (120.395967, 379, 504, 199), "Zx4": (120.014479, 388, 519, 196)}
for k, (S0, reh, rm, E) in s355.items():
    f = os.path.join(RAW, "s355", "01_primary_data", f"{k}.csv")
    ref = dict(E=E, ReH=reh, Rm=rm)
    # a) the obvious-looking choice: extensometer % as x, load kN as y, "force_extension" with S0, L0=50
    run(f"S355 {k} kN+ext%", f, "force_extension", 3, 2, A0=S0, L0=50, ref=ref)
    # b) crosshead mm + load kN
    run(f"S355 {k} kN+crosshead", f, "force_extension", 1, 2, A0=S0, L0=50, ref=ref)
    run(f"S355 {k} kN+ext% +devam", f, "force_extension", 3, 2, A0=S0, L0=50, ref=ref, x2=1)
    # c) what a careful user would have to do by hand: N and mm
    df = load_table(f, f); g = os.path.join(RAW, "s355", f"{k}_N_mm.csv")
    pd.DataFrame({"ext_mm": df.iloc[:, 3] / 100 * 50, "F_N": df.iloc[:, 2] * 1000}).to_csv(g, index=False)
    run(f"S355 {k} N+mm (elle)", g, "force_extension", 0, 1, A0=S0, L0=50, ref=ref)

# 2) Cast copper alloys (Zenodo 10820299): BAM .lis, stress MPa + strain %, header has Rp0.2/Rm/A/Z/mE
for f in sorted(glob.glob(os.path.join(RAW, "kupfer", "Tensile test", "Primary data", "*.lis"))):
    txt = open(f, encoding="latin-1").read()
    def val(key):
        m = re.search(key + r"[^\n]*?\t([\d,]+)\s*$", txt, re.M)
        return float(m.group(1).replace(",", ".")) if m else None
    mat = re.search(r"Werkstoff\s+(\S+)", txt).group(1)
    ref = dict(E=val(r"\(mE\)"), Rp02=val(r"\(Rp0,2\)"), Rm=val("Zugfestigkeit"), A=val("Bruchdehnung"), Z=val("Brucheinsch"))
    name = f"Cu {os.path.basename(f)[8:12]} {mat}"
    run(name, f, "stress_strain", "Dehnung (%)", "Spannung (MPa)", ref=ref)
    run(name + " +devam", f, "stress_strain", "Dehnung (%)", "Spannung (MPa)", ref=ref, x2="Weg (mm)")

# 3) Eurofer97 (Zenodo 21239964): eng curves at 25 C and 300 C, three header rows
f = os.path.join(RAW, "eurofer", "tensiles_E97.csv")
run("Eurofer 25C", f, "stress_strain", 0, 1)
run("Eurofer 300C", f, "stress_strain", 2, 3)

# 4) Copper load-unload (Zenodo 17486793) first sheet
f = os.path.join(RAW, "cu_cyclic", "Stress-strain-data.xlsx")
run("Cu boşaltmalı", f, "stress_strain", 1, 2)

# 5) Polymer (Zenodo 11393042): wrong material on purpose + metadata-heavy export
# Shimadzu export: sizes/results tables first, then 5 specimens one after another; Rm from the file
f = os.path.join(RAW, "polymer", "t0036_01.csv")
for k, rm in enumerate([39.8, 40.0, 39.9, 40.1, 39.9]):
    run(f"Polimer #{k + 1}", f, "force_extension", "Ext.1 (mm)", "Force (N)", A0=10.25, L0=50,
        ref=dict(Rm=rm), x2="Stroke (mm)", block=k)

out = pd.DataFrame(rows)
pd.set_option("display.width", 300); pd.set_option("display.max_colwidth", 140)
print(out.drop(columns=["warn"] + [c for c in out.columns if c in ("ReH", "ReL")]).round(3).to_string(index=False))
print()
for r in rows:
    print(f"- {r['test']}: {r.get('warn','')}")
out.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results.csv"), index=False)
