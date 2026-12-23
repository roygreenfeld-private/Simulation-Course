"""Tests of the T14 planner. Expected values are hand-computed, from the course tables,
or from the T11 results (results/baseline_days_5000_20.csv)."""
import csv
import math
import os
import random
import statistics

import pytest

import baseline_analysis as ba
import run_planner as rp

HERE = os.path.dirname(os.path.abspath(__file__))
BASELINE_CSV = os.path.join(HERE, "results", "baseline_days_5000_20.csv")


def load_t11_rows():
    with open(BASELINE_CSV, newline="") as handle:
        return [{k: float(v) for k, v in row.items()} for row in csv.DictReader(handle)]


# ---------------------------------------------------------------- significance levels

def test_bonferroni_levels():
    assert rp.planning_alpha(0.05, 3) == pytest.approx(0.05 / 3)
    # 3 measures, 3 pairs of 3 alternatives -> 9 intervals share alpha
    assert rp.comparison_alpha(0.05, 3, 3) == pytest.approx(0.05 / 9)
    assert rp.comparison_alpha(0.05, 3, 3) < rp.planning_alpha(0.05, 3)


def test_t_quantile_matches_table_and_allows_non_integer_df():
    assert rp.t_quantile(0.05, 19) == pytest.approx(2.093, abs=0.001)     # table value
    assert rp.t_quantile(0.05, 4.5) > rp.t_quantile(0.05, 5)              # fewer df, wider


# ---------------------------------------------------------------- half widths

def test_mean_half_width_by_hand():
    # values 1..5: s = sqrt(2.5), n = 5, t_{4,0.975} = 2.776
    assert rp.mean_half_width([1, 2, 3, 4, 5], 0.05) == pytest.approx(2.776 * math.sqrt(2.5 / 5), abs=0.002)


def test_welch_with_equal_samples_reduces_to_the_pooled_case():
    values = [1, 2, 3, 4, 5]
    # same variance, same n: f = 2 (n - 1) = 8, half width = t_8 * sqrt(2 s^2 / n) = 2.306 * 1
    assert rp.welch_degrees_of_freedom(values, values) == pytest.approx(8)
    assert rp.welch_half_width(values, values, 0.05) == pytest.approx(2.306, abs=0.002)


def test_welch_degrees_of_freedom_with_unequal_variances_by_hand():
    a, b = [1, 2, 3, 4, 5], [10, 20, 30, 40, 50]      # s^2/n = 0.5 and 50
    # f = 50.5^2 / (0.5^2/4 + 50^2/4) = 2550.25 / 625.0625
    assert rp.welch_degrees_of_freedom(a, b) == pytest.approx(4.0801, abs=0.001)
    # the large variance dominates, so f is close to n - 1 = 4, far from 2 (n - 1) = 8
    assert rp.welch_degrees_of_freedom(a, b) < 5


def test_intervals_need_two_runs():
    with pytest.raises(ValueError):
        rp.mean_half_width([1.0], 0.05)
    with pytest.raises(ValueError):
        rp.welch_half_width([1.0], [1.0, 2.0], 0.05)


# ---------------------------------------------------------------- required runs

def test_required_runs_absolute_by_hand():
    # half width 10 now, 5 wanted -> 4 times more runs
    assert rp.required_runs(20, mean=0, delta=10, target=("absolute", 5)) == 80


def test_required_runs_relative_by_hand():
    # delta / |mean| = 0.1, gamma' = 0.05 / 1.05 -> ratio 2.1, N = 20 * 4.41 = 88.2 -> 89
    assert rp.required_runs(20, mean=100, delta=10, target=("relative", 0.05)) == 89
    assert rp.required_runs(20, mean=-100, delta=10, target=("relative", 0.05)) == 89   # |mean|


def test_required_runs_is_never_below_the_pilot():
    assert rp.required_runs(20, mean=100, delta=0.1, target=("relative", 0.05)) == 20


def test_relative_target_is_undefined_for_a_zero_mean():
    with pytest.raises(ValueError):
        rp.required_runs(20, mean=0, delta=5, target=("relative", 0.05))
    with pytest.raises(ValueError):
        rp.precision_met(0, 5, ("relative", 0.05))


def test_bad_targets_are_rejected():
    for bad in (("relative", 0), ("absolute", -1), ("percent", 0.05)):
        with pytest.raises(ValueError):
            rp.required_runs(20, 10, 1, bad)


def test_precision_met_and_next_batch():
    assert rp.precision_met(100, 4, ("relative", 0.05))          # 0.04 <= 0.0476
    assert not rp.precision_met(100, 5, ("relative", 0.05))      # 0.05 >  0.0476
    assert rp.precision_met(0, 80, ("absolute", 100))
    assert rp.next_batch_size(20, 100, 4, ("relative", 0.05)) == 0
    assert rp.next_batch_size(20, 100, 10, ("relative", 0.05)) == 89 - 20


