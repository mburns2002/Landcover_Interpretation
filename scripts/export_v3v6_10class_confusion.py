#!/usr/bin/env python3
"""Export the ten-class confusion matrices for v3, v4, v5, v6, pooled over the
common 168-cell set, in exactly the same format as v2_10class_confusion_168.csv
(same class order, rows = reference, columns = prediction, pixel counts, same
crosswalk/exclusions). Reuses scripts/cellset_check_10class.py's build_matrix()
and NAMES unchanged -- no new computation logic, same 168-cell exclusion list.

Read-only check script; writes only
paper_exports/tables/v3_10class_confusion_168.csv ... v6_10class_confusion_168.csv.

Usage:
    python scripts/export_v3v6_10class_confusion.py
"""

import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cellset_check_10class as c10

# v2_10class_confusion_168.csv already lives in both of these; mirror that duplication
OUT_DIRS = ["manuscript_formatting/supplement", "paper_exports/tables"]


def main():
    for d in OUT_DIRS:
        os.makedirs(d, exist_ok=True)
    gid2ref = c10.select_by_truth()
    assert len(gid2ref) == 180

    names = c10.NAMES
    for v in ["v3", "v4", "v5", "v6"]:
        M, n = c10.build_matrix(gid2ref, v, exclude=c10.EXCLUDED_168)
        assert n == 168, f"{v}: expected 168 cells, got {n}"
        df = pd.DataFrame(M, index=[names[i] for i in range(1, 11)],
                          columns=[names[i] for i in range(1, 11)])
        df.index.name = "reference \\ predicted"
        for d in OUT_DIRS:
            path = os.path.join(d, f"{v}_10class_confusion_168.csv")
            df.to_csv(path)
            print(f"wrote {path}  (total valid pixels = {int(M.sum()):,})")


if __name__ == "__main__":
    main()
