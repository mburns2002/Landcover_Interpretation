#!/usr/bin/env python3
"""Produce a vector-PDF duplicate of the existing v4-only forest plot
(reports/model_vs_interpreter_5class/forest_5class_v4.png), title and caption
intact, unchanged. Does not touch forest_5class_v4.png itself or any other
existing file -- reuses model_class_ci_5class.forest_overlay() with the exact
same already-computed data (reports/model_vs_interpreter_5class/model_per_class_ci_5class.csv
and reports/interpreter_agreement/per_class_agreement_ci_5class.csv), no recomputation.

Usage:
    python scripts/journal_fig6_v4_pdf_copy.py
"""

import os
import sys

import matplotlib
matplotlib.rcParams["pdf.fonttype"] = 42
matplotlib.rcParams["ps.fonttype"] = 42
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import model_class_ci_5class as mc

OUT = "paper_exports/figures"
MODEL_CSV = "reports/model_vs_interpreter_5class/model_per_class_ci_5class.csv"
INTERP_CSV = "reports/interpreter_agreement/per_class_agreement_ci_5class.csv"


def main():
    os.makedirs(OUT, exist_ok=True)
    model_all = pd.read_csv(MODEL_CSV)
    model_df = model_all[model_all.source == "v4"].drop(columns=["source"])
    interp_df = pd.read_csv(INTERP_CSV)
    n_cells = int(model_df.set_index("code").loc[1, "n_cells"])   # Stable row's n (180)

    path = os.path.join(OUT, "fig6_v4_180.pdf")
    mc.forest_overlay(model_df, interp_df, "v4", mc.SRC_COLOR["v4"], n_cells, path)
    print(f"wrote {path} (n_cells={n_cells}, title/caption unchanged)")


if __name__ == "__main__":
    main()
