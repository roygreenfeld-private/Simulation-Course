"""T13, step 6: compute_required_replications and compare_with.

These two methods only wrap run_planner (T14). The tests do two things: they check that the
wrapper gives exactly what run_planner gives, and they recompute the expected numbers
INDEPENDENTLY here (formulas of the course, scipy for the t quantile) so that a mistake in
run_planner or in the wrapper would show up. The days are fake but fixed (no simulation), so each
number is known in advance.
"""
import math
import os
import random
import statistics
import sys

import pytest
from scipy import stats as scipy_stats

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "05_implementation", "src"))
sys.path.insert(0, os.path.join(HERE, "..", "06_verification"))

import experiment as ex
import run_planner as rp
from config import Config


class FakeDay:
    """The three things that Experiment reads from a closed-day Statistics."""
    def __init__(self, profit, on_time, blocked):
        self._profit, self._on_time, self.total_blocked_minutes = profit, on_time, blocked

    def net_daily_profit(self):
        return self._profit

    def on_time_delivery_rate(self):
        return self._on_time


def fake_experiment(name, seed, days=20, profit=(-1200, 1500), on_time=(0.32, 0.05),
                    blocked=(160, 40)):
    """An experiment with fixed fake days: normal values from a fixed generator."""
    generator = random.Random(seed)
    experiment = ex.Experiment(name, Config(), 0)
    experiment.statistics_per_replication = [
        FakeDay(generator.gauss(*profit), generator.gauss(*on_time), generator.gauss(*blocked))
        for _ in range(days)]
    return experiment


def t_value(alpha_i, df):
    return scipy_stats.t.ppf(1 - alpha_i / 2, df)


# ---------------------------------------------------------------- required number of runs

def test_default_precision_targets_are_those_of_pd_38():
    assert fake_experiment("a", 1).precision_targets() == {
        "net daily profit": ("absolute", 100.0),
        "on-time delivery rate": ("relative", 0.05),
        "blocked minutes": ("absolute", 15.0)}      # PD-42: a relative target is undefined at 0


def test_required_runs_match_the_formulas_of_the_course_computed_here():
    experiment = fake_experiment("a", 1)
    table, n_required = experiment.compute_required_replications()
    n0, alpha_i = 20, 0.05 / 3                       # K = 3 measures (video 48)
    gamma_prime = 0.05 / 1.05                        # relative target (videos 50-52)

    def delta_of(values):
        return t_value(alpha_i, n0 - 1) * statistics.stdev(values) / math.sqrt(n0)

    profit = [r["net daily profit"] for r in experiment.daily_rows]
    expected_profit = max(n0, math.ceil(n0 * (delta_of(profit) / 100) ** 2))
    assert table["net daily profit"]["n_required"] == expected_profit

    values = [r["on-time delivery rate"] for r in experiment.daily_rows]
    ratio = (delta_of(values) / abs(statistics.fmean(values))) / gamma_prime
    assert table["on-time delivery rate"]["n_required"] == max(n0, math.ceil(n0 * ratio ** 2))

    blocked = [r["blocked minutes"] for r in experiment.daily_rows]           # absolute, PD-42
    assert table["blocked minutes"]["n_required"] == max(
        n0, math.ceil(n0 * (delta_of(blocked) / 15.0) ** 2))

    assert n_required == max(entry["n_required"] for entry in table.values())


def test_required_runs_are_exactly_what_run_planner_gives():
    experiment = fake_experiment("a", 2)
    direct = rp.plan_one_alternative(experiment.daily_rows, experiment.precision_targets())
    assert experiment.compute_required_replications() == direct


def test_required_runs_use_the_gamma_of_the_experiment_only_for_relative_targets():
    strict, loose = fake_experiment("a", 1), fake_experiment("a", 1)
    strict.relative_precision_gamma = 0.01
    table_strict, _ = strict.compute_required_replications()
    table_loose, _ = loose.compute_required_replications()
    assert (table_strict["on-time delivery rate"]["n_required"]
            > table_loose["on-time delivery rate"]["n_required"])
    # profit and blocked minutes have absolute targets (100 shekels, 15 minutes): gamma does not touch them
    assert table_strict["net daily profit"] == table_loose["net daily profit"]
    assert table_strict["blocked minutes"] == table_loose["blocked minutes"]


def test_an_alternative_with_no_blocking_at_all_can_be_planned_pd_42():
    """Both chosen packages had mean 0 and standard deviation 0 in every pilot day. With a relative
    target that raised ValueError; with the absolute target the measure needs only the n0 days."""
    experiment = fake_experiment("a", 1, blocked=(0, 0))
    assert set(experiment.values_of("blocked minutes")) == {0.0}
    table, n_required = experiment.compute_required_replications()
    assert table["blocked minutes"]["n_required"] == 20          # n0, never fewer
    assert table["blocked minutes"]["delta"] == 0
    assert n_required == max(entry["n_required"] for entry in table.values())


def test_required_runs_use_the_significance_level_of_the_experiment():
    strict, loose = fake_experiment("a", 1), fake_experiment("a", 1)
    strict.significance_level = 0.01
    table_strict, _ = strict.compute_required_replications()
    table_loose, _ = loose.compute_required_replications()
    for metric in ex.METRIC_NAMES:
        assert table_strict[metric]["delta"] > table_loose[metric]["delta"]   # wider interval


# ---------------------------------------------------------------- intervals of the difference

