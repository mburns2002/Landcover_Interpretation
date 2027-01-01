#!/usr/bin/env python3
"""RSE Fig. S1: Moran's I by source -- journal version, common 168-cell set, with spec_all.

Regenerated from the with_spec_all Moran's I data (same sources as
reports/spatial_structure/with_spec_all/), restricted to the common 168-cell set
(the 180 adjudicated cells minus the 12 cells where spec_all is entirely nodata) for
every source, including interpreted and v2-v6 -- not just spec_all's native 168.

Does not edit scripts/spatial_structure.py. Reuses its morans_i() function
unchanged; rebuilds per-cell arrays only for the fixed 168-cell list (same
crosswalk, same pixel-aligned reads as spatial_structure.py's own with_spec_all run).

Same styling as the previous figS1: bar + error bar (between-cell std) + dashed
interpreted-reference line with its legend entry, no title, no caption, no
gridlines, same palette (extended with spec_all's brown, matching Figs 4-6).

Read-only with respect to all existing scripts/outputs; writes only
paper_exports/figures/figS1.pdf and figS1.png.

Usage:
    python scripts/journal_figS1.py
"""

import glob
import os
import re
import sys
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams["pdf.fonttype"] = 42
matplotlib.rcParams["ps.fonttype"] = 42
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import spatial_structure as ss
import compare_interpreted_vs_model as C

OUT = "paper_exports/figures"
TRUTH_CSV = "exports/truth_selections.csv"
RF_DIR = "data/raw/rf_class_maps"
PREDS = "data/raw/transfer_predictions"
SPEC = "data/raw/spectral_transferability_10class_percell"
VERSIONS = ["v2", "v3", "v4", "v5", "v6"]
PALETTE = {"interpreted": "black", "v2": "#1f77b4", "v3": "#2ca02c",
           "v4": "#9467bd", "v5": "#ff7f0e", "v6": "#d62728", "spec_all": "#8c564b"}

EXCLUDED_168 = {
    ("2019_2021", "17111"), ("2019_2021", "19683"),
    ("2020_2022", "32631"), ("2020_2022", "34240"), ("2020_2022", "50981"), ("2020_2022", "53151"),
    ("2021_2023", "15713"), ("2021_2023", "17731"), ("2021_2023", "17863"),
    ("2021_2023", "18400"), ("2021_2023", "19711"), ("2021_2023", "30292"),
}
EXCLUDED_CELL_IDS = {cid for _, cid in EXCLUDED_168}


def select_by_truth():
    cells = sorted(glob.glob(os.path.join(RF_DIR, "**", "rf_class*Sentinel-2*.tif"), recursive=True))
    df = pd.read_csv(TRUTH_CSV, dtype=str, keep_default_na=False)
    truth = {str(int(g)).zfill(5): rev.strip().lower() for g, rev in zip(df.grid_id, df.reviewer)}
    rx = re.compile(r"reviewer_([A-Za-z]+)_grid_(\d+)_", re.I)
    by_grid = defaultdict(list)
    for c in cells:
        m = rx.search(os.path.basename(c))
        if m:
            by_grid[str(int(m.group(2))).zfill(5)].append((m.group(1).lower(), c))
    kept, missing, mismatch = [], [], []
    for gid, revpaths in by_grid.items():
        want = truth.get(gid)
        if want is None:
            missing.append(gid); continue
        match = [c for r, c in revpaths if r == want]
        if not match:
            mismatch.append((gid, want)); continue
        kept.append((gid, match[0]))
    if missing or mismatch:
        raise SystemExit(f"adjudication lookup failed: missing={missing} mismatch={mismatch}")
    return dict(kept)


def build_sources_168():
    rf2common, names, colors = C.load_mappings()
    classes = sorted(names)

    gid2ref = select_by_truth()
    assert len(gid2ref) == 180
    gid2cell = [(gid, rp) for gid, rp in sorted(gid2ref.items()) if gid not in EXCLUDED_CELL_IDS]
    assert len(gid2cell) == 168, f"expected 168, got {len(gid2cell)}"

    def interp_arrays():
        for gid, rp in gid2cell:
            with rasterio.open(rp) as ds:
                yield C.to_common_rf(ds.read(1), rf2common)
    print("  interpreted (168 cells) ...", flush=True)
    sources = [ss.collect_source("interpreted", interp_arrays(), classes)]

    for v in VERSIONS:
        def model_arrays(v=v):
            band = ss.PRED_BAND[v]
            for gid, rp in gid2cell:
                m = re.search(r"opt_(\d{4}_\d{4})", os.path.basename(rp))
                bracket = m.group(1)
                pp = os.path.join(PREDS, bracket, f"pred_{bracket}_cell{gid}.tif")
                with rasterio.open(pp) as ds:
                    yield ds.read(band)
        print(f"  model {v} (168 cells) ...", flush=True)
        sources.append(ss.collect_source(v, model_arrays(), classes))

    def spec_arrays():
        for gid, rp in gid2cell:
            m = re.search(r"opt_(\d{4}_\d{4})", os.path.basename(rp))
            bracket = m.group(1)
            pp = os.path.join(SPEC, bracket, f"pred_specall_{bracket}_cell{gid}.tif")
            with rasterio.open(pp) as ds:
                yield ds.read(1)
    print("  model spec_all (168 cells) ...", flush=True)
    sources.append(ss.collect_source("spec_all", spec_arrays(), classes))

    return sources


def main():
    os.makedirs(OUT, exist_ok=True)
    sources = build_sources_168()
    by_name = {s["name"]: s for s in sources}
    order = ["interpreted"] + VERSIONS + ["spec_all"]

    means = [by_name[nm]["morans"].mean() if by_name[nm]["morans"].size else np.nan for nm in order]
    errs = [by_name[nm]["morans"].std() if by_name[nm]["morans"].size else 0 for nm in order]
    ns = [by_name[nm]["morans"].size for nm in order]

    fig, ax = plt.subplots(figsize=(7, 4.5))           # unchanged figure size
    ax.bar(order, means, yerr=errs, capsize=4, color=[PALETTE.get(nm) for nm in order])
    ref_i = by_name["interpreted"]["morans"].mean() if by_name["interpreted"]["morans"].size else np.nan
    ax.axhline(ref_i, ls="--", color="black", lw=1, label=f"interpreted ref ({ref_i:.2f})")
    ax.set_ylabel("Moran's I (Mean per Cell)", fontsize=12)
    ax.tick_params(labelsize=11)
    # extra headroom above the tallest bar+error-bar (~0.87) so the legend sits in clear
    # whitespace instead of overlapping a bar or error bar
    top = max(m + e for m, e in zip(means, errs) if np.isfinite(m))
    ax.set_ylim(0, top * 1.22)
    ax.legend(fontsize=11, loc="upper right")
    ax.grid(False)                                      # gridlines removed
    # no title here (removed); no caption text block here (removed)

    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(OUT, f"figS1.{ext}"), bbox_inches="tight",
                    dpi=(300 if ext == "png" else None))
    plt.close(fig)

    print("\nplotted values (mean Moran's I per cell, 168 cells each):")
    for nm, m, e, n in zip(order, means, errs, ns):
        print(f"  {nm:12} mean={m:.4f}  std={e:.4f}  n_cells={n}")
    print(f"\nwrote {OUT}/figS1.pdf and {OUT}/figS1.png")


if __name__ == "__main__":
    main()
