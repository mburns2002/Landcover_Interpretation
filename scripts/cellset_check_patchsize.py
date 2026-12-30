#!/usr/bin/env python3
"""Cell-set check: recompute patch-size and Moran's I statistics (table_2_6.csv
equivalent) for v2-v6, spec_all, and the interpreted reference, all restricted
to exactly the same common 168-cell set (dropping the 12 cells entirely for
every source, rather than letting spec_all's blank cells silently contribute
zero patches while the other sources draw from all 180, as
reports/spatial_structure/with_spec_all/ currently does).

Reuses the same patch_sizes()/morans_i()/area_ecdf()/median_by_area() logic as
scripts/spatial_structure.py (8-connectivity, PIX_HA=0.01, per-class patch
labeling, queen-contiguity Moran's I on the class raster).

Read-only check script; writes only reports/cellset_check/patch_size_168.csv.

Usage:
    python scripts/cellset_check_patchsize.py
"""

import glob
import os
import re
from collections import defaultdict

import numpy as np
import pandas as pd
import rasterio
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRED_DIR = f"{ROOT}/data/raw/transfer_predictions"
SPEC_DIR = f"{ROOT}/data/raw/spectral_transferability_10class_percell"
RF_DIR = f"{ROOT}/data/raw/rf_class_maps"
TRUTH_CSV = f"{ROOT}/exports/truth_selections.csv"
OUT = f"{ROOT}/reports/cellset_check"
VBAND = {"v2": 1, "v3": 2, "v4": 3, "v5": 4, "v6": 5}
CROSSWALK = {0: 4, 1: 6, 2: 7, 3: 3, 4: 5, 5: 8, 20: 1, 30: 2, 50: 10, 62: 9}
PIX_HA = 0.01
STRUCT = np.ones((3, 3), int)
CLASSES = list(range(1, 11))

EXCLUDED_168 = {
    ("2019_2021", "17111"), ("2019_2021", "19683"),
    ("2020_2022", "32631"), ("2020_2022", "34240"), ("2020_2022", "50981"), ("2020_2022", "53151"),
    ("2021_2023", "15713"), ("2021_2023", "17731"), ("2021_2023", "17863"),
    ("2021_2023", "18400"), ("2021_2023", "19711"), ("2021_2023", "30292"),
}
EXCLUDED_CELL_IDS = {cid for _, cid in EXCLUDED_168}


def cell_id_from(path, prefix):
    return re.search(prefix + r"_cell(\d+)\.tif$", os.path.basename(path)).group(1)


def bracket_from(path):
    return os.path.basename(os.path.dirname(path))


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


def patch_sizes(arr):
    out = {}
    for c in CLASSES:
        mask = arr == c
        if not mask.any():
            continue
        lab, n = ndimage.label(mask, structure=STRUCT)
        if n:
            out[c] = np.bincount(lab.ravel())[1:]
    return out


def morans_i(x, valid):
    x = x.astype(np.float64)
    N = int(valid.sum())
    if N < 3:
        return np.nan
    m = x[valid].mean()
    d = np.where(valid, x - m, 0.0)
    denom = float(((x[valid] - m) ** 2).sum())
    if denom == 0:
        return np.nan
    pairs = [((slice(None), slice(0, -1)), (slice(None), slice(1, None))),
             ((slice(0, -1), slice(None)), (slice(1, None), slice(None))),
             ((slice(0, -1), slice(0, -1)), (slice(1, None), slice(1, None))),
             ((slice(0, -1), slice(1, None)), (slice(1, None), slice(0, -1)))]
    num = 0.0; W = 0
    for sa, sb in pairs:
        both = valid[sa] & valid[sb]
        num += float((d[sa][both] * d[sb][both]).sum())
        W += int(both.sum())
    if W == 0:
        return np.nan
    return (N / W) * (num / denom)


def area_ecdf(sizes_px):
    s = np.sort(np.asarray(sizes_px, dtype=float))
    if s.size == 0:
        return s, s
    return s, np.cumsum(s) / s.sum()


def median_by_area(sizes_px):
    s, cf = area_ecdf(sizes_px)
    if s.size == 0:
        return np.nan
    return float(s[np.searchsorted(cf, 0.5)]) * PIX_HA


