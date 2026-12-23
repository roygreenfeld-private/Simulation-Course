"""T15: the comparison runs. Intervals of the differences between every pair of alternatives.

Stage B (stage_b_run.py) fixed N = 2,886 days per alternative and saved the measures of every
day. This file runs the SAME days again (same final seeds), checks that they are identical to the
saved ones, and compares every pair with Experiment.compare_with: Welch intervals for the
difference of independent runs (PD-04, PD-39), alpha / (K * C) with K = 3 measures and C = 3
pairs, so that all 9 intervals hold together with probability at least 0.95.

Why run again instead of reading the CSV: the Experiment objects keep the full Statistics of every
day, which the analysis of who is hurt (T16) needs, and the check proves that the saved results
can be reproduced from the code.

Run from this folder:  python3 comparison_run.py
Writes results/comparison_intervals.csv and prints the report saved as
results/comparison_output.txt.
"""
import csv
import itertools
import math
import os

import experiment as ex
import run_planner as rp
import stage_b_run as sb

INTERVALS_PATH = os.path.join(sb.RESULTS, "comparison_intervals.csv")
COLUMNS = ("alternative a", "alternative b", "measure", "mean a", "mean b", "difference",
           "half width", "low", "high", "contains zero", "better")


def saved_days_path(alternative_index):
    return os.path.join(sb.RESULTS, f"stage_b_days_{alternative_index}.csv")


def read_saved_days(path):
    """[{"seed": int, measure: float, ...}] of one saved alternative."""
    with open(path, newline="") as handle:
        return [{key: int(value) if key == "seed" else float(value) for key, value in row.items()}
                for row in csv.DictReader(handle)]


def run_final_experiments(days):
    """The alternatives of stage B, each with its first `days` final days."""
    experiments = []
    for j, letters in sb.alternatives():
        experiment = ex.make_experiment(letters, j, "final")
        experiment.add_replications(days)
        experiments.append(experiment)
    return experiments


def check_against_saved(experiment, path):
    """RuntimeError unless the days of the experiment are exactly the saved days."""
    saved = read_saved_days(path)
    if len(saved) != experiment.replication_count:
        raise RuntimeError(f"{path}: {len(saved)} saved days, {experiment.replication_count} run")
    for i, (row, stored) in enumerate(zip(experiment.daily_rows, saved)):
        seed = experiment.base_random_seed + i
        same = stored["seed"] == seed and all(
            math.isclose(row[m], stored[m], rel_tol=1e-9, abs_tol=1e-9) for m in ex.METRIC_NAMES)
        if not same:
            raise RuntimeError(f"{path}: day of seed {seed} differs from the saved day {stored}")


def compare_all_pairs(experiments):
    """One row per pair and measure. A difference is (later alternative) - (earlier one), so
    against the current state a positive difference in profit means that the package earns more.
    C is the number of all pairs (A-45), taken from the number of alternatives."""
    number_of_comparisons = sb.number_of_comparisons(len(experiments))
    rows = []
    for earlier, later in itertools.combinations(experiments, 2):
        result = later.compare_with(earlier, number_of_comparisons)
        for measure, interval in result.items():
            rows.append({"alternative a": later.experiment_name,
                         "alternative b": earlier.experiment_name,
                         "measure": measure,
                         "mean a": later.mean_of(measure),
                         "mean b": earlier.mean_of(measure),
                         "difference": interval["difference"],
                         "half width": interval["half_width"],
                         "low": interval["low"],
                         "high": interval["high"],
                         "contains zero": interval["contains_zero"],
                         "better": interval["better"]})
    return rows


def report_lines(rows, number_of_alternatives):
    c = sb.number_of_comparisons(number_of_alternatives)
    k = len(ex.METRIC_NAMES)
    lines = [f"J = {number_of_alternatives}, C = {c}, K = {k}, "
             f"alpha_i = alpha/(K*C) = {rp.comparison_alpha(rp.ALPHA, k, c):.6f}"]
    for row in rows:
        verdict = "no significant difference" if row["contains zero"] else f"better: {row['better']}"
        lines.append(f"{row['alternative a']} - {row['alternative b']} | {row['measure']}: "
                     f"{row['difference']:.3f} +- {row['half width']:.3f} "
                     f"[{row['low']:.3f}, {row['high']:.3f}] -> {verdict}")
    return lines


def save_intervals(rows, path=INTERVALS_PATH):
    with open(path, "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)          # better = None is written as an empty field


def main():
    days = len(read_saved_days(saved_days_path(0)))
    experiments = run_final_experiments(days)
    for j, experiment in enumerate(experiments):
        check_against_saved(experiment, saved_days_path(j))
    print(f"{days} days per alternative, identical to the saved days of stage B")
    rows = compare_all_pairs(experiments)
    print("\n".join(report_lines(rows, len(experiments))))
    save_intervals(rows)
    return experiments, rows


if __name__ == "__main__":
    main()
