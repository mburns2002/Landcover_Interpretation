#!/usr/bin/env python3
"""Cell-set check: recompute the ten-class confusion-matrix metrics (OA, kappa,
macro-F1, mean IoU, per-class PA/UA/F1/IoU) for v2-v6 on the common 168-cell
set (180 adjudicated cells minus the 12 cells where spec_all is entirely
nodata), using the same confusion/metric code as build_transfer_confusion.py
(metrics(), crosswalk, pixel-aligned read, no resampling).

Also recomputes on the full 180 cells first, as a self-check that this script
reproduces table_2_3.csv / table_2_4.csv (v2 pooled OA 0.659 etc.) before
trusting the 168-cell numbers.

Read-only check script; writes only reports/cellset_check/ten_class_oa_168.csv,
reports/cellset_check/ten_class_perclass_f1_168.csv, and
reports/cellset_check/ten_class_oa_by_bracket_168.csv.

Usage:
    python scripts/cellset_check_10class.py
"""

import glob
import os
import re
from collections import defaultdict

import numpy as np
import pandas as pd
import rasterio

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRED_DIR = f"{ROOT}/data/raw/transfer_predictions"
RF_DIR = f"{ROOT}/data/raw/rf_class_maps"
TRUTH_CSV = f"{ROOT}/exports/truth_selections.csv"
OUT = f"{ROOT}/reports/cellset_check"
VBAND = {"v2": 1, "v3": 2, "v4": 3, "v5": 4, "v6": 5}
CROSSWALK = {0: 4, 1: 6, 2: 7, 3: 3, 4: 5, 5: 8, 20: 1, 30: 2, 50: 10, 62: 9}
NAMES = {1: "Harvest", 2: "Development", 3: "Forest", 4: "Urban", 5: "Water",
         6: "Agriculture", 7: "Grass/Shrub", 8: "Wetland", 9: "Beaver", 10: "Insect/Disease"}
BRACKETS = ["2017_2019", "2018_2020", "2019_2021", "2020_2022", "2021_2023"]

EXCLUDED_168 = {
    ("2019_2021", "17111"), ("2019_2021", "19683"),
    ("2020_2022", "32631"), ("2020_2022", "34240"), ("2020_2022", "50981"), ("2020_2022", "53151"),
    ("2021_2023", "15713"), ("2021_2023", "17731"), ("2021_2023", "17863"),
    ("2021_2023", "18400"), ("2021_2023", "19711"), ("2021_2023", "30292"),
}


def cell_id_from(path):
    return re.search(r"cell(\d+)\.tif$", os.path.basename(path)).group(1)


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


def metrics(M):
    """Identical formulas to build_transfer_confusion.py:metrics()."""
    M = M.astype(float)
    tp = np.diag(M); row = M.sum(1); col = M.sum(0); tot = M.sum()
    with np.errstate(divide="ignore", invalid="ignore"):
        recall = np.where(row > 0, tp / row, np.nan)
        precision = np.where(col > 0, tp / col, np.nan)
        f1 = np.where((precision + recall) > 0, 2 * precision * recall / (precision + recall), np.nan)
        iou = np.where((row + col - tp) > 0, tp / (row + col - tp), np.nan)
    present = row > 0
    oa = tp.sum() / tot if tot else np.nan
    pe = (row * col).sum() / (tot * tot) if tot else np.nan
    kappa = (oa - pe) / (1 - pe) if tot and (1 - pe) != 0 else np.nan
    return dict(OA=oa, kappa=kappa,
                macro_F1=np.nanmean(f1[present]) if present.any() else np.nan,
                mean_IoU=np.nanmean(iou[present]) if present.any() else np.nan,
                precision=precision, recall=recall, f1=f1, iou=iou, support=row)


