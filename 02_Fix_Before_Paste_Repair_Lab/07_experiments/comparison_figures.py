"""T15: figure of the intervals of the differences, from results/comparison_intervals.csv.

Two rows with their own x axes, because the two questions have different scales: each package
against the current state (top), and the two packages against each other (bottom). The dashed
line is 0: an interval that crosses it shows no significant difference. Labels are in English
(matplotlib does not lay out right-to-left text well).

Run from this folder:  python3 comparison_figures.py
"""
import csv
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from comparison_run import INTERVALS_PATH
from stage_b_run import RESULTS

FIGURE_PATH = os.path.join(RESULTS, "figures", "comparison_intervals.png")
BLUE, INK, INK_SECONDARY, GRID = "#2a78d6", "#191919", "#555555", "#e6e6e6"
MEASURES = [("net daily profit", "Net daily profit (ILS)", "{:+,.0f} ± {:,.0f}"),
            ("on-time delivery rate", "On-time delivery rate", "{:+.3f} ± {:.3f}"),
            ("blocked minutes", "Blocked minutes per day", "{:+.2f} ± {:.2f}")]


def short_name(name):
    return name.replace(" (final)", "").replace("package ", "")


def load_intervals(path=INTERVALS_PATH):
    with open(path, newline="") as handle:
        return list(csv.DictReader(handle))


def draw_panel(ax, rows, number_format):
    for y, row in enumerate(rows):
        difference, half = float(row["difference"]), float(row["half width"])
        ax.errorbar(difference, y, xerr=half, fmt="o", color=BLUE, markersize=6,
                    elinewidth=2, capsize=5, capthick=2)
        ax.annotate(number_format.format(difference, half), (difference, y), xytext=(0, 9),
                    textcoords="offset points", ha="center", fontsize=8.5, color=INK)
    ax.axvline(0, color=INK_SECONDARY, linewidth=1, linestyle="--")
    values = [float(r[key]) for r in rows for key in ("low", "high")] + [0.0]
    margin = 0.3 * (max(values) - min(values))
    ax.set_xlim(min(values) - margin, max(values) + margin)
    ax.set_ylim(len(rows) - 0.5, -0.7)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([f"{short_name(r['alternative a'])} - {short_name(r['alternative b'])}"
                        for r in rows])
    ax.tick_params(colors=INK_SECONDARY, labelsize=8.5)
    ax.locator_params(axis="x", nbins=4)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)


def main():
    rows = load_intervals()
    groups = [("Package minus current state",
               [r for r in rows if r["alternative b"].startswith("current")]),
              ("ACFG minus ABC", [r for r in rows if not r["alternative b"].startswith("current")])]
    fig, axes = plt.subplots(2, 3, figsize=(11, 4.8), dpi=150, sharey="row",
                             gridspec_kw={"height_ratios": [2, 1.2]})
    for row_index, (group_title, group) in enumerate(groups):
        for column, (measure, label, number_format) in enumerate(MEASURES):
            ax = axes[row_index][column]
            draw_panel(ax, [r for r in group if r["measure"] == measure], number_format)
            if row_index == 0:
                ax.set_title(label, fontsize=10, color=INK)
        axes[row_index][0].set_ylabel(group_title, fontsize=9, color=INK)
    fig.suptitle("Differences between alternatives: Welch intervals, 95% jointly "
                 "(2,886 days each)", fontsize=11, color=INK)
    fig.tight_layout()
    os.makedirs(os.path.dirname(FIGURE_PATH), exist_ok=True)
    fig.savefig(FIGURE_PATH, facecolor="white")
    plt.close(fig)
    return FIGURE_PATH


if __name__ == "__main__":
    print(main())
