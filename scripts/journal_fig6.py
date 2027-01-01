#!/usr/bin/env python3
"""RSE Fig. 6: per-class F1 vs. the inter-interpreter agreement ceiling, all six sources,
common 168-cell set -- journal version.

Does not edit scripts/model_class_ci_5class.py. Reuses its source_table() (same per-class
F1 + cluster-cell-bootstrap CI code, 2000 replicates, seed 0) and its collapse functions
(via per_cell_f1_5class.cc), but builds each source's per-cell confusion stack on the fixed
common 168-cell set (the 180 adjudicated cells minus the 12 cells where spec_all is
entirely nodata) instead of each source's own native usable-cell set. Inter-interpreter
agreement is read unchanged from reports/interpreter_agreement/per_class_agreement_ci_5class.csv
(72-pair basis, not recomputed).

Drawing reuses forest_overlay_all()'s layout (same source colors, same vertical dodge
offsets, same 0-1 x-axis, same HIGH/MOD dashed threshold lines, same alternating class-band
background, same agreement diamond+CI), but the y-axis labels drop "(n=X cells)" -- class
names only, since every source now shares the same 168-cell set -- and there is no title,
no caption text block, and no gridlines (ax.grid(False), matching the original).

Read-only with respect to all existing scripts/outputs; writes only
paper_exports/figures/fig6.pdf and fig6.png.

Usage:
    python scripts/journal_fig6.py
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
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd
import rasterio

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import model_class_ci_5class as mc

OUT = "paper_exports/figures"
RF_DIR = "data/raw/rf_class_maps"
TRUTH_CSV = "exports/truth_selections.csv"
INTERP_CI = "reports/interpreter_agreement/per_class_agreement_ci_5class.csv"
SOURCES = mc.SOURCES            # v2..v6, spec_all
ORDER = mc.ORDER                # [1,2,3,4,5] Stable, Harvest, Development, Insect/Disease, Beaver
NAMES5 = mc.NAMES5
SRC_COLOR = mc.SRC_COLOR
HIGH, MOD = mc.HIGH, mc.MOD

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


def cell_confusions_168(gid2ref):
    """Per-cell 5x5 confusion stacks for every source, on the identical common 168-cell set."""
    per_source = {s: [] for s in SOURCES}
    for cid, rp in sorted(gid2ref.items()):
        if cid in EXCLUDED_CELL_IDS:
            continue
        m = re.search(r"opt_(\d{4}_\d{4})", os.path.basename(rp))
        bracket = m.group(1)
        with rasterio.open(rp) as rds:
            ref_raw = rds.read(1)
            meta = (rds.width, rds.height, rds.transform, rds.crs)
        ref5 = mc.pcf.cc.collapse_reference(ref_raw)
        ref_valid = (ref5 >= 1) & (ref5 <= 5)
        if not ref_valid.any():
            raise SystemExit(f"STOP: no valid reference pixels in cell {cid} (unexpected in the 168 set)")
        for s in SOURCES:
            pp, band = mc.pcf.source_pred(s, bracket, cid)
            if not os.path.exists(pp):
                raise SystemExit(f"STOP: missing prediction for {s}, cell {cid}: {pp}")
            with rasterio.open(pp) as pds:
                if not mc.pcf.grids_match_meta(pds, meta):
                    raise SystemExit(f"STOP: grid mismatch for {s}, cell {cid}")
                pred_raw = pds.read(band)
            if not (pred_raw >= 1).any():
                raise SystemExit(f"STOP: blank prediction for {s}, cell {cid} "
                                 "(unexpected -- this cell should be in the common 168 set)")
            pred5 = mc.pcf.cc.collapse_prediction(pred_raw)
            valid = ref_valid & (pred5 >= 1) & (pred5 <= 5)
            M = np.zeros((5, 5), np.int64)
            np.add.at(M, (ref5[valid] - 1, pred5[valid] - 1), 1)
            per_source[s].append((cid, M))
    return per_source


def draw(source_dfs, interp_df, path_stem):
    y = np.arange(len(ORDER))
    offs = np.array([-0.38, -0.26, -0.14, 0.14, 0.26, 0.38])     # v2, v3, v4, v5, v6, spec_all
    idf = interp_df.set_index("code")
    fig, ax = plt.subplots(figsize=(9.5, 10.5))                  # unchanged figure size
    fig.subplots_adjust(left=0.17, right=0.94, top=0.93, bottom=0.26)

    for i in range(len(ORDER)):
        if i % 2 == 0:
            ax.axhspan(i - 0.5, i + 0.5, facecolor="#eeeef3", edgecolor="none", zorder=0)

    for i, c in enumerate(ORDER):
        for s, off in zip(SOURCES, offs):
            md = source_dfs[s].set_index("code")
            if c not in md.index:
                continue
            r = md.loc[c]
            ax.plot([r.f1_lo, r.f1_hi], [i + off, i + off], color=SRC_COLOR[s], lw=1.5, zorder=3,
                    clip_on=False)
            ax.scatter(r.f1, i + off, color=SRC_COLOR[s], marker="o", s=40, zorder=4,
                       edgecolor="white", linewidths=0.5, clip_on=False)
        if c in idf.index:
            r = idf.loc[c]
            ax.plot([r.f1_lo, r.f1_hi], [i, i], color="0.45", lw=3.5, zorder=5,
                    solid_capstyle="round", clip_on=False)
            ax.scatter(r.f1, i, color="0.2", marker="D", s=120, zorder=6, edgecolor="white",
                       linewidths=1.0, clip_on=False)

    ax.set_yticks(y)
    ax.set_yticklabels([NAMES5[c] for c in ORDER])               # "(n=X cells)" removed
    ax.tick_params(labelsize=11)
    ax.invert_yaxis()
    ax.axvline(HIGH, ls="--", lw=0.8, color="gray"); ax.axvline(MOD, ls="--", lw=0.8, color="gray")
    ax.set_xlim(0, 1)
    ax.set_ylim(len(ORDER) - 0.5, -0.5)
    ax.set_xlabel("Per-Class F1 (95% CI)", fontsize=12)
    ax.grid(False)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    # no title here (removed)

    handles = [Line2D([], [], color="0.2", marker="D", ls="", ms=11,
                      label="interpreter agreement (ceiling)")]
    handles += [Line2D([], [], color=SRC_COLOR[s], marker="o", ls="", ms=8, label=s) for s in SOURCES]
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.05), ncol=4, fontsize=10.5,
              frameon=False, columnspacing=1.6, handletextpad=0.4)
    # no caption text block here (removed)

    for ext in ("pdf", "png"):
        fig.savefig(f"{path_stem}.{ext}", bbox_inches="tight", dpi=(300 if ext == "png" else None))
    plt.close(fig)


def main():
    os.makedirs(OUT, exist_ok=True)
    gid2ref = select_by_truth()
    assert len(gid2ref) == 180

    per_source = cell_confusions_168(gid2ref)
    interp_df = pd.read_csv(INTERP_CI)

    source_dfs = {}
    rows = []
    for s in SOURCES:
        stack = np.stack([M for _, M in per_source[s]])
        assert stack.shape[0] == 168, f"{s}: expected 168 cells, got {stack.shape[0]}"
        df, n = mc.source_table(stack, boot=2000, seed=0)
        source_dfs[s] = df
        for r in df.itertuples():
            rows.append(dict(source=s, code=r.code, cls=r.cls, n_cells=r.n_cells,
                             support_px=r.support_px, f1=r.f1, f1_lo=r.f1_lo, f1_hi=r.f1_hi))
        print(f"{s:9} n_cells=168  " + "  ".join(f"{NAMES5[r.code]}={r.f1:.3f} "
              f"({r.f1_lo:.3f}-{r.f1_hi:.3f}, n={r.n_cells})" for r in df.itertuples()))

    draw(source_dfs, interp_df, os.path.join(OUT, "fig6"))

    out_df = pd.DataFrame(rows)
    report_path = os.path.join(OUT, "fig6_plotted_values.csv")
    out_df.to_csv(report_path, index=False)
    print(f"\nwrote {OUT}/fig6.pdf, fig6.png, and {report_path}")

    print("\ninterpreter agreement as plotted (72-pair basis, unchanged):")
    print(interp_df.to_string(index=False))


if __name__ == "__main__":
    main()
