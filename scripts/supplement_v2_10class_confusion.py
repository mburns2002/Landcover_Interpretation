#!/usr/bin/env python3
"""RSE supplement item 1(a): v2's full ten-class confusion matrix on the common 168-cell
set, plus a direct check of the Fig. S2 commission claim (stable reference pixels
predicted as Beaver / Insect-Disease, versus correctly identified Beaver / Insect-Disease
pixels).

Reuses the exact matrix-building code from scripts/cellset_check_10class.py (same
crosswalk, same 168-cell exclusion list, same pixel-aligned read). Read-only check
script; writes only manuscript_formatting/supplement/v2_10class_confusion_168.csv.

Usage:
    python scripts/supplement_v2_10class_confusion.py
"""

import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cellset_check_10class as c10

OUT = "manuscript_formatting/supplement"
STABLE = [3, 4, 5, 6, 7, 8]      # Forest, Urban, Water, Agriculture, Grass/Shrub, Wetland
CHANGE = [1, 2, 9, 10]           # Harvest, Development, Beaver, Insect/Disease


def main():
    os.makedirs(OUT, exist_ok=True)
    gid2ref = c10.select_by_truth()
    assert len(gid2ref) == 180

    M, n = c10.build_matrix(gid2ref, "v2", exclude=c10.EXCLUDED_168)
    assert n == 168, f"expected 168 cells, got {n}"

    names = c10.NAMES
    df = pd.DataFrame(M, index=[names[i] for i in range(1, 11)],
                      columns=[names[i] for i in range(1, 11)])
    df.index.name = "reference \\ predicted"
    path = os.path.join(OUT, "v2_10class_confusion_168.csv")
    df.to_csv(path)

    stable_as_beaver = int(M[[s - 1 for s in STABLE], 9 - 1].sum())        # rows=stable, col=Beaver
    stable_as_insect = int(M[[s - 1 for s in STABLE], 10 - 1].sum())       # rows=stable, col=Insect/Disease
    beaver_correct = int(M[9 - 1, 9 - 1])
    insect_correct = int(M[10 - 1, 10 - 1])
    change_diag_all = int(sum(M[c - 1, c - 1] for c in CHANGE))
    change_diag_beaver_insect = beaver_correct + insect_correct

    print(f"v2, 168 cells, total valid pixels = {int(M.sum()):,}")
    print(f"stable reference predicted as Beaver:          {stable_as_beaver:,}")
    print(f"stable reference predicted as Insect/Disease:  {stable_as_insect:,}")
    print(f"correctly identified Beaver pixels (diagonal): {beaver_correct:,}")
    print(f"correctly identified Insect/Disease pixels:    {insect_correct:,}")
    print(f"correct Beaver + Insect/Disease pixels:        {change_diag_beaver_insect:,}")
    print(f"correct pixels, all four change classes:       {change_diag_all:,}")

    with open(os.path.join(OUT, "v2_10class_confusion_168_check.txt"), "w") as fh:
        fh.write(f"v2, common 168-cell set, total valid pixels = {int(M.sum())}\n\n")
        fh.write("Fig. S2 commission claim check:\n")
        fh.write(f"  stable reference pixels predicted as Beaver:         {stable_as_beaver}\n")
        fh.write(f"  stable reference pixels predicted as Insect/Disease: {stable_as_insect}\n")
        fh.write(f"  correctly identified Beaver pixels (diagonal):       {beaver_correct}\n")
        fh.write(f"  correctly identified Insect/Disease pixels:         {insect_correct}\n")
        fh.write(f"  correct Beaver + Insect/Disease pixels:              {change_diag_beaver_insect}\n")
        fh.write(f"  correct pixels, all four change classes (Harvest, Development, Beaver, "
                 f"Insect/Disease): {change_diag_all}\n")

    print(f"\nwrote {path}")
    print(f"wrote {OUT}/v2_10class_confusion_168_check.txt")


if __name__ == "__main__":
    main()