def test_matches_the_t11_function_and_the_t11_numbers():
    rows = load_t11_rows()
    relative = {m: ("relative", 0.05) for m in ("net daily profit", "on-time delivery rate", "blocked minutes")}
    table, largest = rp.plan_one_alternative(rows, relative)
    # the numbers written in T11 / project_state: 5,385 / 106 / 353
    assert table["net daily profit"]["n_required"] == 5385
    assert table["on-time delivery rate"]["n_required"] == 106
    assert table["blocked minutes"]["n_required"] == 353
    assert largest == 5385
    # and the same as the older function of T11
    entry = table["blocked minutes"]
    assert entry["n_required"] == ba.required_runs(20, entry["mean"], entry["delta"])


def test_absolute_target_for_profit_gives_the_numbers_of_oq_22():
    rows = load_t11_rows()
    targets = {"net daily profit": ("absolute", 100.0),
               "on-time delivery rate": ("relative", 0.05),
               "blocked minutes": ("relative", 0.05)}
    table, largest = rp.plan_one_alternative(rows, targets)
    assert table["net daily profit"]["n_required"] == 890
    assert largest == 890


def test_comparison_plan_uses_the_stricter_alpha_and_needs_more_runs():
    rows = load_t11_rows()
    # two "alternatives" with the same behaviour (T11 pilot against itself): difference 0
    one_alpha, _ = rp.plan_comparison(rows, rows, {"net daily profit": 100.0}, number_of_comparisons=1)
    three, _ = rp.plan_comparison(rows, rows, {"net daily profit": 100.0}, number_of_comparisons=3)
    assert one_alpha["net daily profit"]["difference"] == pytest.approx(0)
    assert three["net daily profit"]["delta"] > one_alpha["net daily profit"]["delta"]
    assert three["net daily profit"]["n_required"] > one_alpha["net daily profit"]["n_required"]
    # two equal independent alternatives: the standard error of the difference is sqrt(2) times
    # that of one mean, and Welch has f = 2 (n - 1) = 38 degrees of freedom (not 19)
    alpha_i = rp.comparison_alpha(0.05, 1, 1)
    sd = statistics.stdev([r["net daily profit"] for r in rows])
    expected = rp.t_quantile(alpha_i, 38) * math.sqrt(2) * sd / math.sqrt(20)
    assert one_alpha["net daily profit"]["delta"] == pytest.approx(expected, rel=1e-6)


# ---------------------------------------------------------------- the formula on synthetic data

def test_formula_lands_close_to_the_target():
    """The plan keeps s and t from the pilot, so the achieved half width is close to beta
    but not exactly it: this is why precision_met is checked again after the extra runs.
    The median ratio is slightly below 1, because t of the pilot (19 df) is larger than t of
    the full run, so the plan is a little conservative."""
    beta, ratios = 100.0, []
    for replication in range(40):
        rng = random.Random(1000 + replication)
        pilot = [{"x": rng.gauss(-850, 1100)} for _ in range(20)]
        _, n_required = rp.plan_one_alternative(pilot, {"x": ("absolute", beta)})
        full = [rng.gauss(-850, 1100) for _ in range(n_required)]
        ratios.append(rp.mean_half_width(full, rp.planning_alpha(0.05, 1)) / beta)
    assert 0.8 < statistics.median(ratios) < 1.1


# ---------------------------------------------------------------- seeds

def test_seed_ranges_do_not_overlap():
    days = 99_999                                   # the largest N the ranges allow
    ranges = [rp.VALIDATION_SEEDS, (rp.PLANNER_CHECK_FIRST_SEED, rp.PLANNER_CHECK_FIRST_SEED + days),
              (rp.SECOND_PILOT_FIRST_SEED, rp.SECOND_PILOT_FIRST_SEED + rp.N0 - 1)]
    for j in range(5):                              # current state and up to 4 packages
        ranges.append((rp.pilot_first_seed(j), rp.pilot_first_seed(j) + rp.N0 - 1))
        ranges.append((rp.final_first_seed(j), rp.final_first_seed(j) + days))
    ranges.sort()
    for (_, end), (start, _) in zip(ranges, ranges[1:]):
        assert end < start


def test_pilot_of_the_current_state_is_the_t11_range():
    assert rp.pilot_first_seed(0) == ba.FIRST_SEED == 5000


def test_welch_of_two_constant_samples_has_zero_width_instead_of_dividing_by_zero():
    """Two packages that both remove the blocking: every day has 0 blocked minutes (PD-42)."""
    zeros = [0.0] * 20
    assert rp.welch_degrees_of_freedom(zeros, zeros) == 38
    assert rp.welch_half_width(zeros, zeros, 0.05 / 9) == 0.0


def test_welch_with_one_constant_sample_still_uses_the_formula():
    constant, varying = [0.0] * 20, [float(i) for i in range(20)]
    f = rp.welch_degrees_of_freedom(constant, varying)
    assert f == pytest.approx(19)                 # only the varying sample contributes
    assert rp.welch_half_width(constant, varying, 0.05) > 0
