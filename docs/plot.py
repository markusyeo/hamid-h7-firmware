# /// script
# dependencies = ["matplotlib"]
# ///
"""Redraw docs/hold.png from data/. Run: uv run docs/plot.py"""

import csv
from pathlib import Path

import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
RUNS = [("Original", "original-70c-warm", "#f47230"), ("Patched", "patched-70c-cold", "#257de0")]

plt.rcParams.update({"font.family": "sans-serif", "font.size": 10, "text.color": INK})
figure, axes = plt.subplots(1, 2, figsize=(9, 3.4), dpi=200)
for axis, column, title in (
    (axes[0], "bt_c", "Bean temperature (°C)"),
    (axes[1], "heater", "Heater (0 to 100)"),
):
    for name, file, color in RUNS:
        with (ROOT / "data" / f"{file}.csv").open() as source:
            rows = [r for r in csv.DictReader(source) if float(r["elapsed_s"]) >= 180]
        x = [float(r["elapsed_s"]) - 180 for r in rows]
        y = [float(r[column]) for r in rows]
        axis.plot(x, y, color=color, linewidth=2, label=name, solid_capstyle="round")
    axis.set_title(title, loc="left", fontsize=11, color=INK)
    axis.set_xlabel("Seconds into the last minute of the hold", color=MUTED)
    axis.set_xlim(0, 60)
    axis.grid(axis="y", color=GRID, linewidth=0.8)
    axis.tick_params(colors=MUTED, length=0)
    axis.spines[:].set_visible(False)
axes[0].set_ylim(69.5, 71.5)
axes[1].set_ylim(50, 65)
handles, labels = axes[0].get_legend_handles_labels()
figure.legend(handles, labels, loc="upper right", ncols=2, frameon=False)
figure.tight_layout(rect=(0, 0, 1, 0.93))
figure.savefig(ROOT / "docs" / "hold.png", facecolor="white")
