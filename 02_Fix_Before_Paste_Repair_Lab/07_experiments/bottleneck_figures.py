"""T11, step 3: tables and figures of the bottleneck analysis, from the saved per-day table.

Reads baseline_days_<seed>_<days>.csv (written by baseline_analysis.py), so the figures
can be rebuilt without rerunning the simulation. Figure labels are in English (matplotlib
does not lay out right-to-left text well); the Hebrew explanations are in the report cells.

Run from this folder:  python3 bottleneck_figures.py [csv_file]
"""
import csv
import os
import statistics
import sys

import matplotlib
import matplotlib.ticker
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from baseline_analysis import (GROUPS, PROFILE_TIMES, RESULTS, offered_load_table,
                               interval)
from enums import FinalStatus

FIGURES = os.path.join(RESULTS, "figures")
DEFAULT_CSV = os.path.join(RESULTS, "baseline_days_5000_20.csv")

# reference palette, light mode, slots in the fixed order (dataviz skill, references/palette.md)
BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
INK, INK_SECONDARY, GRID = "#191919", "#666666", "#e6e6e6"
STATION_LABELS = {"intake": "Intake", "diagnosis": "Diagnosis", "short_repair": "Short repair",
                  "complex_repair": "Complex repair", "quality_check": "Quality check",
                  "packing": "Packing"}


def load_rows(path):
    with open(path) as file:
        return [{k: float(v) for k, v in row.items()} for row in csv.DictReader(file)]


def mean_of(rows, key):
    return statistics.fmean(row[key] for row in rows)


def style_axes(ax):
    ax.set_facecolor("white")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#bbbbbb")
    ax.tick_params(colors=INK_SECONDARY, labelsize=9)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def new_figure(width=7.5, height=4.2):
    fig, ax = plt.subplots(figsize=(width, height), dpi=150)
    fig.patch.set_facecolor("white")
    style_axes(ax)
    return fig, ax


def save(fig, name):
    os.makedirs(FIGURES, exist_ok=True)
    path = os.path.join(FIGURES, name)
    fig.tight_layout()
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    print("saved", os.path.relpath(path, RESULTS))


# ------------------------------------------------------------------ figure 1: queues during the day

def queue_profile(rows, name):
    return [mean_of(rows, f"queue {name} @{t}") for t in PROFILE_TIMES]


def figure_queue_profile(rows):
    shown = (("short_repair", "Short repair", BLUE), ("complex_repair", "Complex repair", ORANGE),
             ("quality_check", "Quality check (limit 6)", AQUA), ("diagnosis", "Diagnosis", YELLOW))
    fig, ax = new_figure()
    for name, label, color in shown:
        profile = queue_profile(rows, name)
        ax.plot(PROFILE_TIMES, profile, color=color, linewidth=2)
        ax.annotate(label, (PROFILE_TIMES[-1], profile[-1]), xytext=(6, 0),
                    textcoords="offset points", color=INK, fontsize=9, va="center")
    ax.axvline(420, color="#999999", linewidth=1, linestyle=":")
    ax.text(418, 1.0, "last arrival (420)", color=INK_SECONDARY, fontsize=8, ha="right", va="bottom")
    ax.set_xlim(0, 480)
    ax.set_xticks(range(0, 481, 60))
    ax.set_xlabel("minute of the day", color=INK_SECONDARY, fontsize=9)
    ax.set_ylabel("devices waiting (mean of the days)", color=INK_SECONDARY, fontsize=9)
    ax.set_title("Queue length during the day, current state", loc="left", color=INK, fontsize=11)
    fig.subplots_adjust(right=0.78)
    save(fig, "fig1_queue_profile.png")


# ------------------------------------------------------------------ figure 2: utilization

