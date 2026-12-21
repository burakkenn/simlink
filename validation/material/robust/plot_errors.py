"""Draw docs/validation-errors.png and print the median errors quoted in the READMEs.

The figure is drawn twice: validation-errors.png for README.md (English) and validation-errors.tr.png for
README.tr.md (Turkish).

Reads the committed results.csv, so no raw data is needed. Needs matplotlib (not an app dependency).
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
DOCS = HERE.parents[3] / "docs" / "img" / "material"
INK, MUTED, GRID, MARK = "#1c2430", "#5f6b7a", "#e6e9ee", "#0f9d87"

d = pd.read_csv(HERE / "results.csv")
d = d[d["test"].str.endswith("+devam")]  # full curves: extensometer, then crosshead once it was removed
ROWS = [(("Young's modulus E", "Elastisite modülü E"), "E_GPa", "ref_E"),
        (("Yield strength Rp0.2", "Akma dayanımı Rp0,2"), "Rp02", "ref_Rp02"),
        (("UTS", "Çekme dayanımı UTS"), "UTS", "ref_Rm")]

plt.rcParams.update({"font.family": "Segoe UI", "font.size": 11, "text.color": INK,
                     "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": INK})


def draw(tr: bool):
    def L(en, turkish):
        return turkish if tr else en

    def pct(x):
        return "%" + x.replace(".", ",") if tr else x + " %"

    fig, ax = plt.subplots(figsize=(9.6, 4.2), dpi=170)
    rng = np.random.default_rng(0)  # vertical jitter only, to separate overlapping points
    for y, (labels, col, ref) in zip((2, 1, 0), ROWS):
        s = d[["test", col, ref]].dropna()
        err = ((s[col] / s[ref] - 1).abs() * 100).to_numpy()
        med = float(np.median(err))
        if not tr:
            print(f"{labels[0]}: n = {len(err)}, median {med:.3f} %, max {err.max():.2f} %, above 5 %: {(err > 5).sum()}")
        ax.scatter(err, y + rng.uniform(-0.17, 0.17, len(err)), s=46, color=MARK, alpha=0.75,
                   edgecolor="white", linewidth=1, zorder=3)
        ax.plot([med, med], [y - 0.3, y + 0.3], color=INK, lw=2.2, zorder=4)
        ax.text(med, y + 0.34, L("median ", "medyan ") + pct(f"{med:.2g}"), ha="center", va="bottom", fontsize=10.5,
                weight="bold")
        ax.text(45, y, f"n = {len(err)}\n" + L("max ", "en büyük ") + pct(f"{err.max():.2g}"), ha="left",
                va="center", fontsize=10, color=MUTED)
    for y in (2, 1):
        ax.annotate("B_01, B_02\n(CuZn21Si3P)", (15, y - 0.2), (15, y - 0.5), ha="center", va="center", fontsize=9,
                    color=MUTED)
    ax.set_xscale("log")
    ax.set_xlim(0.003, 40)
    ax.set_ylim(-0.5, 2.75)
    ax.set_xticks([0.01, 0.1, 1, 10], [pct(x) for x in ("0.01", "0.1", "1", "10")])
    ax.set_yticks([2, 1, 0], [r[0][tr] for r in ROWS])
    ax.set_xlabel(L("Absolute difference from the laboratory-reported value (log scale)",
                    "Laboratuvarın bildirdiği değerden mutlak fark (logaritmik ölçek)"))
    ax.grid(axis="x", color=GRID, lw=1)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.set_title(L("MaterialFit vs. laboratory-reported values, one point per specimen",
                   "MaterialFit ve laboratuvar değerleri, her nokta bir numune"), loc="left", fontsize=12.5,
                 weight="bold", pad=12)
    fig.tight_layout()
    fig.savefig(DOCS / L("validation-errors.png", "validation-errors.tr.png"), facecolor="white")
    plt.close(fig)


draw(False)
draw(True)
