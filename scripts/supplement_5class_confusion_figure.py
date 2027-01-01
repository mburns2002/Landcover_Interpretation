#!/usr/bin/env python3
"""RSE supplement item 1(b): regenerate the five-class pooled confusion matrix figure
(the Fig. 2.12 / Table 4 style) for v2 and spec_all on the common 168-cell set, with
PA/UA margins and OA in the corner -- no kappa anywhere in this output, per instruction.

Reuses the same collapse definitions, cell_confusion(), and 168-cell exclusion list as
scripts/cellset_check_5class.py, but draws the confusion block with Rectangle patches
(not imshow) so the saved PDF is true vector, not a raster image in a PDF wrapper.

Read-only check script; writes only
manuscript_formatting/supplement/fig_5class_confusion_v2_specall_168.pdf.

Usage:
    python scripts/supplement_5class_confusion_figure.py
"""

import glob
import os
import re
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np
import rasterio

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cellset_check_5class as c5

OUT = "manuscript_formatting/supplement"
LABELS5 = [c5.CLASS5[i] for i in range(1, 6)]
SPEC_DIR = "data/raw/spectral_transferability_10class_percell"


def spec_all_matrix_168(gid2ref, gid2cell):
    M = np.zeros((5, 5), dtype=np.int64)
    for bracket, gid in gid2cell:
        f = f"{SPEC_DIR}/{bracket}/pred_specall_{bracket}_cell{gid}.tif"
        with rasterio.open(f) as s:
            pred = s.read(1)
        with rasterio.open(gid2ref[gid]) as s:
            rf_arr = s.read(1)
        M += c5.cell_confusion(rf_arr, pred)
    return M


def draw_panel(ax, M, title):
    M = M.astype(float)
    row = M.sum(1)
    col = M.sum(0)
    with np.errstate(invalid="ignore"):
        rn = M / np.where(row[:, None] > 0, row[:, None], np.nan)
    pa = np.where(row > 0, np.diag(M) / row, np.nan)
    ua = np.where(col > 0, np.diag(M) / col, np.nan)
    oa = np.trace(M) / M.sum()
    blues, greens = plt.get_cmap("Blues"), plt.get_cmap("Greens")

    def txtcolor(v):
        return "white" if (np.isfinite(v) and v > 0.5) else "black"

    n = 5
    # main 5x5 block: color = row proportion
    for i in range(n):
        for j in range(n):
            v = rn[i, j] if np.isfinite(rn[i, j]) else 0.0
            ax.add_patch(Rectangle((j, i), 1, 1, facecolor=blues(v), edgecolor="white", lw=0.6))
            c = int(M[i, j])
            if c:
                ax.text(j + 0.5, i + 0.5, f"{c:,}", ha="center", va="center", fontsize=6.5,
                        color=txtcolor(rn[i, j]))
    # PA column (right), per reference row
    for i in range(n):
        v = pa[i] if np.isfinite(pa[i]) else 0.0
        ax.add_patch(Rectangle((n, i), 1, 1, facecolor=greens(v), edgecolor="white", lw=0.6))
        t = f"{pa[i]*100:.0f}%" if np.isfinite(pa[i]) else "-"
        ax.text(n + 0.5, i + 0.5, f"{t}\nn={int(row[i]):,}", ha="center", va="center",
                fontsize=5.8, color=txtcolor(pa[i]))
    # UA row (bottom), per predicted column
    for j in range(n):
        v = ua[j] if np.isfinite(ua[j]) else 0.0
        ax.add_patch(Rectangle((j, n), 1, 1, facecolor=greens(v), edgecolor="white", lw=0.6))
        t = f"{ua[j]*100:.0f}%" if np.isfinite(ua[j]) else "-"
        ax.text(j + 0.5, n + 0.5, f"{t}\nn={int(col[j]):,}", ha="center", va="center",
                fontsize=5.8, color=txtcolor(ua[j]))
    # corner: OA only, no kappa
    ax.add_patch(Rectangle((n, n), 1, 1, facecolor=greens(oa if np.isfinite(oa) else 0.0),
                           edgecolor="white", lw=0.6))
    ax.text(n + 0.5, n + 0.5, f"OA\n{oa*100:.0f}%", ha="center", va="center", fontsize=6.5,
            color=txtcolor(oa))

    ax.set_xlim(0, n + 1); ax.set_ylim(n + 1, 0)
    ax.set_xticks(np.arange(n + 1) + 0.5)
    ax.set_xticklabels(LABELS5 + ["PA"], rotation=45, ha="left", fontsize=7)
    ax.set_yticks(np.arange(n + 1) + 0.5)
    ax.set_yticklabels(LABELS5 + ["UA"], fontsize=7)
    ax.xaxis.tick_top(); ax.xaxis.set_label_position("top")
    ax.set_xlabel("model (collapsed)", fontsize=8)
    ax.set_ylabel("reference (collapsed)", fontsize=8)
    ax.plot([n, n], [0, n + 1], color="0.4", lw=1.0)
    ax.plot([0, n + 1], [n, n], color="0.4", lw=1.0)
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.set_title(title, fontsize=8, pad=22)


def main():
    os.makedirs(OUT, exist_ok=True)
    gid2ref = c5.select_by_truth()
    assert len(gid2ref) == 180

    files = sorted(glob.glob(f"{c5.PRED_DIR}/*/pred_*.tif"))
    gid2cell = [(os.path.basename(os.path.dirname(f)), c5.cell_id_from(f)) for f in files]
    gid2cell = [(b, g) for b, g in gid2cell if (b, g) not in c5.EXCLUDED_168]
    assert len(gid2cell) == 168, f"expected 168, got {len(gid2cell)}"

    M_v2, n_v2 = c5.build_matrix(gid2ref, "v2", exclude=c5.EXCLUDED_168)
    assert n_v2 == 168
    M_spec = spec_all_matrix_168(gid2ref, gid2cell)

    fig, axes = plt.subplots(1, 2, figsize=(11.5, 6.0))
    draw_panel(axes[0], M_v2,
               "v2 · collapsed 5-class (168 cells)\ncells = raw counts; color = row proportion "
               "(producer's); PA = recall, UA = precision")
    draw_panel(axes[1], M_spec,
               "spec_all · collapsed 5-class (168 cells)\ncells = raw counts; color = row "
               "proportion (producer's); PA = recall, UA = precision")
    fig.tight_layout()
    path = os.path.join(OUT, "fig_5class_confusion_v2_specall_168.pdf")
    fig.savefig(path, bbox_inches="tight")   # vector PDF; no dpi needed, Rectangle-based, not imshow
    plt.close(fig)
    print(f"wrote {path}")

    oa_v2 = np.trace(M_v2) / M_v2.sum()
    oa_spec = np.trace(M_spec) / M_spec.sum()
    print(f"v2 OA (168 cells): {oa_v2:.4f}   spec_all OA (168 cells): {oa_spec:.4f}")


if __name__ == "__main__":
    main()
