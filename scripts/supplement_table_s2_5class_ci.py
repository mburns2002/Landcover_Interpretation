#!/usr/bin/env python3
"""RSE supplement item 2: five-class design-based OA / macro-F1 / mean IoU with bootstrap
95% CIs, for v2-v6 and spec_all, on the common 168-cell set.

Checked first: neither existing 168-cell five-class table has what's needed here.
- manuscript_formatting/tables/T4.csv ("Table 4", from scripts/spectral_collapsed_5class.py)
  has point estimates only for v2-v6 (no CIs); only spec_all gets a full bootstrap/ratio CI
  treatment in reports/spectral_composite_classified_maps/collapsed_5class/metrics_long.csv.
- manuscript_formatting/tables/S4.csv ("Table S4", from scripts/collapsed_5class_confusion.py)
  has bootstrap CIs, but for v2-v6 only, on the full 180 cells, and has no spec_all row.

So this script computes a fresh, consistent bootstrap CI (same method as both of the above:
collapsed_5class_confusion.bootstrap_cis, cell-level resampling, 2000 replicates, seed 42) for
all six sources on the identical 168-cell set, reusing the same crosswalk-free 5-class collapse
(_REF_COLLAPSE / _MODEL_COLLAPSE / cell_confusion / metrics from collapsed_5class_confusion.py).

Per the task instructions, Cohen's kappa is not reported anywhere in this output.

Read-only check script; writes only
manuscript_formatting/supplement/table_s2_5class_ci_168.csv.

Usage:
    python scripts/supplement_table_s2_5class_ci.py
"""

import glob
import importlib.util
import os
import re
from collections import defaultdict

import numpy as np
import pandas as pd
import rasterio

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("cc", os.path.join(HERE, "collapsed_5class_confusion.py"))
cc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cc)

ROOT = os.path.dirname(HERE)
PRED_DIR = f"{ROOT}/data/raw/transfer_predictions"
SPEC_DIR = f"{ROOT}/data/raw/spectral_transferability_10class_percell"
RF_DIR = f"{ROOT}/data/raw/rf_class_maps"
TRUTH_CSV = f"{ROOT}/exports/truth_selections.csv"
OUT = f"{ROOT}/manuscript_formatting/supplement"
VBAND = {"v2": 1, "v3": 2, "v4": 3, "v5": 4, "v6": 5}

EXCLUDED_168 = {
    ("2019_2021", "17111"), ("2019_2021", "19683"),
    ("2020_2022", "32631"), ("2020_2022", "34240"), ("2020_2022", "50981"), ("2020_2022", "53151"),
    ("2021_2023", "15713"), ("2021_2023", "17731"), ("2021_2023", "17863"),
    ("2021_2023", "18400"), ("2021_2023", "19711"), ("2021_2023", "30292"),
}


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


def embedding_cms_168(gid2ref, variant):
    cms = []
    files = sorted(glob.glob(f"{PRED_DIR}/*/pred_*.tif"))
    for f in files:
        bracket, gid = bracket_from(f), cell_id_from(f, "pred_" + bracket_from(f))
        if (bracket, gid) in EXCLUDED_168:
            continue
        with rasterio.open(f) as s:
            pred = s.read(VBAND[variant])
        with rasterio.open(gid2ref[gid]) as s:
            rf_arr = s.read(1)
        cms.append(cc.cell_confusion(rf_arr, pred))
    return np.array(cms)


def spec_all_cms_168(gid2ref):
    cms = []
    files = sorted(glob.glob(f"{SPEC_DIR}/*/pred_specall_*.tif"))
    for f in files:
        bracket = bracket_from(f)
        gid = cell_id_from(f, "pred_specall_" + bracket)
        if (bracket, gid) in EXCLUDED_168:
            continue
        with rasterio.open(f) as s:
            pred = s.read(1)
        with rasterio.open(gid2ref[gid]) as s:
            rf_arr = s.read(1)
        cms.append(cc.cell_confusion(rf_arr, pred))
    return np.array(cms)


