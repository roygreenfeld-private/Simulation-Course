"""T14, stage B: how many days for each alternative, then the final runs (J = 3, C = 3).

Alternatives (T12, PD-41): 0 = current state, 1 = package ABC, 2 = package ACFG.
Steps (EXPERIMENT_DESIGN.md, section 2):
  1. pilot: n0 = 20 days per alternative (seeds pilot_first_seed(j));
  2. plan, level 1: N for the mean of each alternative (alpha / K), targets of PD-38 and PD-42;
  3. plan, level 2: N for every pair (alpha / (K * C), C = J(J-1)/2 = 3), absolute targets of PD-38;
  4. N final = the largest of all of them, the same for every alternative (A-43);
  5. run N fresh days per alternative (seeds final_first_seed(j), A-41, A-44);
  6. check both levels again on the real days; if one fails, run the same extra batch for ALL
     alternatives (A-43) and check again (videos 50-52).

Run from this folder:  python3 stage_b_run.py
Writes results/stage_b_days_<alternative>.csv and prints the report that is saved as
results/stage_b_output.txt.
"""
import csv
import itertools
import os

import experiment as ex
import packages
import run_planner as rp

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.join(HERE, "results")
MEASURES = ex.METRIC_NAMES
MAX_ROUNDS = 5                      # the loop of step 6 never needs more than one or two


def alternatives():
    """[(index, letters)]: the current state and the chosen packages (T12)."""
    return [(0, None)] + [(j, letters) for j, letters in enumerate(packages.CHOSEN_PACKAGES, 1)]


def number_of_comparisons(number_of_alternatives):
    """C = J(J-1)/2: every pair (PD-38, A-45)."""
    return number_of_alternatives * (number_of_alternatives - 1) // 2


def plan_from_pilots(pilots):
    """Steps 2-4. Returns (level-1 tables, level-2 tables by pair, N final)."""
    c = number_of_comparisons(len(pilots))
    level1 = {p.experiment_name: p.compute_required_replications() for p in pilots}
    level2 = {}
    for a, b in itertools.combinations(pilots, 2):
        level2[(a.experiment_name, b.experiment_name)] = a.plan_comparison_with(b, c)
    n_final = max([n for _, n in level1.values()] + [n for _, n in level2.values()])
    return level1, level2, n_final


def check_precision(finals):
    """Step 6, on the real days. Returns (report lines, extra days still needed per alternative)."""
    c = number_of_comparisons(len(finals))
    lines, extra = [], 0
    alpha_mean = rp.planning_alpha(rp.ALPHA, len(MEASURES))
    alpha_difference = rp.comparison_alpha(rp.ALPHA, len(MEASURES), c)
    lines.append(f"level 1, mean of each alternative (alpha/K = {alpha_mean:.5f}):")
    for exp in finals:
        n = exp.replication_count
        for measure, target in exp.precision_targets().items():
            values = exp.values_of(measure)
            mean, delta = sum(values) / n, rp.mean_half_width(values, alpha_mean)
            ok = rp.precision_met(mean, delta, target)
            need = rp.next_batch_size(n, mean, delta, target)
            extra = max(extra, need)
            lines.append(f"  {exp.experiment_name:24s} {measure:22s} mean={mean:10.3f} "
                         f"delta={delta:8.3f} target={target} met={ok} extra={need}")
    lines.append(f"level 2, difference of every pair (alpha/(K*C) = {alpha_difference:.6f}):")
    for a, b in itertools.combinations(finals, 2):
        n = min(a.replication_count, b.replication_count)
        for measure in MEASURES:
            beta = ex.DIFFERENCE_TARGETS[measure]
            x, y = a.values_of(measure), b.values_of(measure)
            difference = sum(x) / len(x) - sum(y) / len(y)
            delta = float(rp.welch_half_width(x, y, alpha_difference))
            ok = delta <= beta
            need = 0 if ok else max(rp.required_runs(n, 1.0, delta, ("absolute", beta)) - n, 1)
            extra = max(extra, need)
            lines.append(f"  {a.experiment_name} - {b.experiment_name:22s} {measure:22s} "
                         f"difference={difference:10.3f} delta={delta:8.3f} beta={beta} "
                         f"met={ok} extra={need}")
    return lines, extra


def save_days(finals):
    os.makedirs(RESULTS, exist_ok=True)
    for j, exp in enumerate(finals):
        path = os.path.join(RESULTS, f"stage_b_days_{j}.csv")
        with open(path, "w", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["seed"] + list(MEASURES))
            for i, row in enumerate(exp.daily_rows):
                writer.writerow([exp.base_random_seed + i] + [row[m] for m in MEASURES])


def main():
    alts = alternatives()
    c = number_of_comparisons(len(alts))
    print(f"alternatives: " + ", ".join(f"{j}={letters or 'current state'}" for j, letters in alts))
    print(f"J = {len(alts)}, C = {c}, K = {len(MEASURES)}")

    pilots = []
    for j, letters in alts:
        pilot = ex.make_experiment(letters, j, "pilot")
        pilot.run_initial_replications()
        pilots.append(pilot)
    level1, level2, n_final = plan_from_pilots(pilots)

    print("\n--- plan from the pilots (20 days each) ---")
    for name, (table, n) in level1.items():
        print(f"level 1 {name}: N = {n}  " + ", ".join(
            f"{m}: mean={e['mean']:.3f} delta={e['delta']:.3f} N={e['n_required']}"
            for m, e in table.items()))
    for (a, b), (table, n) in level2.items():
        print(f"level 2 {a} - {b}: N = {n}  " + ", ".join(
            f"{m}: diff={e['difference']:.3f} delta={e['delta']:.3f} N={e['n_required']}"
            for m, e in table.items()))
    print(f"N final (equal for all alternatives) = {n_final}")

    finals = []
    for j, letters in alts:
        final = ex.make_experiment(letters, j, "final")
        final.add_replications(n_final)
        finals.append(final)

    for round_number in range(1, MAX_ROUNDS + 1):
        lines, extra = check_precision(finals)
        print(f"\n--- check {round_number}: {finals[0].replication_count} days per alternative ---")
        print("\n".join(lines))
        if extra == 0:
            print("\nall targets met")
            break
        print(f"\nextra days for every alternative: {extra}")
        for final in finals:
            final.add_replications(extra)
    else:
        raise RuntimeError("targets not met after the maximum number of rounds")

    save_days(finals)
    print(f"\nsaved results/stage_b_days_0..{len(finals) - 1}.csv "
          f"({finals[0].replication_count} days each)")
    return finals


if __name__ == "__main__":
    main()