def figure_utilization(rows):
    loads = offered_load_table()
    names = list(loads)
    utilization = [mean_of(rows, f"utilization {n}") for n in names]
    fig, ax = new_figure(7.5, 3.6)
    positions = range(len(names))
    ax.barh(positions, utilization, color=BLUE, height=0.55)
    for i, name in enumerate(names):
        mean_rho, peak_rho = loads[name]
        ax.text(utilization[i] + 0.01, i, f"{utilization[i]:.2f}   (offered load rho {mean_rho:.2f}, peak {peak_rho:.2f})",
                va="center", color=INK, fontsize=9)
    ax.set_yticks(list(positions))
    ax.set_yticklabels([STATION_LABELS[n] for n in names], fontsize=9, color=INK)
    ax.invert_yaxis()
    ax.set_xlim(0, 1.55)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_xlabel("utilization (busy minutes / 480 x workers; blocked time counts as busy)",
                  color=INK_SECONDARY, fontsize=9)
    ax.set_title("Utilization by station, current state", loc="left", color=INK, fontsize=11)
    save(fig, "fig2_utilization.png")


# ------------------------------------------------------------------ figure 3: outcome per group

def figure_outcome_by_group(rows):
    groups = ("regular", "urgent", "store")
    parts = (("Delivered on time", [FinalStatus.DELIVERED], BLUE),
             ("Delivered late", [FinalStatus.DELIVERED_LATE], YELLOW),
             ("Not completed", [FinalStatus.NOT_COMPLETED], ORANGE),
             ("Failed or abandoned", [FinalStatus.FAILED, FinalStatus.ABANDONED_AT_INTAKE], "#6a4ce2"))
    fig, ax = new_figure(7.5, 3.4)
    totals = {g: mean_of(rows, f"n {g}") for g in groups}
    for row_index, group in enumerate(groups):
        left = 0.0
        for label, statuses, color in parts:
            share = sum(mean_of(rows, f"{group} {s.name}") for s in statuses) / totals[group]
            ax.barh(row_index, share, left=left, color=color, height=0.55,
                    edgecolor="white", linewidth=2, label=label if row_index == 0 else None)
            if share >= 0.07:
                ax.text(left + share / 2, row_index, f"{share:.0%}", ha="center", va="center",
                        color="white" if color in (BLUE, ORANGE, "#6a4ce2") else INK, fontsize=9)
            left += share
    ax.set_yticks(range(len(groups)))
    ax.set_yticklabels([f"{g.capitalize()}\n({totals[g]:.0f} per day)" for g in groups], fontsize=9, color=INK)
    ax.invert_yaxis()
    ax.set_xlim(0, 1)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_xticklabels(["0%", "25%", "50%", "75%", "100%"])
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=4, frameon=False, fontsize=8.5)
    ax.set_title("What happens to the devices of each customer group", loc="left", color=INK, fontsize=11)
    save(fig, "fig3_outcome_by_group.png")


# ------------------------------------------------------------------ figure 4: money waterfall

def figure_money(rows):
    steps = [("Revenue", mean_of(rows, "revenue")),
             ("Fixed cost", -mean_of(rows, "fixed cost")),
             ("Repair labor", -mean_of(rows, "repair labor")),
             ("Spare parts", -mean_of(rows, "spare parts")),
             ("Packing", -mean_of(rows, "packing")),
             ("Late penalty", -mean_of(rows, "penalty late")),
             ("Not completed\npenalty", -mean_of(rows, "penalty not completed")),
             ("Failed\npenalty", -mean_of(rows, "penalty failed"))]
    fig, ax = new_figure(9.0, 4.4)
    running = 0.0
    for i, (label, value) in enumerate(steps):
        bottom = running if value >= 0 else running + value
        ax.bar(i, abs(value), bottom=bottom, color=BLUE if value >= 0 else ORANGE, width=0.6)
        ax.text(i, max(running, running + value) + 250, f"{value:+,.0f}", ha="center", fontsize=8.5, color=INK)
        running += value
    ax.bar(len(steps), abs(running), bottom=min(0, running), color="#444444", width=0.6)
    ax.text(len(steps), max(0, running) + 250, f"{running:+,.0f}", ha="center", fontsize=8.5, color=INK)
    ax.axhline(0, color="#999999", linewidth=1)
    ax.set_ylim(-1700, 14800)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.set_xticks(range(len(steps) + 1))
    ax.set_xticklabels([s[0].replace(" ", "\n", 1) if "\n" not in s[0] and " " in s[0] else s[0] for s in steps] + ["Net\nprofit"], fontsize=8, color=INK)
    ax.set_ylabel("ILS per day (mean of the days)", color=INK_SECONDARY, fontsize=9)
    ax.set_title("From revenue to net daily profit, current state", loc="left", color=INK, fontsize=11)
    save(fig, "fig4_money_waterfall.png")


