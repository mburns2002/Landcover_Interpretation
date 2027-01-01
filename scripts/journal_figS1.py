#!/usr/bin/env python3
"""RSE Fig. S1: Moran's I by source -- journal version.

Title-string search ("Spatial autocorrelation of the class raster") matches
reports/spatial_structure/morans_i_by_source.png, not the restyled/with_spec_all
7-source version -- it's the interpreted + v2-v6 chart (no spec_all), gridlines on,
plus a second annotation layer composited below it by scripts/annotate_figures.py
(the "Moran's I of the class raster, by source" / Axes / Why / Interpret block,
added via PIL after the fact, not part of the matplotlib figure).

Does not edit scripts/spatial_structure.py or scripts/annotate_figures.py, and does
not invoke the latter at all (its output is a separate post-processing composite,
not something this script needs to reproduce or strip). Replicates the exact
bar+errorbar+dashed-reference-line data-building and drawing code from
spatial_structure.py's Moran's I block (same collect_source() calls, same sources:
interpreted + v2-v6, no spec_all, matching the image the title search found), minus
the title, the caption paragraph, and (since it's not reproduced here at all) the
annotate_figures.py notes block. Gridlines explicitly off; axes, error bars, the
dashed reference line and its legend entry are unchanged.

Read-only with respect to all existing scripts/outputs; writes only
paper_exports/figures/figS1.pdf and figS1.png.

Usage:
    python scripts/journal_figS1.py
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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import spatial_structure as ss
import compare_interpreted_vs_model as C

OUT = "paper_exports/figures"
TRUTH = "exports/truth_selections.csv"
PREDS = "data/raw/transfer_predictions"
VERSIONS = ["v2", "v3", "v4", "v5", "v6"]
PALETTE = {"interpreted": "black", "v2": "#1f77b4", "v3": "#2ca02c",
           "v4": "#9467bd", "v5": "#ff7f0e", "v6": "#d62728"}


def build_sources():
    rf2common, names, colors = C.load_mappings()
    classes = sorted(names)

    cells = sorted(glob.glob(os.path.join(C.RF_DIR, "**", "rf_class*Sentinel-2*.tif"), recursive=True))
    cells, missing, mismatch = ss.select_by_truth(cells, TRUTH)
    if mismatch:
        raise SystemExit(f"STOP: truth reviewer with no matching raster: {mismatch}")
    print(f"adjudicated reference: {len(cells)} cells")

    def interp_arrays():
        for f in cells:
            with rasterio.open(f) as ds:
                yield C.to_common_rf(ds.read(1), rf2common)
    print("  interpreted ...", flush=True)
    sources = [ss.collect_source("interpreted", interp_arrays(), classes)]

    for v in VERSIONS:
        def model_arrays(v=v):
            band = ss.PRED_BAND[v]
            for f in cells:
                gid, bracket = ss._cell_bracket_gid(f)
                pp = os.path.join(PREDS, bracket, f"pred_{bracket}_cell{gid}.tif")
                with rasterio.open(pp) as ds:
                    yield ds.read(band)
        print(f"  model {v} ...", flush=True)
        sources.append(ss.collect_source(v, model_arrays(), classes))

    return sources


def main():
    os.makedirs(OUT, exist_ok=True)
    sources = build_sources()
    by_name = {s["name"]: s for s in sources}
    order = ["interpreted"] + VERSIONS

    means = [by_name[nm]["morans"].mean() if by_name[nm]["morans"].size else np.nan for nm in order]
    errs = [by_name[nm]["morans"].std() if by_name[nm]["morans"].size else 0 for nm in order]

    fig, ax = plt.subplots(figsize=(7, 4.5))           # unchanged figure size
    ax.bar(order, means, yerr=errs, capsize=4, color=[PALETTE.get(nm) for nm in order])
    ref_i = by_name["interpreted"]["morans"].mean() if by_name["interpreted"]["morans"].size else np.nan
    ax.axhline(ref_i, ls="--", color="black", lw=1, label=f"interpreted ref ({ref_i:.2f})")
    ax.set_ylabel("Moran's I (Mean per Cell)", fontsize=12)
    ax.tick_params(labelsize=11)
    ax.legend(fontsize=11)
    ax.grid(False)                                      # gridlines removed
    # no title here (removed); no caption text block here (removed);
    # no annotate_figures.py notes block (never invoked)

    before = fig.get_size_inches()
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(OUT, f"figS1.{ext}"), bbox_inches="tight",
                    dpi=(300 if ext == "png" else None))
    plt.close(fig)
    print(f"means: {dict(zip(order, [round(float(m), 4) for m in means]))}")
    print(f"figure size (inches): {before}")
    print(f"wrote {OUT}/figS1.pdf and {OUT}/figS1.png")


if __name__ == "__main__":
    main()
