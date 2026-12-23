"""T14, stage A: does the planning formula hit its target on the REAL simulation?

Current state only (no packages exist yet). Steps:
  1. plan N from the T11 pilot (20 days, seeds 5000..5019) with the chosen targets;
  2. run N fresh days (seeds from PLANNER_CHECK_FIRST_SEED, never reused);
  3. check the condition on the N days; if it fails, plan the next batch (video 50-52 loop);
  4. indicative plan for a COMPARISON: the pilot of the current state against a second pilot of the
     same system (seeds 9500000..9500019). The true difference is 0, so this only shows the size of N.

Run from this folder:  python3 planner_check.py [beta_profit]
"""
import sys

import baseline_analysis as ba
import run_planner as rp

MEASURES = ("net daily profit", "on-time delivery rate", "blocked minutes")


def main(beta_profit=100.0):
    targets = {"net daily profit": ("absolute", beta_profit),
               "on-time delivery rate": ("relative", rp.GAMMA),
               "blocked minutes": ("relative", rp.GAMMA)}
    alpha_i = rp.planning_alpha(rp.ALPHA, len(targets))

    pilot = ba.run_many_days(rp.N0, rp.pilot_first_seed(0))
    table, n_planned = rp.plan_one_alternative(pilot, targets)
    print(f"targets: {targets}")
    print("pilot (20 days):  " + ",  ".join(f"{m}: N={table[m]['n_required']}" for m in MEASURES))
    print(f"N planned for the current state = {n_planned}")

    rows, first_seed = [], rp.PLANNER_CHECK_FIRST_SEED
    batch = n_planned
    while True:
        rows += ba.run_many_days(batch, first_seed + len(rows))
        print(f"\nafter {len(rows)} days:")
        missing = 0
        for m in MEASURES:
            values = [row[m] for row in rows]
            mean, delta = sum(values) / len(values), rp.mean_half_width(values, alpha_i)
            ok = rp.precision_met(mean, delta, targets[m])
            extra = rp.next_batch_size(len(rows), mean, delta, targets[m])
            missing = max(missing, extra)
            print(f"  {m:24s} mean={mean:10.3f}  delta={delta:8.3f}  met={ok}  extra runs={extra}")
        if missing == 0 or len(rows) > 20 * n_planned:
            break
        batch = missing

    # why profit has an absolute target: how many days the relative one would have needed
    profit = [row["net daily profit"] for row in rows]
    n_relative = rp.required_runs(len(profit), sum(profit) / len(profit),
                                  rp.mean_half_width(profit, alpha_i), ("relative", rp.GAMMA))
    print(f"\nrelative precision for profit, estimated from these {len(rows)} days: N = {n_relative}")

    # seeds of their own: 6000.. belongs to the pilot of package 1 (A-41)
    other = ba.run_many_days(rp.N0, rp.SECOND_PILOT_FIRST_SEED)
    print("\nindicative comparison plan (same system twice, C = 3 comparisons, beta on the difference):")
    absolute = {"net daily profit": beta_profit, "on-time delivery rate": 0.02, "blocked minutes": 15.0}
    cmp_table, cmp_n = rp.plan_comparison(pilot, other, absolute, number_of_comparisons=3)
    for m in MEASURES:
        e = cmp_table[m]
        print(f"  {m:24s} difference={e['difference']:9.3f}  delta={e['delta']:9.3f}  "
              f"N={e['n_required']}  (beta={absolute[m]})")
    print(f"  N per alternative for the comparison = {cmp_n}")


if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 100.0)
