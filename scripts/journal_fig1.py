#!/usr/bin/env python3
"""RSE Fig. 1: study area map -- journal version.

Does not edit scripts/build_study_area_figure.py and does not touch its existing
thesis outputs (manuscript_formatting/figures/figure_study_area/*). Redirects that
module's OUT global to a scratch directory before calling its own, unmodified
main(show_cells=True, color_by_bracket=False) -- the exact same code path that
produces figure1_study_area.pdf/png -- then copies the result to
paper_exports/figures/fig1.pdf and fig1.png.

This figure already has no title, no caption text, and no gridlines in the source
script (purely geopandas polygon/line layers + Rectangle/Line2D annotations, no
raster basemap, ax.set_xticks([])/set_yticks([]), bbox_inches="tight" already
applied) -- so nothing needs to be removed. The only change from the existing
output is font embedding (pdf.fonttype=42, set globally before the module's own
savefig calls run) and the copy to the new filename/location.

Usage:
    python scripts/journal_fig1.py
"""

import os
import shutil
import sys
import tempfile

import matplotlib
matplotlib.rcParams["pdf.fonttype"] = 42
matplotlib.rcParams["ps.fonttype"] = 42

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_study_area_figure as bsaf

OUT = "paper_exports/figures"


def main():
    os.makedirs(OUT, exist_ok=True)
    scratch = tempfile.mkdtemp(prefix="fig1_")
    bsaf.OUT = scratch   # redirect output away from the real thesis folder; does not touch it

    n_join, (w, h) = bsaf.main(show_cells=True, color_by_bracket=False)

    shutil.copyfile(os.path.join(scratch, "figure1_study_area.pdf"), os.path.join(OUT, "fig1.pdf"))
    shutil.copyfile(os.path.join(scratch, "figure1_study_area.png"), os.path.join(OUT, "fig1.png"))
    shutil.rmtree(scratch)

    print(f"interpreted cells joined: {n_join}")
    print(f"figure size (inches): {w:.2f} x {h:.2f}")
    print(f"wrote {OUT}/fig1.pdf and {OUT}/fig1.png")
    print("manuscript_formatting/figures/figure_study_area/ untouched (redirected to scratch, deleted)")


if __name__ == "__main__":
    main()
