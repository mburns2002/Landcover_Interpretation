#!/usr/bin/env python3
"""Direct test: does the Urban/Water crosswalk choice change v2's confusion matrix?

Builds v2's ten-class confusion matrix on the common 168-cell set twice -- once
remapping the interpreted reference with crosswalk (a) (the hardcoded dict in
build_transfer_confusion.py:46 / build_speckle_crops_figure.py:43 /
extract_ckit_grids.py:36), once with crosswalk (b)
(data/reference/class_crosswalk.csv, as used by compare_interpreted_vs_model.py
/ spatial_structure.py) -- and reports Urban and Water producer's/user's
accuracy and overall accuracy both ways.

Read-only check script; writes only reports/crosswalk_check/v2_urban_water_both_crosswalks.csv.

Usage:
    python scripts/crosswalk_check_v2_confusion.py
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
OUT = f"{ROOT}/reports/crosswalk_check"
NAMES = {1: "Harvest", 2: "Development", 3: "Forest", 4: "Urban", 5: "Water",
         6: "Agriculture", 7: "Grass/Shrub", 8: "Wetland", 9: "Beaver", 10: "Insect/Disease"}

# crosswalk (a): hardcoded dict, build_transfer_confusion.py:46 etc.
CROSSWALK_A = {0: 4, 1: 6, 2: 7, 3: 3, 4: 5, 5: 8, 20: 1, 30: 2, 50: 10, 62: 9}

# crosswalk (b): derived from data/reference/class_crosswalk.csv (rf_code -> model_code),
# same logic as compare_interpreted_vs_model.load_mappings()
_cw_df = pd.read_csv(f"{ROOT}/data/reference/class_crosswalk.csv")
CROSSWALK_B = {}
for r in _cw_df.itertuples():
    if pd.notna(r.model_code) and pd.notna(r.rf_code) and int(r.model_code) > 0:
        CROSSWALK_B[int(r.rf_code)] = int(r.model_code)

EXCLUDED_168 = {
    ("2019_2021", "17111"), ("2019_2021", "19683"),
    ("2020_2022", "32631"), ("2020_2022", "34240"), ("2020_2022", "50981"), ("2020_2022", "53151"),
    ("2021_2023", "15713"), ("2021_2023", "17731"), ("2021_2023", "17863"),
    ("2021_2023", "18400"), ("2021_2023", "19711"), ("2021_2023", "30292"),
}


def bracket_from(path):
    return os.path.basename(os.path.dirname(path))


def cell_id_from(path):
    return re.search(r"cell(\d+)\.tif$", os.path.basename(path)).group(1)


def select_by_truth():
    """One Sentinel-2 interpreted raster per cell_id, the adjudicated reviewer per
    exports/truth_selections.csv (same matching rule used in prior checks)."""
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


def v2_cells_168():
    files = sorted(glob.glob(f"{PRED_DIR}/*/pred_*.tif"))
    kept = [f for f in files if (bracket_from(f), cell_id_from(f)) not in EXCLUDED_168]
    assert len(kept) == 168, f"expected 168 v2 cells, got {len(kept)}"
    return kept


def confusion_matrix(crosswalk):
    gid2ref = select_by_truth()
    assert len(gid2ref) == 180, f"expected 180 adjudicated interpreted cells, got {len(gid2ref)}"
    cm = np.zeros((10, 10), dtype=np.int64)  # rows=reference, cols=prediction (v2, band 1)
    n_cells = 0
    for pred_path in v2_cells_168():
        gid = cell_id_from(pred_path)
        ref_path = gid2ref[gid]
        with rasterio.open(pred_path) as s:
            pred = s.read(1)
        with rasterio.open(ref_path) as s:
            rf_arr = s.read(1)
        ref = np.zeros_like(rf_arr, dtype=np.uint8)
        for rf_code, model_code in crosswalk.items():
            ref[rf_arr == rf_code] = model_code
        valid = (ref >= 1) & (ref <= 10) & (pred >= 1) & (pred <= 10)
        np.add.at(cm, (ref[valid] - 1, pred[valid] - 1), 1)
        n_cells += 1
    assert n_cells == 168
    return cm


def metrics(cm, code):
    i = code - 1
    tp = cm[i, i]
    row = cm[i, :].sum()   # reference total for this class (denominator of PA)
    col = cm[:, i].sum()   # prediction total for this class (denominator of UA)
    pa = tp / row if row else float("nan")
    ua = tp / col if col else float("nan")
    return pa, ua


def overall_accuracy(cm):
    return np.trace(cm) / cm.sum()


def main():
    os.makedirs(OUT, exist_ok=True)
    print("crosswalk (a) hardcoded dict:", CROSSWALK_A)
    print("crosswalk (b) from class_crosswalk.csv:", CROSSWALK_B)
    print("identical mapping:", CROSSWALK_A == CROSSWALK_B)

    rows = []
    for label, cw in [("a_hardcoded_dict", CROSSWALK_A), ("b_class_crosswalk_csv", CROSSWALK_B)]:
        print(f"\nbuilding v2 confusion matrix, crosswalk {label} ...")
        cm = confusion_matrix(cw)
        oa = overall_accuracy(cm)
        for code in (4, 5):
            pa, ua = metrics(cm, code)
            rows.append(dict(crosswalk=label, code=code, cls=NAMES[code],
                             producers_accuracy=round(pa, 4), users_accuracy=round(ua, 4),
                             reference_support=int(cm[code - 1, :].sum()),
                             predicted_count=int(cm[:, code - 1].sum()),
                             overall_accuracy=round(oa, 4)))
        print(pd.DataFrame(rows[-2:]).to_string(index=False))

    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(OUT, "v2_urban_water_both_crosswalks.csv"), index=False)
    print(f"\nwrote {OUT}/v2_urban_water_both_crosswalks.csv")

    a = df[df.crosswalk == "a_hardcoded_dict"].reset_index(drop=True)
    b = df[df.crosswalk == "b_class_crosswalk_csv"].reset_index(drop=True)
    identical = a[["code", "producers_accuracy", "users_accuracy", "overall_accuracy"]].equals(
        b[["code", "producers_accuracy", "users_accuracy", "overall_accuracy"]])
    print("Urban/Water PA, UA, and OA identical between crosswalk (a) and (b):", identical)


if __name__ == "__main__":
    main()
