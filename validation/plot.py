"""Draw the validation figures of the README from the CSV files in this folder (no ANSYS needed)."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
IMG = HERE.parent / "docs" / "img"
TESTS = HERE.parent / "docs" / "veri" / "AP50"
INK, MUTED, GRID = "#1c2430", "#5f6b7a", "#e6e9ee"
BEFORE, AFTER, LIMIT = "#c2571a", "#0f9d87", "#5f6b7a"
plt.rcParams.update({"font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 10.5, "text.color": INK,
                     "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED, "axes.edgecolor": GRID,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
                     "axes.axisbelow": True, "axes.titlelocation": "left", "axes.titleweight": "bold",
                     "axes.titlesize": 11.5, "xtick.major.size": 0, "ytick.major.size": 0, "legend.frameon": False})


def save(fig, name):
    fig.tight_layout()
    fig.savefig(IMG / name, dpi=170, facecolor="white", bbox_inches="tight")
    plt.close(fig)


def calibration():
    """Error before/after the calibration, and the error of every trial of the search."""
    specimens = ("T_020_E_2", "T_020_A_1")
    runs = {s: pd.read_csv(HERE / "al6061" / f"{s}_trials.csv") for s in specimens}
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(10, 4.1), gridspec_kw={"width_ratios": [1, 1.25]})
    for i, s in enumerate(specimens):
        y = runs[s]["mean_abs_diff_pct"]
        for dx, v, c, label in ((-0.19, y[0], BEFORE, "Before calibration"), (0.19, y[1:].min(), AFTER, "After calibration")):
            ax.bar(i + dx, v, 0.35, color=c, label=label if i == 0 else None)
            ax.text(i + dx, v + 0.1, f"{v:.1f} %", ha="center", va="bottom", weight="bold")
    ax.axhline(2, color=LIMIT, ls=":", lw=1.5)
    ax.set_xticks([0, 1], ["T_020_E_2\naccepted", "T_020_A_1\nnot accepted"], color=INK)
    ax.set_ylim(0, 7.6)
    ax.set_ylabel("Mean |difference| after the force peak (%)")
    ax.grid(axis="x", visible=False)
    ax.legend(loc="upper left", ncols=2, fontsize=9.5, columnspacing=1.2, handlelength=1.2)
    ax.set_title("Simulation vs. test")
    for s, c, style in (("T_020_A_1", "#4a5fc1", "s-"), ("T_020_E_2", AFTER, "o-")):
        t = runs[s][runs[s]["trial"] > 0]
        bx.plot(t["trial"], t["mean_abs_diff_pct"], style, color=c, lw=2, ms=6, label=s)
        bx.text(t["trial"].iloc[-1] + 0.3, t["mean_abs_diff_pct"].iloc[-1], s, va="center", fontsize=9.5)
    bx.axhline(2, color=LIMIT, ls=":", lw=1.5)
    bx.text(16, 2.1, "2 % acceptance limit", ha="right", va="bottom", fontsize=9, color=MUTED)
    bx.set_xlim(0.5, 16)
    bx.set_ylim(0, 7.6)
    bx.set_xticks(range(1, 14, 2))
    bx.set_xlabel("Trial (one 3D large-strain ANSYS solve each)")
    bx.grid(axis="x", visible=False)
    bx.set_title("Error of every trial in the search")
    save(fig, "al6061-calibration.png")


def curves():
    """Engineering curves past the peak: test, uncalibrated and calibrated simulation."""
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2), sharey=True)
    for ax, s, note in zip(axes, ("T_020_E_2", "T_020_A_1"), ("4.8 % → 0.9 %", "6.2 % → 3.9 %, above the 2 % limit")):
        read = lambda tag: pd.read_csv(HERE / "al6061" / f"{s}_{tag}.csv")  # noqa: E731,B023
        t, b, a = read("test"), read("before"), read("after")
        ax.plot(t.iloc[:, 0] * 100, t.iloc[:, 1], color=INK, lw=2.4, label="Test")
        ax.plot(b.iloc[:, 0] * 100, b.iloc[:, 1], color=BEFORE, lw=2, ls="--", label="ANSYS, before calibration")
        ax.plot(a.iloc[:, 0] * 100, a.iloc[:, 1], color=AFTER, lw=2, label="ANSYS, after calibration")
        ax.axvline(t.iloc[int(np.argmax(t.iloc[:, 1])), 0] * 100, color=MUTED, lw=1, ls=":")
        ax.set_xlim(4, 13.2)
        ax.set_ylim(200, 290)
        ax.set_xlabel("Engineering strain (%)")
        ax.set_title(f"{s}: {note}")
    axes[0].set_ylabel("Engineering stress (MPa)")
    axes[0].legend(loc="lower left")
    save(fig, "al6061-curves.png")


def notched():
    """AP50 steel, three notch radii: force–elongation against two tests each."""
    peak = pd.read_csv(HERE / "ap50" / "ap50_peak_force.csv").set_index("r_mm")
    fig, axes = plt.subplots(1, 3, figsize=(10.5, 3.9), sharey=True)
    for ax, r in zip(axes, ("1.52", "3.18", "6.35")):
        for i, mark in ((1, "o"), (2, "s")):
            t = pd.read_csv(TESTS / f"AP50_r{r}_test{i}.csv")
            ax.plot(t["uzama_mm"], t["kuvvet_N"] / 1000, mark + "-", color=MUTED, ms=3.5, lw=1, alpha=0.8,
                    label=f"Test {i} (digitized)")
        a = pd.read_csv(HERE / "ap50" / f"ansys_r{r}.csv")
        ax.plot(a.iloc[:, 0], a.iloc[:, 1] / 1000, color=AFTER, lw=2.4, label="ANSYS (SimLink)")
        ax.set_title(f"r = {r} mm: peak {peak.loc[float(r), 'diff_pct']:+.1f} %")
        ax.set_xlabel("Elongation over 25.4 mm (mm)")
        ax.set_xlim(0, None)
        ax.set_ylim(0, 30)
    axes[0].set_ylabel("Force (kN)")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncols=3, bbox_to_anchor=(0.5, -0.07))
    save(fig, "ap50-notched.png")


if __name__ == "__main__":
    calibration()
    curves()
    notched()
