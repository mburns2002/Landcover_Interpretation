#!/usr/bin/env python3
"""RSE supplement item 3: Harvest F1 at training caps 50, 100, 150, 200 (v2 classifier),
recomputed on the common 168-cell set (the reported 0.49 at 50 / 0.12 at 200 are on the
full 180 cells).

Reuses cap_source()/cap_path()/CROSSWALK/_REF_LUT from scripts/build_changecap_sensitivity.py
(same prediction files, same crosswalk), restricted to the 168-cell exclusion list used
throughout this supplement.

Read-only check script; writes only
manuscript_formatting/supplement/changecap_harvest_f1_168.csv.

Usage:
    python scripts/supplement_changecap_168.py
"""

import glob
import importlib.util
import os
import re

import numpy as np
import pandas as pd
import rasterio

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "bcs", os.path.join(HERE, "build_changecap_sensitivity.py"))
bcs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bcs)

ROOT = os.path.dirname(HERE)
RF_DIR = f"{ROOT}/data/raw/rf_class_maps"
TRUTH_CSV = f"{ROOT}/exports/truth_selections.csv"
OUT = f"{ROOT}/manuscript_formatting/supplement"
HARVEST = 1

EXCLUDED_168 = {
    ("2019_2021", "17111"), ("2019_2021", "19683"),
    ("2020_2022", "32631"), ("2020_2022", "34240"), ("2020_2022", "50981"), ("2020_2022", "53151"),
    ("2021_2023", "15713"), ("2021_2023", "17731"), ("2021_2023", "17863"),
    ("2021_2023", "18400"), ("2021_2023", "19711"), ("2021_2023", "30292"),
}
EXCLUDED_CELL_IDS = {cid for _, cid in EXCLUDED_168}

from collections import defaultdict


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


def cell_bracket_map():
    """gid -> bracket, from the interpreted reference filenames (CKIT opt_<y1>_<y2> field)."""
    out = {}
    for p in glob.glob(os.path.join(RF_DIR, "**", "rf_class*Sentinel-2*.tif"), recursive=True):
        m = re.search(r"grid_(\d+)_.*opt_(\d{4}_\d{4})", os.path.basename(p))
        if m:
            out[bcs.bmc.pad(m.group(1))] = m.group(2)
    return out


def harvest_metrics(M):
    i = HARVEST - 1
    tp = M[i, i]
    row = M[i, :].sum()
    col = M[:, i].sum()
    pa = tp / row if row else float("nan")
    ua = tp / col if col else float("nan")
    f1 = 2 * pa * ua / (pa + ua) if (pa + ua) else float("nan")
    return pa, ua, f1, int(row), int(col)


def build_matrix_168(cap, gid2ref, gid2bracket, exclude_ids):
    M = np.zeros((10, 10), np.int64)
    for gid, bracket in gid2bracket.items():
        if gid in exclude_ids:
            continue
        rp = gid2ref[gid]
        pp = bcs.cap_path(cap, bracket, gid)
        if not os.path.exists(pp):
            raise SystemExit(f"missing prediction for cap {cap}, cell {gid}, bracket {bracket}: {pp}")
        _, _, band = bcs.cap_source(cap)
        with rasterio.open(pp) as pds, rasterio.open(rp) as rds:
            pred = pds.read(band)
            ref = bcs.collapse_ref(rds.read(1))
        valid = (ref >= 1) & (ref <= 10) & (pred >= 1) & (pred <= 10)
        np.add.at(M, (ref[valid] - 1, pred[valid] - 1), 1)
    return M


def main():
    os.makedirs(OUT, exist_ok=True)
    gid2ref = select_by_truth()
    assert len(gid2ref) == 180
    gid2bracket = cell_bracket_map()
    n_168 = sum(1 for gid in gid2bracket if gid not in EXCLUDED_CELL_IDS and gid in gid2ref)
    assert n_168 == 168, f"expected 168 cells, got {n_168}"

    rows = []
    for cap in bcs.CAPS:
        M = build_matrix_168(cap, gid2ref, gid2bracket, EXCLUDED_CELL_IDS)
        pa, ua, f1, support, predicted = harvest_metrics(M)
        rows.append(dict(cap=cap, UA_precision=round(ua, 4), PA_recall=round(pa, 4),
                         F1=round(f1, 4), support_px=support, predicted_px=predicted, n_cells=168))
        print(f"cap={cap:>3}  UA={ua:.4f}  PA={pa:.4f}  F1={f1:.4f}  support={support:,}  "
              f"predicted={predicted:,}")

    df = pd.DataFrame(rows)
    path = os.path.join(OUT, "changecap_harvest_f1_168.csv")
    df.to_csv(path, index=False)
    print(f"\nwrote {path}")
    print(df.to_string(index=False))
    print("\nreported (180 cells): 0.49 at cap 50, 0.12 at cap 200 (per note.md: F1=0.494, 0.119)")


if __name__ == "__main__":
    main()