def build_matrix(gid2ref, variant, brackets=BRACKETS, exclude=frozenset()):
    M = np.zeros((10, 10), dtype=np.int64)
    n_cells = 0
    for bracket in brackets:
        files = sorted(glob.glob(f"{PRED_DIR}/{bracket}/pred_{bracket}_cell*.tif"))
        for f in files:
            gid = cell_id_from(f)
            if (bracket, gid) in exclude:
                continue
            ref_path = gid2ref[gid]
            with rasterio.open(f) as s:
                pred = s.read(VBAND[variant])
            with rasterio.open(ref_path) as s:
                rf_arr = s.read(1)
            ref = np.zeros_like(rf_arr, dtype=np.uint8)
            for rf_code, model_code in CROSSWALK.items():
                ref[rf_arr == rf_code] = model_code
            valid = (ref >= 1) & (ref <= 10) & (pred >= 1) & (pred <= 10)
            np.add.at(M, (ref[valid] - 1, pred[valid] - 1), 1)
            n_cells += 1
    return M, n_cells


def main():
    os.makedirs(OUT, exist_ok=True)
    gid2ref = select_by_truth()
    assert len(gid2ref) == 180, f"expected 180 adjudicated interpreted cells, got {len(gid2ref)}"

    variants = ["v2", "v3", "v4", "v5", "v6"]

    print("=== self-check: full 180 cells (should match table_2_3.csv) ===")
    pooled_180 = {}
    for v in variants:
        M, n = build_matrix(gid2ref, v)
        m = metrics(M)
        pooled_180[v] = (M, m, n)
        print(f"  {v}: OA={m['OA']:.3f} kappa={m['kappa']:.3f} macroF1={m['macro_F1']:.3f} "
              f"meanIoU={m['mean_IoU']:.3f} n_cells={n}")

    print("\n=== 168-cell common set (excluding the 12 blank-spec_all cells) ===")
    rows_oa = []
    rows_f1 = []
    pooled_168 = {}
    for v in variants:
        M, n = build_matrix(gid2ref, v, exclude=EXCLUDED_168)
        m = metrics(M)
        pooled_168[v] = (M, m, n)
        rows_oa.append(dict(source=v, OA=round(m["OA"], 4), kappa=round(m["kappa"], 4),
                            macro_F1=round(m["macro_F1"], 4), mean_IoU=round(m["mean_IoU"], 4),
                            n_cells=n, total_pixels=int(M.sum())))
        for code in range(1, 11):
            i = code - 1
            rows_f1.append(dict(source=v, class_code=code, class_name=NAMES[code],
                                precision=round(float(m["precision"][i]), 4) if not np.isnan(m["precision"][i]) else "",
                                recall=round(float(m["recall"][i]), 4) if not np.isnan(m["recall"][i]) else "",
                                f1=round(float(m["f1"][i]), 4) if not np.isnan(m["f1"][i]) else "",
                                iou=round(float(m["iou"][i]), 4) if not np.isnan(m["iou"][i]) else "",
                                support=int(m["support"][i]), n_cells=n))
        print(f"  {v}: OA={m['OA']:.3f} kappa={m['kappa']:.3f} macroF1={m['macro_F1']:.3f} "
              f"meanIoU={m['mean_IoU']:.3f} n_cells={n}")

    pd.DataFrame(rows_oa).to_csv(os.path.join(OUT, "ten_class_oa_168.csv"), index=False)
    pd.DataFrame(rows_f1).to_csv(os.path.join(OUT, "ten_class_perclass_f1_168.csv"), index=False)

    # OA by bracket, 168-cell restricted
    print("\n=== OA by bracket, 168-cell restricted ===")
    rows_bracket = []
    for v in variants:
        for bracket in BRACKETS:
            M, n = build_matrix(gid2ref, v, brackets=[bracket], exclude=EXCLUDED_168)
            m = metrics(M)
            rows_bracket.append(dict(source=v, bracket=bracket, OA=round(m["OA"], 4),
                                     n_cells=n, total_pixels=int(M.sum())))
        print(f"  {v} done")
    pd.DataFrame(rows_bracket).to_csv(os.path.join(OUT, "ten_class_oa_by_bracket_168.csv"), index=False)

    print(f"\nwrote {OUT}/ten_class_oa_168.csv, ten_class_perclass_f1_168.csv, "
          f"ten_class_oa_by_bracket_168.csv")


if __name__ == "__main__":
    main()
