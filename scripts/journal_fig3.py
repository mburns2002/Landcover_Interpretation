#!/usr/bin/env python3
"""RSE Fig. 3: embedding feature configurations (v2-v6) -- journal version (v2:
legibility fix for "delta" text on hatched boxes).

Does not edit scripts/build_embedding_configs_figure.py and does not touch its
existing thesis output. Reuses its own, unmodified main() by temporarily
redirecting its OUT global to a scratch directory, same as before. The only
difference from a plain re-run: every ax.text() call whose string is exactly
"delta" (the zone-B operation definition box, and the v2/v4 config-row blocks
that also show "delta") gets a white background box behind it via a temporary
monkeypatch of matplotlib.axes.Axes.text (restored immediately after), since
bold black text directly on the orange/hatched change-color fill is hard to
read where the hatch lines cross the glyphs. "dot" and all other labels are
untouched -- the patch only fires on an exact "delta" string match.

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
import matplotlib.axes

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_embedding_configs_figure as becf

OUT = "paper_exports/figures"

_orig_text = matplotlib.axes.Axes.text


def _patched_text(self, x, y, s, *args, **kwargs):
    if s == "delta" and "bbox" not in kwargs:
        kwargs["bbox"] = dict(boxstyle="round,pad=0.15", facecolor="white",
                              edgecolor="none", alpha=0.85)
    return _orig_text(self, x, y, s, *args, **kwargs)


def main():
    os.makedirs(OUT, exist_ok=True)
    scratch = tempfile.mkdtemp(prefix="fig3_")
    becf.OUT = scratch

    matplotlib.axes.Axes.text = _patched_text
    try:
        becf.main()
    finally:
        matplotlib.axes.Axes.text = _orig_text

    shutil.copyfile(os.path.join(scratch, "figure_2_3_embedding_configs.pdf"), os.path.join(OUT, "fig3.pdf"))
    shutil.copyfile(os.path.join(scratch, "figure_2_3_embedding_configs.png"), os.path.join(OUT, "fig3.png"))
    shutil.rmtree(scratch)

    print(f"wrote {OUT}/fig3.pdf and {OUT}/fig3.png")
    print("manuscript_formatting/figures/figure_embedding_configs/ untouched (redirected to scratch, deleted)")


if __name__ == "__main__":
    main()
