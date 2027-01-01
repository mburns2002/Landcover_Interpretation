#!/usr/bin/env python3
"""RSE Fig. 3: embedding feature configurations (v2-v6) -- journal version.

Does not edit scripts/build_embedding_configs_figure.py and does not touch its
existing thesis output (manuscript_formatting/figures/figure_embedding_configs/*).
Redirects that module's OUT global to a scratch directory before calling its own,
unmodified main() -- then copies the result to paper_exports/figures/fig3.pdf and
fig3.png.

This figure already has no overall title or caption text (ax.axis("off"), pure
schematic boxes/arrows/labels; the "Source embedding fields" / "Derived
operations..." / "Feature configurations..." zone headers are diagram content,
kept) and no gridlines are possible (axis off). The only change from the existing
output is font embedding (pdf.fonttype=42) and the copy to the new
filename/location.

Usage:
    python scripts/journal_fig3.py
"""

import os
import shutil
import sys
import tempfile

import matplotlib
matplotlib.rcParams["pdf.fonttype"] = 42
matplotlib.rcParams["ps.fonttype"] = 42

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_embedding_configs_figure as becf

OUT = "paper_exports/figures"


def main():
    os.makedirs(OUT, exist_ok=True)
    scratch = tempfile.mkdtemp(prefix="fig3_")
    becf.OUT = scratch

    becf.main()

    shutil.copyfile(os.path.join(scratch, "figure_2_3_embedding_configs.pdf"), os.path.join(OUT, "fig3.pdf"))
    shutil.copyfile(os.path.join(scratch, "figure_2_3_embedding_configs.png"), os.path.join(OUT, "fig3.png"))
    shutil.rmtree(scratch)

    print(f"wrote {OUT}/fig3.pdf and {OUT}/fig3.png")
    print("manuscript_formatting/figures/figure_embedding_configs/ untouched (redirected to scratch, deleted)")


if __name__ == "__main__":
    main()
