#!/usr/bin/env python3
"""RSE Fig. 4: per-cell macro-F1 by source, common 168-cell set -- journal version.

Does not edit scripts/per_cell_f1_5class.py. Reuses its already-computed data
(reports/per_cell_f1_5class/per_cell_f1_allsources.csv, produced by that script, not
recomputed here) and its SOURCES/SRC_COLOR definitions, and reproduces the exact
publication-branch plotting code from per_cell_f1_5class.violins() (same figsize,
violin widths, median/mean markers, ylabel, ylim, legend, axis style, xtick n= labels)
-- the only change is omitting the suptitle/title and the long caption text block,
then tightening the layout and saving as vector PDF + 300 dpi PNG with embedded fonts.

No gridlines were present in the original (ax.grid(False) already), so none are
removed here; spines/legend/axes/ticks are unchanged.

Usage:
    python scripts/journal_fig4.py
"""

import os
import sys

import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams["pdf.fonttype"] = 42    # embed fonts (TrueType, not Type3) in the PDF
matplotlib.rcParams["ps.fonttype"] = 42
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import per_cell_f1_5class as pcf

OUT = "paper_exports/figures"
SRC = "reports/per_cell_f1_5class/per_cell_f1_allsources.csv"


def main():
    os.makedirs(OUT, exist_ok=True)
    df = pd.read_csv(SRC)
    common_df = df[df.in_common_set]

    data = [common_df[common_df.source == s].macro_f1.dropna().values for s in pcf.SOURCES]
    ns = [len(d) for d in data]

    fig, ax = plt.subplots(figsize=(10, 5.5))          # unchanged figure size
    parts = ax.violinplot(data, positions=range(len(pcf.SOURCES)), showextrema=False, widths=0.8)
    for pc, s in zip(parts["bodies"], pcf.SOURCES):
        pc.set_facecolor(pcf.SRC_COLOR[s]); pc.set_alpha(0.5); pc.set_edgecolor("0.3")
    for i, d in enumerate(data):
        if len(d):
            med, mean = np.median(d), np.mean(d)
            ax.plot([i - 0.28, i + 0.28], [med, med], color="black", lw=2, zorder=4)
            ax.plot(i, mean, marker="D", color="black", ms=6, zorder=5)
    ax.set_xticks(range(len(pcf.SOURCES)))
    ax.set_xticklabels([f"{s}\n(n={n})" for s, n in zip(pcf.SOURCES, ns)])
    ax.set_ylabel("Per-Cell Macro-F1 (5-Class, Over Present Classes)", fontsize=12)
    ax.tick_params(labelsize=11)
    ax.set_ylim(0, 1)
    # no title here (removed per instruction -- belongs in the LaTeX caption)
    ax.plot([], [], color="black", lw=2, label="median")
    ax.plot([], [], marker="D", color="black", ls="", label="mean")
    ax.legend(fontsize=11, frameon=False, loc="upper right")
    ax.grid(False)                                      # unchanged: no gridlines in the original either
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    # no caption text block here (removed); no reserved bottom margin needed

    before = fig.get_size_inches()
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(OUT, f"fig4.{ext}"), bbox_inches="tight",
                    dpi=(300 if ext == "png" else None))
    after = fig.get_size_inches()
    plt.close(fig)
    print(f"n per source (common set): {dict(zip(pcf.SOURCES, ns))}")
    print(f"figure size before tight bbox crop (inches): {before}")
    print(f"figure size object after save (inches, unchanged by savefig): {after}")
    print(f"wrote {OUT}/fig4.pdf and {OUT}/fig4.png")


if __name__ == "__main__":
    main()