def test_compare_with_matches_an_independent_welch_computation():
    a = fake_experiment("a", 1, profit=(-1000, 1500))
    b = fake_experiment("b", 2, days=25, profit=(-1500, 1800))
    result = a.compare_with(b, number_of_comparisons=3)
    alpha_i = 0.05 / (3 * 3)                         # K = 3 measures x C = 3 comparisons
    x, y = a.values_of("net daily profit"), b.values_of("net daily profit")
    va, vb = statistics.variance(x) / len(x), statistics.variance(y) / len(y)
    f = (va + vb) ** 2 / (va ** 2 / (len(x) - 1) + vb ** 2 / (len(y) - 1))
    half_width = t_value(alpha_i, f) * math.sqrt(va + vb)
    entry = result["net daily profit"]
    assert entry["difference"] == pytest.approx(statistics.fmean(x) - statistics.fmean(y))
    assert entry["half_width"] == pytest.approx(half_width)
    assert entry["low"] == pytest.approx(entry["difference"] - half_width)
    assert entry["high"] == pytest.approx(entry["difference"] + half_width)


def test_swapping_the_alternatives_flips_the_sign_and_keeps_the_width():
    a, b = fake_experiment("a", 1), fake_experiment("b", 2, profit=(-800, 1500))
    ab, ba = a.compare_with(b, 3), b.compare_with(a, 3)
    for metric in ex.METRIC_NAMES:
        assert ab[metric]["difference"] == pytest.approx(-ba[metric]["difference"])
        assert ab[metric]["half_width"] == pytest.approx(ba[metric]["half_width"])


def test_more_comparisons_make_the_interval_wider_bonferroni():
    a, b = fake_experiment("a", 1), fake_experiment("b", 2)
    narrow, wide = a.compare_with(b, 1), a.compare_with(b, 6)
    for metric in ex.METRIC_NAMES:
        assert wide[metric]["half_width"] > narrow[metric]["half_width"]


def test_a_clear_winner_is_named_in_every_direction():
    """a: higher profit, higher on-time rate and LOWER blocking: better on all three (T16)."""
    a = fake_experiment("alt a", 1, profit=(3000, 500), on_time=(0.6, 0.02), blocked=(10, 5))
    b = fake_experiment("alt b", 2, profit=(-1200, 500), on_time=(0.3, 0.02), blocked=(160, 5))
    for result, winner in ((a.compare_with(b, 3), "alt a"), (b.compare_with(a, 3), "alt a")):
        for metric in ex.METRIC_NAMES:
            assert not result[metric]["contains_zero"]
            assert result[metric]["better"] == winner


def test_blocking_is_better_when_LOWER():
    a = fake_experiment("alt a", 1, blocked=(10, 5))
    b = fake_experiment("alt b", 2, blocked=(160, 5))
    assert a.compare_with(b, 1)["blocked minutes"]["better"] == "alt a"
    assert a.compare_with(b, 1)["blocked minutes"]["difference"] < 0   # a has less blocking


def test_when_the_interval_contains_zero_nobody_is_better():
    a = fake_experiment("alt a", 1)
    b = fake_experiment("alt b", 1)                  # the very same fixed days
    for metric, entry in a.compare_with(b, 3).items():
        assert entry["contains_zero"] is True and entry["better"] is None
        assert entry["difference"] == 0 and entry["half_width"] > 0


def test_plan_comparison_wrapper_equals_run_planner():
    a, b = fake_experiment("a", 1), fake_experiment("b", 2, profit=(-900, 1500))
    direct = rp.plan_comparison(a.daily_rows, b.daily_rows, ex.DIFFERENCE_TARGETS, 3)
    assert a.plan_comparison_with(b, 3) == direct


def test_difference_targets_are_those_of_pd_38():
    assert ex.DIFFERENCE_TARGETS == {"net daily profit": 100.0, "on-time delivery rate": 0.02,
                                     "blocked minutes": 15.0}


# ---------------------------------------------------------------- errors

def test_a_single_day_is_not_enough_for_an_interval():
    one, many = fake_experiment("a", 1, days=1), fake_experiment("b", 2)
    for call in (lambda: one.compute_required_replications(),
                 lambda: one.compare_with(many, 3), lambda: many.compare_with(one, 3),
                 lambda: one.plan_comparison_with(many, 3)):
        with pytest.raises(ValueError, match="at least 2"):
            call()


def test_the_number_of_comparisons_must_be_positive():
    a, b = fake_experiment("a", 1), fake_experiment("b", 2)
    with pytest.raises(ValueError, match="at least 1"):
        a.compare_with(b, 0)


# ---------------------------------------------------------------- with the real simulation

def test_real_current_state_against_package_cfg_with_pilot_seeds():
    """Eight real days each: the package with a second inspector is clearly better in profit
    after its cost of 550 (measured earlier: about +3,800 against about -1,200 a day)."""
    current = ex.make_experiment(None, 0, "pilot")
    package = ex.make_experiment("CFG", 1, "pilot")
    current.add_replications(8)
    package.add_replications(8)
    entry = package.compare_with(current, number_of_comparisons=3)["net daily profit"]
    assert entry["difference"] > 3000
    assert not entry["contains_zero"] and entry["better"] == package.experiment_name


def test_default_number_of_comparisons_is_one_and_t4_signature_works():
    a, b = fake_experiment("alt a", 1), fake_experiment("alt b", 2, profit=(-1500, 1500))
    assert a.compare_with(b) == a.compare_with(b, 1) == a.compare_with(b, number_of_comparisons=1)
    # the default is the narrowest case: more comparisons must widen the interval (A-45)
    for metric in ex.METRIC_NAMES:
        assert a.compare_with(b, 3)[metric]["half_width"] > a.compare_with(b)[metric]["half_width"]
