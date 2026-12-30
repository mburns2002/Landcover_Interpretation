#!/usr/bin/env python3
"""Reproducibility check: neighbor-change on the common 168-cell set, for v2-v6,
spec_all, and the interpreted reference -- same definition as
model_speckle_current.py (horizontal-adjacent, both-valid pixel pairs, pooled
over all cells, not averaged per cell), which itself runs on the full 180-cell
set, not 168. This is a read-only check script: it does not modify
model_speckle_current.py or any existing report.

The 12 cells excluded to go from 180 to the common 168-cell set are the spec_all
blank-raster cells documented in
reports/spectral_composite_classified_maps/note.md and
manuscript_formatting/consistency_report.md section A:
  2019_2021: 17111, 19683
  2020_2022: 32631, 34240, 50981, 53151
  2021_2023: 15713, 17731, 17863, 18400, 19711, 30292

Interpreted reference: the single adjudicated-reviewer raster per cell (from
exports/truth_selections.csv), remapped from CKIT codes to the common 1-10
codes via the CROSSWALK below (same dict used by build_transfer_confusion.py /
build_speckle_crops_figure.py / extract_ckit_grids.py). Unmapped CKIT codes
(10=Unknown, 13=Other, and anything else) become 0 (background/invalid), the
same convention compare_interpreted_vs_model.to_common_rf() uses.

Note on the two crosswalks in this repo: data/reference/class_crosswalk.csv
(used by compare_interpreted_vs_model.py / spatial_structure.py) swaps model
codes 4 and 5 (Urban/Water) relative to the CROSSWALK dict used here and in
build_transfer_confusion.py. This is a relabeling bijection on those two codes
only; it does not change which pixels are valid or which neighboring pixels
agree/differ, so it cannot change a neighbor-change fraction. Flagged in the
written-up report, not re-litigated here.

Output: reports/neighbor_change_check/neighbor_change_168cells.csv (new file;
does not touch reports/model_comparison*/ ).

Usage:
    python scripts/neighbor_change_168cells_check.py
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
SPEC_DIR = f"{ROOT}/data/raw/spectral_transferability_10class_percell"
RF_DIR = f"{ROOT}/data/raw/rf_class_maps"
TRUTH_CSV = f"{ROOT}/exports/truth_selections.csv"
OUT = f"{ROOT}/reports/neighbor_change_check"
VBAND = {"v2": 1, "v3": 2, "v4": 3, "v5": 4, "v6": 5}
CROSSWALK = {0: 4, 1: 6, 2: 7, 3: 3, 4: 5, 5: 8, 20: 1, 30: 2, 50: 10, 62: 9}

EXCLUDED_168 = {
    ("2019_2021", "17111"), ("2019_2021", "19683"),
    ("2020_2022", "32631"), ("2020_2022", "34240"), ("2020_2022", "50981"), ("2020_2022", "53151"),
    ("2021_2023", "15713"), ("2021_2023", "17731"), ("2021_2023", "17863"),
    ("2021_2023", "18400"), ("2021_2023", "19711"), ("2021_2023", "30292"),
}
EXCLUDED_CELL_IDS = {cid for _, cid in EXCLUDED_168}


def cell_id_from(path, prefix):
    m = re.search(prefix + r"_cell(\d+)\.tif$", os.path.basename(path))
    return m.group(1)


def bracket_from(path):
    return os.path.basename(os.path.dirname(path))


def accumulate(a_list, diff, valid, total):
    """a_list: iterable of 2D uint arrays (0 = invalid/background)."""
    for a in a_list:
        left, right = a[:, :-1], a[:, 1:]
        both = (left > 0) & (right > 0)
        total += left.size
        valid += int(both.sum())
        diff += int((both & (left != right)).sum())
    return diff, valid, total


def embedding_arrays_168():
    """v2-v6: transfer_predictions tiles, 168-cell set (180 minus the 12 spec_all-blank cells)."""
    files = sorted(glob.glob(f"{PRED_DIR}/*/pred_*.tif"))
    kept = [f for f in files
            if (bracket_from(f), cell_id_from(f, "pred_" + bracket_from(f))) not in EXCLUDED_168]
    assert len(kept) == 168, f"expected 168 embedding cells, got {len(kept)}"
    return kept


def spec_all_arrays_168():
    """spec_all: single-band predictions, 168-cell set; assert none of the kept 168 is blank."""
    files = sorted(glob.glob(f"{SPEC_DIR}/*/pred_specall_*.tif"))
    kept = [f for f in files
            if (bracket_from(f), cell_id_from(f, "pred_specall_" + bracket_from(f))) not in EXCLUDED_168]
    assert len(kept) == 168, f"expected 168 spec_all cells, got {len(kept)}"
    for f in kept:
        with rasterio.open(f) as s:
            a = s.read(1)
        if not (a >= 1).any():
            raise SystemExit(f"unexpected blank spec_all raster kept in the 168-set: {f}")
    return kept


def select_by_truth():
    """One Sentinel-2 interpreted raster per cell_id, the adjudicated reviewer per
    exports/truth_selections.csv (same matching rule as spatial_structure.select_by_truth)."""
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
    return sorted(kept)


def interpreted_arrays_168():
    pairs = select_by_truth()
    assert len(pairs) == 180, f"expected 180 adjudicated interpreted cells, got {len(pairs)}"
    kept = [(gid, path) for gid, path in pairs if gid not in EXCLUDED_CELL_IDS]
    assert len(kept) == 168, f"expected 168 interpreted cells after exclusion, got {len(kept)}"
    for gid, path in kept:
        with rasterio.open(path) as s:
            rf_arr = s.read(1)
        common = np.zeros_like(rf_arr, dtype=np.uint8)
        for rf_code, model_code in CROSSWALK.items():
            common[rf_arr == rf_code] = model_code
        yield common


def main():
    os.makedirs(OUT, exist_ok=True)
    rows = []

    print("v2-v6 (168-cell, transfer_predictions) ...")
    files = embedding_arrays_168()
    diff = {v: 0 for v in VBAND}; valid = {v: 0 for v in VBAND}; total = {v: 0 for v in VBAND}
    for f in files:
        with rasterio.open(f) as s:
            for v, b in VBAND.items():
                a = s.read(b)
                diff[v], valid[v], total[v] = accumulate([a], diff[v], valid[v], total[v])
    for v in VBAND:
        rows.append(dict(source=v, neighbor_change=round(diff[v] / valid[v], 4),
                         valid_pairs=valid[v], diff_pairs=diff[v], total_pairs=total[v],
                         coverage=round(valid[v] / total[v], 4), n_cells=len(files)))
        print(f"  {v}: {rows[-1]['neighbor_change']:.4f}")

    print("spec_all (168-cell) ...")
    files = spec_all_arrays_168()
    d = vl = tt = 0
    for f in files:
        with rasterio.open(f) as s:
            a = s.read(1)
        d, vl, tt = accumulate([a], d, vl, tt)
    rows.append(dict(source="spec_all", neighbor_change=round(d / vl, 4),
                     valid_pairs=vl, diff_pairs=d, total_pairs=tt,
                     coverage=round(vl / tt, 4), n_cells=len(files)))
    print(f"  spec_all: {rows[-1]['neighbor_change']:.4f}")

    print("interpreted reference (168-cell, adjudicated) ...")
    d = vl = tt = 0
    n = 0
    for a in interpreted_arrays_168():
        d, vl, tt = accumulate([a], d, vl, tt)
        n += 1
    rows.append(dict(source="interpreted", neighbor_change=round(d / vl, 4),
                     valid_pairs=vl, diff_pairs=d, total_pairs=tt,
                     coverage=round(vl / tt, 4), n_cells=n))
    print(f"  interpreted: {rows[-1]['neighbor_change']:.4f}")

    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(OUT, "neighbor_change_168cells.csv"), index=False)
    print(f"\nwrote {OUT}/neighbor_change_168cells.csv")
    print(df.to_string(index=False))


if __name__ == "__main__":
    main()
