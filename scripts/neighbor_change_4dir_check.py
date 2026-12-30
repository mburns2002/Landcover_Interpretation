#!/usr/bin/env python3
"""Reproducibility check: horizontal-only vs vertical-only vs combined (4-neighbor)
neighbor-change, on the exact same inputs and masking as model_speckle.py.

This is a read-only check script. It does not modify model_speckle.py or any
existing report; it reuses that script's MODEL_DIR / tiles_for() (same tiles,
same per-tile independence, i.e. no cross-tile joins) and extends its masking
rule -- a pair counts only if BOTH pixels are valid (class code > 0) -- to the
vertical direction as well.

Horizontal-only here is expected to reproduce reports/model_comparison/model_speckle.csv
(the "earlier snapshot" values quoted in the thesis: v2 0.074, v3 0.077, v4 0.135,
v5 0.091, v6 0.781) exactly, since it is the same computation.

Vertical pairs are counted once each via a 1-row-overlap read per block (so a block
of h "own" rows reads h+1 rows when another block follows, and computes h vertical
pairs from rows 0..h-1 vs 1..h of that window -- no double count and no pair missed
at block boundaries).

Combined (4-neighbor) = horizontal pairs + vertical pairs pooled together (same
pooling style as the original: one global fraction per version, not a per-cell
average).

Output: reports/neighbor_change_check/neighbor_change_4dir.csv (new file/dir; does
not touch reports/model_comparison/ or reports/model_comparison_current/).

Usage:
    python scripts/neighbor_change_4dir_check.py
"""

import os

import numpy as np
import pandas as pd
import rasterio
from rasterio.windows import Window

from model_speckle import MODEL_DIR, DEFAULT_VERSIONS, tiles_for

OUT = "reports/neighbor_change_check"


def four_dir_neighbor_change(version, block=2048):
    """Stream every tile (same tiles as full_neighbor_change) in row blocks,
    accumulating horizontal and vertical valid-pair / differing-pair counts
    separately, pooled per version over all tiles."""
    h_diff = h_valid = 0
    v_diff = v_valid = 0
    for t in tiles_for(version):
        with rasterio.open(t) as s:
            W, H = s.width, s.height
            for r0 in range(0, H, block):
                h = min(block, H - r0)
                # read h rows for horizontal pairs, plus 1 extra row (if available)
                # for vertical pairs, so each vertical pair is counted exactly once
                hv = min(block + 1, H - r0)
                a = s.read(1, window=Window(0, r0, W, hv))

                # horizontal pairs: only the block's own h rows
                a_own = a[:h]
                left, right = a_own[:, :-1], a_own[:, 1:]
                both_h = (left > 0) & (right > 0)
                h_valid += int(both_h.sum())
                h_diff += int((both_h & (left != right)).sum())

                # vertical pairs: the full hv-row window gives hv-1 pairs
                # (rows r0..r0+hv-2 vs r0+1..r0+hv-1); at the final block hv == h
                # (no row below the image's last row), giving h-1 pairs, correct.
                top, bottom = a[:-1], a[1:]
                both_v = (top > 0) & (bottom > 0)
                v_valid += int(both_v.sum())
                v_diff += int((both_v & (top != bottom)).sum())

    return dict(
        version=version,
        horizontal_only=round(h_diff / h_valid, 4) if h_valid else float("nan"),
        vertical_only=round(v_diff / v_valid, 4) if v_valid else float("nan"),
        combined_4nbr=round((h_diff + v_diff) / (h_valid + v_valid), 4) if (h_valid + v_valid) else float("nan"),
        h_valid_pairs=h_valid, h_diff_pairs=h_diff,
        v_valid_pairs=v_valid, v_diff_pairs=v_diff,
    )


def main():
    os.makedirs(OUT, exist_ok=True)
    rows = []
    for v in DEFAULT_VERSIONS:
        print(f"  {v} ...", flush=True)
        r = four_dir_neighbor_change(v)
        r["diff_horiz_minus_combined"] = round(r["horizontal_only"] - r["combined_4nbr"], 4)
        rows.append(r)
        print(f"    horizontal_only={r['horizontal_only']:.4f}  vertical_only={r['vertical_only']:.4f}  "
              f"combined_4nbr={r['combined_4nbr']:.4f}")

    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(OUT, "neighbor_change_4dir.csv"), index=False)

    rank_h = list(df.sort_values("horizontal_only").version)
    rank_c = list(df.sort_values("combined_4nbr").version)
    print("\nranking (low -> high speckle), horizontal-only:", rank_h)
    print("ranking (low -> high speckle), combined 4-neighbor:", rank_c)
    print("ranking unchanged:", rank_h == rank_c)

    with open(os.path.join(OUT, "reference.txt"), "w") as fh:
        fh.write("inputs: same tiles as scripts/model_speckle.py full_neighbor_change() "
                 f"({MODEL_DIR}), same per-tile independence (no cross-tile joins), "
                 "same both>0 validity mask applied in both directions.\n")
        fh.write(f"horizontal-only ranking (low to high speckle): {rank_h}\n")
        fh.write(f"combined 4-neighbor ranking (low to high speckle): {rank_c}\n")
        fh.write(f"ranking unchanged: {rank_h == rank_c}\n")

    print(f"\nwrote {OUT}/neighbor_change_4dir.csv and {OUT}/reference.txt")


if __name__ == "__main__":
    main()
