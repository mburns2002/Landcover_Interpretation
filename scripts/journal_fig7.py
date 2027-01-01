#!/usr/bin/env python3
"""RSE Fig. 7: area-weighted patch-size distribution -- journal version.

Does not edit scripts/spatial_structure.py. Replicates exactly the data-building
sequence from its main() for the committed with_spec_all run (same CLI args as
recorded in reports/spatial_structure/with_spec_all/reference.txt: adjudicated
truth, --preds data/raw/transfer_predictions, --spec
data/raw/spectral_transferability_10class_percell, versions v2-v6), reusing its
collect_source()/area_ecdf()/median_by_area() functions verbatim -- no new
computation, same rasters, same pooling. Only the area-weighted-ECDF panel's
drawing code is reproduced (same palette, line widths, median-by-area dot
markers, 0.5 reference line, axis labels/scale/limits, legend) -- the only change
is omitting the title and the long caption text block, then tightening the
layout and saving as vector PDF + 300 dpi PNG with embedded fonts.

Gridlines: the original sets ax.grid(False) for this panel already, so none are
removed here.

This does not touch reports/spatial_structure/with_spec_all/ (a separate output
directory is used for this script's own prints only; no files are written there).

Usage:
    python scripts/journal_fig7.py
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
SPEC = "data/raw/spectral_transferability_10class_percell"
VERSIONS = ["v2", "v3", "v4", "v5", "v6"]
PALETTE = {"interpreted": "black", "v2": "#1f77b4", "v3": "#2ca02c",
           "v4": "#9467bd", "v5": "#ff7f0e", "v6": "#d62728", "spec_all": "#8c564b"}


def build_sources():
    """Exact replica of spatial_structure.main()'s data-building path for the committed
    with_spec_all run (truth-adjudicated cells, transfer_predictions, spec_all included)."""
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

    blank = []
    def spec_arrays():
        for f in cells:
            gid, bracket = ss._cell_bracket_gid(f)
            pp = os.path.join(SPEC, bracket, f"pred_specall_{bracket}_cell{gid}.tif")
            with rasterio.open(pp) as ds:
                a = ds.read(1)
            if not (a >= 1).any():
                blank.append((bracket, gid))
            yield a
    print("  model spec_all ...", flush=True)
    sources.append(ss.collect_source("spec_all", spec_arrays(), classes))
    print(f"    spec_all: {len(blank)} blank cells contributed no patches")

    return sources


def main():
    os.makedirs(OUT, exist_ok=True)
    sources = build_sources()
    by_name = {s["name"]: s for s in sources}
    order = ["interpreted"] + VERSIONS + ["spec_all"]

    # reproduce the count-ECDF's x-range exactly: spatial_structure.make_plots captures
    # xlim = ax.get_xlim() from the count-ECDF panel (plotted first) and reuses it here. Replicate
    # that panel on a throwaway axes (not saved) so matplotlib's own autoscale sets the identical xlim.
    def ecdf(a):
        a = np.sort(a)
        return a, np.arange(1, a.size + 1) / a.size
    tmp_fig, tmp_ax = plt.subplots()
    for nm in order:
        p = by_name[nm]["pooled"] * ss.PIX_HA
        if p.size:
            xs, ys = ecdf(p)
            tmp_ax.plot(xs, ys)
    tmp_ax.set_xscale("log")
    xlim = tmp_ax.get_xlim()
    plt.close(tmp_fig)

    fig, ax = plt.subplots(figsize=(8, 5.5))          # unchanged figure size
    for nm in order:
        p = by_name[nm]["pooled"]
        if not p.size:
            continue
        s, cf = ss.area_ecdf(p)
        xs = s * ss.PIX_HA
        ref = nm == "interpreted"
        ax.plot(xs, cf, label=nm, color=PALETTE.get(nm), lw=2.5 if ref else 1.3,
                ls="-" if ref else "--", zorder=3 if ref else 2)
        mx = xs[np.searchsorted(cf, 0.5)]
        ax.plot([mx], [0.5], marker="o", ms=7 if ref else 5, color=PALETTE.get(nm),
                mec="white", mew=0.8, zorder=4)
    ax.axhline(0.5, color="0.6", lw=0.8, ls=":", zorder=1)
    ax.set_xscale("log"); ax.set_xlim(xlim)
    ax.set_xlabel("Patch Size (ha, Log Scale)", fontsize=12)
    ax.set_ylabel("Cumulative Fraction of Class Area", fontsize=12)
    ax.tick_params(labelsize=11)
    ax.legend(fontsize=11)
    ax.grid(False)
    # no title here (removed); no caption text block here (removed)

    before = fig.get_size_inches()
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(OUT, f"fig7.{ext}"), bbox_inches="tight",
                    dpi=(300 if ext == "png" else None))
    plt.close(fig)
    print(f"figure size (inches): {before}")
    print(f"wrote {OUT}/fig7.pdf and {OUT}/fig7.png")


if __name__ == "__main__":
    main()
