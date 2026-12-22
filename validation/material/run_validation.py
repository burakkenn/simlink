"""Run the Material step's analysis on public real tensile datasets (see README.md in this folder)."""
import glob, os, sys
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from materialfit.io import load_table, to_engineering
from materialfit.pipeline import analyze

RAW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "raw")

def run(name, df, x, y):
    try:
        c = to_engineering(df, "stress_strain", x, y)
        a = analyze(c)
        return dict(test=name, E_GPa=a.elastic.E/1000, R2=a.elastic.r2, Rp02=a.yld.rp02, UTS=a.props.uts,
                    Ag_pct=a.props.uniform_elongation*100, A_pct=a.props.fracture_elongation*100,
                    n_holl=a.hollomon.params["n"] if a.hollomon else None,
                    warn=" | ".join(w for w in a.warnings if "kesildi" not in w))
    except Exception as e:
        return dict(test=name, warn=f"HATA: {e}")

rows = []
for f in sorted(glob.glob(os.path.join(RAW, "al6061", "T_020_*.csv"))):
    df = load_table(f, f)
    rows.append(run("Al6061 " + os.path.basename(f)[:9], df, df.columns[0], df.columns[1]))
qp = load_table(os.path.join(RAW, "qp1000", "QP1000_Uniaxial_Biaxial_Strain_Stress_R.csv"), "x.csv")
for d in ("RD", "DD", "TD"):
    rows.append(run(f"QP1000 {d}", qp, f"{d}_Eng_Strain_%", f"{d}_Eng_Stress_MPa"))
out = pd.DataFrame(rows)
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 90)
print(out.round(3).to_string(index=False))
out.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results.csv"), index=False)