# ------------------------------------------------------------------ figure 5: blocking

def figure_blocking(rows):
    technician_minutes = 2 * 480
    routes = (("Short repair", "SHORT"), ("Complex repair", "COMPLEX"))
    fig, ax = new_figure(6.0, 3.0)
    for i, (label, key) in enumerate(routes):
        blocked = mean_of(rows, f"blocked minutes {key}")
        ax.bar(i, blocked, color=BLUE, width=0.5)
        ax.text(i, blocked + 3, f"{blocked:.0f} min\n({blocked / technician_minutes:.1%} of the\n{technician_minutes} technician-minutes)",
                ha="center", fontsize=8.5, color=INK)
    ax.set_xticks([0, 1])
    ax.set_xticklabels([r[0] for r in routes], fontsize=9, color=INK)
    ax.set_ylim(0, 140)
    ax.set_ylabel("blocked minutes per day", color=INK_SECONDARY, fontsize=9)
    ax.set_title("Technician time blocked by a full quality queue", loc="left", color=INK, fontsize=11)
    save(fig, "fig5_blocking.png")


# ------------------------------------------------------------------ numbers for the tables

def print_tables(rows):
    n = len(rows)
    print(f"\nQueue length (mean of {n} days) at chosen minutes, and share of grid points at the limit")
    print(f"  {'queue':16s}" + "".join(f"{'@' + str(t):>7s}" for t in (60, 120, 180, 300, 420, 480))
          + f"{'peak':>8s}{'at min':>8s}")
    for name in ("intake", "diagnosis", "short_repair", "complex_repair", "quality_check",
                 "packing", "shipment"):
        profile = queue_profile(rows, name)
        at = lambda t: profile[PROFILE_TIMES.index(t)]
        peak = max(profile)
        print(f"  {name:16s}" + "".join(f"{at(t):7.2f}" for t in (60, 120, 180, 300, 420, 480))
              + f"{peak:8.2f}{PROFILE_TIMES[profile.index(peak)]:8d}")
    limit_hits = [statistics.fmean(row[f"queue quality_check @{t}"] >= 6 for t in PROFILE_TIMES)
                  for row in rows]
    print(f"  quality queue at its limit (6): {statistics.fmean(limit_hits):.0%} of the grid points "
          f"(30-minute grid; blocking exists only then)")
    blocked_by_day = [row["blocked minutes"] for row in rows]
    print(f"  blocked minutes per day: min {min(blocked_by_day):.0f}, max {max(blocked_by_day):.0f}")
    print("\nNot completed per group (mean per day) and penalty bill")
    for g in GROUPS:
        print(f"  {g:8s} not completed {mean_of(rows, f'{g} NOT_COMPLETED'):6.2f} of {mean_of(rows, f'n {g}'):6.2f}")
    mean, delta = interval([r["penalty not completed"] for r in rows], 3)
    print(f"  penalty not completed {mean:.0f} +- {delta:.0f} ILS per day (alpha_i = 0.05/3)")


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_CSV
    rows = load_rows(path)
    print(f"{len(rows)} days from {os.path.basename(path)}")
    figure_queue_profile(rows)
    figure_utilization(rows)
    figure_outcome_by_group(rows)
    figure_money(rows)
    figure_blocking(rows)
    print_tables(rows)


if __name__ == "__main__":
    main()
