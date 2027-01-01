#!/usr/bin/env python3
"""RSE Fig. 2: study workflow diagram -- journal version (v2: two label fixes).

Does not edit scripts/build_workflow_figure.py and does not touch its existing
thesis output. Reuses its own, unmodified main() (same data, same boxes/arrows/
positions) by temporarily redirecting its OUT global to a scratch directory, same
as before. The only difference from a plain re-run: two specific ax.text() calls
are intercepted via a temporary monkeypatch of matplotlib.axes.Axes.text (restored
immediately after, nothing permanent) --

  - "validation; design in Ch. 3" -> "validation only"
  - "5 embedding configurations": shifted off the vertical arrow at x=3.42 (was
    drawn directly on top of it) by +1.3 in x, so the arrow is no longer occluded.

Every other box, arrow, label, and position is untouched -- the patch only fires
on an exact string match for those two calls.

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
import matplotlib.axes

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_workflow_figure as bwf

OUT = "paper_exports/figures"

_orig_text = matplotlib.axes.Axes.text


def _patched_text(self, x, y, s, *args, **kwargs):
    if s == "validation; design in Ch. 3":
        s = "validation only"
    elif s == "5 embedding configurations":
        x = x + 1.3
    return _orig_text(self, x, y, s, *args, **kwargs)


def main():
    os.makedirs(OUT, exist_ok=True)
    scratch = tempfile.mkdtemp(prefix="fig2_")
    bwf.OUT = scratch

    matplotlib.axes.Axes.text = _patched_text
    try:
        bwf.main()
    finally:
        matplotlib.axes.Axes.text = _orig_text   # always restore, even on error

    shutil.copyfile(os.path.join(scratch, "figure_2_2_workflow.pdf"), os.path.join(OUT, "fig2.pdf"))
    shutil.copyfile(os.path.join(scratch, "figure_2_2_workflow.png"), os.path.join(OUT, "fig2.png"))
    shutil.rmtree(scratch)

    print(f"wrote {OUT}/fig2.pdf and {OUT}/fig2.png")
    print("manuscript_formatting/figures/figure_2_2_workflow/ untouched (redirected to scratch, deleted)")


if __name__ == "__main__":
    main()