def collect(arrays):
    pooled = []
    morans = []
    for arr in arrays:
        ps = patch_sizes(arr)
        for sizes in ps.values():
            pooled.append(sizes)
        morans.append(morans_i(arr, arr > 0))
    pooled = np.concatenate(pooled) if pooled else np.array([])
    morans = np.array([x for x in morans if not np.isnan(x)])
    return pooled, morans


def embedding_arrays(variant, gid2cell):
    for bracket, gid in gid2cell:
        f = f"{PRED_DIR}/{bracket}/pred_{bracket}_cell{gid}.tif"
        with rasterio.open(f) as s:
            yield s.read(VBAND[variant])


def spec_all_arrays(gid2cell):
    for bracket, gid in gid2cell:
        f = f"{SPEC_DIR}/{bracket}/pred_specall_{bracket}_cell{gid}.tif"
        with rasterio.open(f) as s:
            yield s.read(1)


def interpreted_arrays(gid2ref, gid2cell):
    for _, gid in gid2cell:
        with rasterio.open(gid2ref[gid]) as s:
            rf_arr = s.read(1)
        common = np.zeros_like(rf_arr, dtype=np.uint8)
        for rf_code, model_code in CROSSWALK.items():
            common[rf_arr == rf_code] = model_code
        yield common


def main():
    os.makedirs(OUT, exist_ok=True)

    # 168-cell (bracket, cell_id) list, derived from the transfer_predictions glob
    files = sorted(glob.glob(f"{PRED_DIR}/*/pred_*.tif"))
    gid2cell = [(bracket_from(f), cell_id_from(f, "pred_" + bracket_from(f))) for f in files]
    gid2cell = [(b, g) for b, g in gid2cell if (b, g) not in EXCLUDED_168]
    assert len(gid2cell) == 168, f"expected 168, got {len(gid2cell)}"

    gid2ref = select_by_truth()
    assert len(gid2ref) == 180

    rows = []

    print("interpreted (168-cell, adjudicated) ...")
    pooled, morans = collect(interpreted_arrays(gid2ref, gid2cell))
    rows.append(dict(source="interpreted", n_patches=int(pooled.size),
                     mean_patch_ha=round(float(pooled.mean()) * PIX_HA, 4) if pooled.size else np.nan,
                     median_by_area_ha=round(median_by_area(pooled), 4),
                     morans_i_mean=round(float(morans.mean()), 4) if morans.size else np.nan,
                     morans_i_std=round(float(morans.std()), 4) if morans.size else np.nan,
                     n_cells=168))
    print(f"  {rows[-1]}")

    for v in VBAND:
        print(f"{v} (168-cell) ...")
        pooled, morans = collect(embedding_arrays(v, gid2cell))
        rows.append(dict(source=v, n_patches=int(pooled.size),
                         mean_patch_ha=round(float(pooled.mean()) * PIX_HA, 4) if pooled.size else np.nan,
                         median_by_area_ha=round(median_by_area(pooled), 4),
                         morans_i_mean=round(float(morans.mean()), 4) if morans.size else np.nan,
                         morans_i_std=round(float(morans.std()), 4) if morans.size else np.nan,
                         n_cells=168))
        print(f"  {rows[-1]}")

    print("spec_all (168-cell) ...")
    pooled, morans = collect(spec_all_arrays(gid2cell))
    rows.append(dict(source="spec_all", n_patches=int(pooled.size),
                     mean_patch_ha=round(float(pooled.mean()) * PIX_HA, 4) if pooled.size else np.nan,
                     median_by_area_ha=round(median_by_area(pooled), 4),
                     morans_i_mean=round(float(morans.mean()), 4) if morans.size else np.nan,
                     morans_i_std=round(float(morans.std()), 4) if morans.size else np.nan,
                     n_cells=168))
    print(f"  {rows[-1]}")

    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(OUT, "patch_size_168.csv"), index=False)
    print(f"\nwrote {OUT}/patch_size_168.csv")
    print(df.to_string(index=False))


if __name__ == "__main__":
    main()
