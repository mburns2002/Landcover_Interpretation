#!/usr/bin/env python3
"""RSE Fig. S2: five-class confusion matrices, v2 and spec_all, 168 cells -- journal version.

Does not edit scripts/supplement_5class_confusion_figure.py. Reuses its draw_panel()
(same Rectangle-based vector rendering, PA/UA margins, OA corner, colors) and its
M_v2/M_spec matrix-building code verbatim (same 168-cell set, same collapse) -- the
only change is the panel title text: each two-line descriptive title becomes just
"v2" / "spec_all". Everything else (matrices, margins, layout, colors) is unchanged.

Read-only with respect to all existing scripts/outputs; writes only
paper_exports/figures/figS2.pdf and figS2.png.

Usage:
    python scripts/journal_figS2.py
"""

import glob
import os
import sys

import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams["pdf.fonttype"] = 42
matplotlib.rcParams["ps.fonttype"] = 42
import matplotlib.pyplot as plt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import supplement_5class_confusion_figure as s2

OUT = "paper_exports/figures"


def main():
    os.makedirs(OUT, exist_ok=True)
    gid2ref = s2.c5.select_by_truth()
    assert len(gid2ref) == 180

    files = sorted(glob.glob(f"{s2.c5.PRED_DIR}/*/pred_*.tif"))
    gid2cell = [(os.path.basename(os.path.dirname(f)), s2.c5.cell_id_from(f)) for f in files]
    gid2cell = [(b, g) for b, g in gid2cell if (b, g) not in s2.c5.EXCLUDED_168]
    assert len(gid2cell) == 168, f"expected 168, got {len(gid2cell)}"

    M_v2, n_v2 = s2.c5.build_matrix(gid2ref, "v2", exclude=s2.c5.EXCLUDED_168)
    assert n_v2 == 168
    M_spec = s2.spec_all_matrix_168(gid2ref, gid2cell)

    fig, axes = plt.subplots(1, 2, figsize=(11.5, 6.0))      # unchanged figure size
    s2.draw_panel(axes[0], M_v2, "v2")                        # panel title: just "v2"
    s2.draw_panel(axes[1], M_spec, "spec_all")                # panel title: just "spec_all"
    fig.tight_layout()

    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(OUT, f"figS2.{ext}"), bbox_inches="tight",
                    dpi=(300 if ext == "png" else None))
    plt.close(fig)
    print(f"wrote {OUT}/figS2.pdf and {OUT}/figS2.png")


if __name__ == "__main__":
    main()
