#!/usr/bin/env python3
"""Cell-set check: recompute the 5-class collapse OA (Table S4 equivalent) and
per-class F1 against the interpreted reference (model_vs_interpreter_5class
equivalent) for v2-v6 on the common 168-cell set, using the same collapse
definitions and metrics as collapsed_5class_confusion.py (_REF_COLLAPSE,
_MODEL_COLLAPSE, cell_confusion, metrics).

Self-checks against the full 180-cell numbers first (v4 OA should land near
0.894, matching S4.csv) before reporting the 168-cell numbers.

Read-only check script; writes only reports/cellset_check/five_class_oa_168.csv
and reports/cellset_check/model_vs_interpreter_perclass_168.csv.

Usage:
    python scripts/cellset_check_5class.py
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
BRACKETS = ["2017_2019", "2018_2020", "2019_2021", "2020_2022", "2021_2023"]
CLASS5 = {1: "Stable", 2: "Harvest", 3: "Development", 4: "Insect/Disease", 5: "Beaver"}

# identical to collapsed_5class_confusion.py
_REF_COLLAPSE = np.zeros(63, np.uint8)
for _c in (0, 1, 2, 3, 4, 5, 13):
    _REF_COLLAPSE[_c] = 1
_REF_COLLAPSE[20] = 2; _REF_COLLAPSE[30] = 3; _REF_COLLAPSE[50] = 4; _REF_COLLAPSE[62] = 5
_MODEL_COLLAPSE = np.array([0, 2, 3, 1, 1, 1, 1, 1, 1, 5, 4], np.uint8)

EXCLUDED_168 = {
    ("2019_2021", "17111"), ("2019_2021", "19683"),
    ("2020_2022", "32631"), ("2020_2022", "34240"), ("2020_2022", "50981"), ("2020_2022", "53151"),
    ("2021_2023", "15713"), ("2021_2023", "17731"), ("2021_2023", "17863"),
    ("2021_2023", "18400"), ("2021_2023", "19711"), ("2021_2023", "30292"),
}


def cell_id_from(path):
    return re.search(r"cell(\d+)\.tif$", os.path.basename(path)).group(1)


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


def cell_confusion(rf_arr, model_arr):
    ref = _REF_COLLAPSE[np.where((rf_arr >= 0) & (rf_arr <= 62), rf_arr, 0)]
    mdl = _MODEL_COLLAPSE[np.where(model_arr <= 10, model_arr, 0)]
    valid = (ref >= 1) & (ref <= 5) & (mdl >= 1) & (mdl <= 5)
    cm = np.zeros((5, 5), dtype=np.int64)
    np.add.at(cm, (ref[valid] - 1, mdl[valid] - 1), 1)
    return cm


def metrics(M):
    M = M.astype(float)
    tp = np.diag(M)
    row = M.sum(1); col = M.sum(0); tot = M.sum()
    with np.errstate(divide="ignore", invalid="ignore"):
        recall = np.where(row > 0, tp / row, np.nan)
        precision = np.where(col > 0, tp / col, np.nan)
        f1 = np.where((precision + recall) > 0, 2 * precision * recall / (precision + recall), np.nan)
    present = row > 0
    oa = tp.sum() / tot if tot else np.nan
    pe = (row * col).sum() / (tot * tot) if tot else np.nan
    kappa = (oa - pe) / (1 - pe) if tot and (1 - pe) != 0 else np.nan
    return dict(OA=oa, kappa=kappa,
                macro_F1=np.nanmean(f1[present]) if present.any() else np.nan,
                baseline_OA=row.max() / tot if tot else np.nan,
                precision=precision, recall=recall, f1=f1, support=row)


def build_matrix(gid2ref, variant, exclude=frozenset()):
    M = np.zeros((5, 5), dtype=np.int64)
    n_cells = 0
    for bracket in BRACKETS:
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
            M += cell_confusion(rf_arr, pred)
            n_cells += 1
    return M, n_cells


def main():
    os.makedirs(OUT, exist_ok=True)
    gid2ref = select_by_truth()
    assert len(gid2ref) == 180

    variants = ["v2", "v3", "v4", "v5", "v6"]

    print("=== self-check: full 180 cells (v4 should land near S4.csv's 0.894) ===")
    for v in variants:
        M, n = build_matrix(gid2ref, v)
        m = metrics(M)
        print(f"  {v}: OA={m['OA']:.4f} n_cells={n}")

    print("\n=== 168-cell common set ===")
    rows_oa, rows_f1 = [], []
    for v in variants:
        M, n = build_matrix(gid2ref, v, exclude=EXCLUDED_168)
        m = metrics(M)
        rows_oa.append(dict(source=v, OA=round(m["OA"], 4), kappa=round(m["kappa"], 4),
                            macro_F1=round(m["macro_F1"], 4), baseline_OA=round(m["baseline_OA"], 4),
                            n_cells=n, total_pixels=int(M.sum())))
        for code in range(1, 6):
            i = code - 1
            rows_f1.append(dict(source=v, class_code=code, cls=CLASS5[code],
                                f1=round(float(m["f1"][i]), 4) if not np.isnan(m["f1"][i]) else "",
                                precision=round(float(m["precision"][i]), 4) if not np.isnan(m["precision"][i]) else "",
                                recall=round(float(m["recall"][i]), 4) if not np.isnan(m["recall"][i]) else "",
                                support=int(m["support"][i]), n_cells=n))
        print(f"  {v}: OA={m['OA']:.4f} kappa={m['kappa']:.4f} macroF1={m['macro_F1']:.4f} "
              f"baselineOA={m['baseline_OA']:.4f} n_cells={n}")

    pd.DataFrame(rows_oa).to_csv(os.path.join(OUT, "five_class_oa_168.csv"), index=False)
    pivot = pd.DataFrame(rows_f1).pivot(index="source", columns="cls", values="f1")
    pivot.to_csv(os.path.join(OUT, "model_vs_interpreter_perclass_168.csv"))
    pd.DataFrame(rows_f1).to_csv(os.path.join(OUT, "model_vs_interpreter_perclass_168_long.csv"), index=False)
    print(f"\nwrote {OUT}/five_class_oa_168.csv, model_vs_interpreter_perclass_168.csv")


if __name__ == "__main__":
    main()
