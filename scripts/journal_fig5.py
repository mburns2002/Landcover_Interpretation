#!/usr/bin/env python3
"""RSE Fig. 5: per-cell F1 by source and change class, common 168-cell set -- journal version.

Does not edit scripts/per_cell_change_f1.py. Reuses its already-computed data
(reports/per_cell_change_f1/per_cell_change_f1.csv, produced by that script, not
recomputed here) and its SOURCES/SRC_COLOR/CHANGE definitions, and reproduces the
exact panel-drawing code from make_figs() part (a) (same 2x2 figsize, violin+strip
+median+mean per panel, panel titles, axis labels, legend, xtick n= labels) -- the
only change is omitting the suptitle and the long caption text block, then
tightening the layout and saving as vector PDF + 300 dpi PNG with embedded fonts.

No gridlines were present in the original (ax.grid(False) already via _style), so
none are removed here.

Usage:
    python scripts/journal_fig5.py
"""

import os
import sys

import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams["pdf.fonttype"] = 42
matplotlib.rcParams["ps.fonttype"] = 42
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import per_cell_change_f1 as pcc

OUT = "paper_exports/figures"
SRC = "reports/per_cell_change_f1/per_cell_change_f1.csv"


def main():
    os.makedirs(OUT, exist_ok=True)
    df = pd.read_csv(SRC)

    rng = np.random.default_rng(0)                         # same fixed jitter seed as the original
    fig, axes = plt.subplots(2, 2, figsize=(15, 10))        # unchanged figure size / layout
    for ax, cname in zip(axes.flat, pcc.CHANGE.values()):
        data = [df[(df.source == s) & (df.change_class == cname)].f1.values for s in pcc.SOURCES]
        ns = [len(d) for d in data]
        for i, (d, s) in enumerate(zip(data, pcc.SOURCES)):
            if len(d) >= 2:
                pc = ax.violinplot([d], positions=[i], showextrema=False, widths=0.8)["bodies"][0]
                pc.set_facecolor(pcc.SRC_COLOR[s]); pc.set_alpha(0.4); pc.set_edgecolor("0.4")
            if len(d):
                ax.scatter(i + rng.uniform(-0.12, 0.12, len(d)), d, s=8, color=pcc.SRC_COLOR[s],
                           alpha=0.5, edgecolor="none", zorder=3)
                ax.plot([i - 0.28, i + 0.28], [np.median(d), np.median(d)], color="black", lw=2, zorder=4)
                ax.plot(i, np.mean(d), marker="D", color="black", ms=6, zorder=5)
        ax.set_xticks(range(len(pcc.SOURCES)))
        ax.set_xticklabels([f"{s}\n(n={n})" for s, n in zip(pcc.SOURCES, ns)])
        ax.tick_params(labelsize=11)
        ax.set_ylabel("Per-Cell F1", fontsize=12)
        ax.set_ylim(-0.03, 1.03)
        ax.set_title(pcc.CHANGE_DISPLAY[cname], fontsize=13, fontweight="bold")   # panel title, kept
        ax.grid(False)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
    axes.flat[0].plot([], [], color="black", lw=2, label="median")
    axes.flat[0].plot([], [], marker="D", color="black", ls="", label="mean")
    axes.flat[0].legend(fontsize=11, frameon=False, loc="upper right")
    # no suptitle, no caption text block here (removed); no reserved top/bottom margin needed

    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(OUT, f"fig5.{ext}"), bbox_inches="tight",
                    dpi=(300 if ext == "png" else None))
    plt.close(fig)
    print(f"wrote {OUT}/fig5.pdf and {OUT}/fig5.png")


if __name__ == "__main__":
    main()
