#!/usr/bin/env python3
"""RSE Fig. 2: study workflow diagram -- journal version.

Does not edit scripts/build_workflow_figure.py and does not touch its existing
thesis output (manuscript_formatting/figures/figure_2_2_workflow/*). Redirects
that module's OUT global to a scratch directory before calling its own,
unmodified main() -- then copies the result to paper_exports/figures/fig2.pdf
and fig2.png.

This figure already has no overall title or caption text (ax.axis("off"), pure
schematic boxes/arrows; the "1 Reference inputs" / "2 Feature construction" /
etc. band headers are diagram content, kept, same as panel titles) and no
gridlines are possible (axis off). The only change from the existing output is
font embedding (pdf.fonttype=42) and the copy to the new filename/location.

Usage:
    python scripts/journal_fig2.py
"""

import os
import shutil
import sys
import tempfile

import matplotlib
matplotlib.rcParams["pdf.fonttype"] = 42
matplotlib.rcParams["ps.fonttype"] = 42

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_workflow_figure as bwf

OUT = "paper_exports/figures"


def main():
    os.makedirs(OUT, exist_ok=True)
    scratch = tempfile.mkdtemp(prefix="fig2_")
    bwf.OUT = scratch

    bwf.main()

    shutil.copyfile(os.path.join(scratch, "figure_2_2_workflow.pdf"), os.path.join(OUT, "fig2.pdf"))
    shutil.copyfile(os.path.join(scratch, "figure_2_2_workflow.png"), os.path.join(OUT, "fig2.png"))
    shutil.rmtree(scratch)

    print(f"wrote {OUT}/fig2.pdf and {OUT}/fig2.png")
    print("manuscript_formatting/figures/figure_2_2_workflow/ untouched (redirected to scratch, deleted)")


if __name__ == "__main__":
    main()
