#!/usr/bin/env python3
"""RSE Fig. 8: same location (cell 31320) classified by each embedding configuration,
v2-v6 only -- journal version.

Does not edit scripts/build_speckle_crops_figure.py. Reuses its module-level data
(CMAP/CLUT/NAME10/VBAND/PRED_DIR/CROP_CELL) and its exact crop-reading code from
main() to build emb_panels, the same 5 panels _draw() would draw for v2-v6 -- same
colors, same scale bar (1 km, drawn on the first/v2 panel), same class legend below,
same panel titles (v2..v6). The only differences from calling _draw() directly: no
suptitle, no caption text block, and no neighbor-change annotation (current _draw()
has none anyway -- that code was removed from the script in an earlier commit, per
the Fig. 8 investigation). Layout is tightened (bbox_inches="tight") instead of the
fixed subplots_adjust margins that reserved space for the removed title/caption.

Read-only with respect to all existing scripts/outputs; writes only
paper_exports/figures/fig8.pdf and fig8.png.

Usage:
    python scripts/journal_fig8.py
"""

import glob
import os
import sys

import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams["pdf.fonttype"] = 42
matplotlib.rcParams["ps.fonttype"] = 42
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib.patches import Patch, Rectangle

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_speckle_crops_figure as bscf

OUT = "paper_exports/figures"


def main():
    os.makedirs(OUT, exist_ok=True)

    crop_f = glob.glob(f"{bscf.PRED_DIR}/*/pred_*_cell{bscf.CROP_CELL}.tif")
    if not crop_f:
        raise SystemExit(f"STOP: crop cell {bscf.CROP_CELL} not found in current predictions.")
    with rasterio.open(crop_f[0]) as s:
        bands = {v: s.read(b) for v, b in bscf.VBAND.items()}
        res = s.res[0]

    panels = [(v, bands[v]) for v in bscf.VBAND]   # v2..v6, same order as _draw would receive

    fig, axes = plt.subplots(1, len(panels), figsize=(2.5 * len(panels) + 0.4, 5.4))
    for ax, (name, arr) in zip(axes, panels):
        ax.imshow(arr, cmap=bscf.CMAP, vmin=0, vmax=10, interpolation="nearest")
        ax.set_title(name, fontsize=14, fontweight="bold")     # panel titles kept: v2..v6
        ax.set_xticks([]); ax.set_yticks([])

    # scale bar on the first panel (v2): 1 km = 100 px at 10 m -- identical to _draw()
    h, w = panels[0][1].shape
    km_px = 1000 / res
    y0 = h - 22
    axes[0].add_patch(Rectangle((12, y0), km_px, 6, facecolor="black", edgecolor="white", lw=0.6))
    axes[0].text(12 + km_px / 2, y0 - 6, "1 km", ha="center", va="bottom", fontsize=8, color="black")

    present = sorted({int(c) for _, arr in panels for c in np.unique(arr) if c > 0})
    handles = [Patch(facecolor=bscf.CLUT[c], edgecolor="0.4", label=bscf.NAME10[c]) for c in present]
    fig.subplots_adjust(left=0.02, right=0.98, top=0.95, bottom=0.18, wspace=0.05)
    fig.legend(handles=handles, loc="lower center", ncol=5, fontsize=12, frameon=False,
               bbox_to_anchor=(0.5, 0.02))
    # no suptitle here (removed); no caption text block here (removed);
    # no neighbor-change annotation (per decision: 5-panel layout without it)

    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(OUT, f"fig8.{ext}"), bbox_inches="tight",
                    dpi=(300 if ext == "png" else None))
    plt.close(fig)
    print(f"panels: {[n for n, _ in panels]}")
    print(f"wrote {OUT}/fig8.pdf and {OUT}/fig8.png")


if __name__ == "__main__":
    main()