def fmt_ci(est, lo, hi, d=3):
    return f"{est:.{d}f} ({lo:.{d}f}-{hi:.{d}f})"


def main():
    os.makedirs(OUT, exist_ok=True)
    gid2ref = select_by_truth()
    assert len(gid2ref) == 180

    rows = []
    baseline_rows = []
    for v in ["v2", "v3", "v4", "v5", "v6"]:
        print(f"{v} ...")
        cms = embedding_cms_168(gid2ref, v)
        assert len(cms) == 168, f"{v}: expected 168 cells, got {len(cms)}"
        pt = cc.metrics(cms.sum(0))
        bci = cc.bootstrap_cis(cms, len(cms))
        rows.append(dict(
            source=v,
            OA=round(pt["OA"], 4), **{"OA_95ci": fmt_ci(pt["OA"], *bci["OA"])},
            macro_F1=round(pt["macro_F1"], 4), **{"macro_F1_95ci": fmt_ci(pt["macro_F1"], *bci["macro_F1"])},
            mean_IoU=round(pt["mean_IoU"], 4), **{"mean_IoU_95ci": fmt_ci(pt["mean_IoU"], *bci["mean_IoU"])},
        ))
        baseline_rows.append((v, round(pt["baseline_OA"], 4)))
        print(f"  OA={pt['OA']:.4f} {bci['OA']}  macroF1={pt['macro_F1']:.4f}  meanIoU={pt['mean_IoU']:.4f}")

    print("spec_all ...")
    cms = spec_all_cms_168(gid2ref)
    assert len(cms) == 168, f"spec_all: expected 168 cells, got {len(cms)}"
    pt = cc.metrics(cms.sum(0))
    bci = cc.bootstrap_cis(cms, len(cms))
    rows.append(dict(
        source="spec_all",
        OA=round(pt["OA"], 4), **{"OA_95ci": fmt_ci(pt["OA"], *bci["OA"])},
        macro_F1=round(pt["macro_F1"], 4), **{"macro_F1_95ci": fmt_ci(pt["macro_F1"], *bci["macro_F1"])},
        mean_IoU=round(pt["mean_IoU"], 4), **{"mean_IoU_95ci": fmt_ci(pt["mean_IoU"], *bci["mean_IoU"])},
    ))
    baseline_rows.append(("spec_all", round(pt["baseline_OA"], 4)))
    print(f"  OA={pt['OA']:.4f} {bci['OA']}  macroF1={pt['macro_F1']:.4f}  meanIoU={pt['mean_IoU']:.4f}")

    df = pd.DataFrame(rows)[["source", "OA", "OA_95ci", "macro_F1", "macro_F1_95ci",
                             "mean_IoU", "mean_IoU_95ci"]]
    df = df.rename(columns={"OA_95ci": "OA 95% CI", "macro_F1": "macro-F1",
                            "macro_F1_95ci": "macro-F1 95% CI", "mean_IoU": "mean IoU",
                            "mean_IoU_95ci": "mean IoU 95% CI"})
    path = os.path.join(OUT, "table_s2_5class_ci_168.csv")
    df.to_csv(path, index=False)   # strict CSV only -- no trailing notes, so it renders cleanly on GitHub

    note_path = os.path.join(OUT, "table_s2_5class_ci_168_baseline_note.txt")
    with open(note_path, "w") as fh:
        fh.write("All-Stable baseline OA (majority-class fraction of the reference), "
                 "same 168-cell set, per source:\n")
        for src, b in baseline_rows:
            fh.write(f"{src}: {b}\n")

    print(f"\nwrote {path}")
    print(f"wrote {note_path}")
    print(df.to_string(index=False))
    print("\nbaseline OA per source:", baseline_rows)


if __name__ == "__main__":
    main()
