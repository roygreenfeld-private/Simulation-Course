"""T13, step 4: the Experiment class (T4 decision 32): replications of ONE alternative.

An alternative is the current state or one package of improvements (packages.py). An Experiment
holds its Config, runs independent days (one replication = one day, PD-02) and keeps ONE compact
row of measures per day. It does not decide how many days to run (run_planner.py does, T14) and
it does not compare alternatives (step 6).

Follows the T4 log (decision 32): `statistics_per_replication` is the list of Statistics objects,
one per day. A Statistics object is small (about 1 KB, measured), so 2,200 days per alternative
(T14) are cheap, and every per-day figure (utilization, queue lengths, status counts) stays
available for the analysis of who is hurt by a package (T16).
One small difference: replication_count is a property (the length of that list), not a stored
field, so the two can never disagree. `daily_rows` is derived from the Statistics objects (one
source of truth): the three measures of PD-36 for each day, ready for run_planner.

OQ-21: the measure "net daily profit" is Statistics.net_daily_profit() MINUS the package cost.
Statistics does not subtract it on purpose (T4 decision 26): the cost belongs to the alternative,
not to the day, so it is subtracted here, in one place.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "05_implementation", "src"))
sys.path.insert(0, os.path.join(HERE, "..", "06_verification"))

import packages
import run_planner
from config import Config
from validation_runs import run_day          # one independent day with the real events

# The three measures of PD-36 (names as in baseline_analysis.py and run_planner.py).
PROFIT = "net daily profit"
ON_TIME = "on-time delivery rate"
BLOCKED = "blocked minutes"
METRIC_NAMES = (PROFIT, ON_TIME, BLOCKED)
PROFIT_BEFORE_PACKAGE_COST = "profit before package cost"   # kept to check OQ-21, not a measure

INITIAL_REPLICATIONS = run_planner.N0       # n0 = 20 (A-38)

# Precision targets of PD-38 and PD-42. For the mean of ONE alternative: profit in absolute shekels
# (a mean close to 0 makes a relative target explode), blocked minutes absolute (PD-42), on-time rate
# relative. For the DIFFERENCE between
# two alternatives: absolute for all three (a difference can be close to 0).
PROFIT_PRECISION_SHEKELS = 100.0
# PD-42: blocked minutes also get an ABSOLUTE target for the mean of one alternative. Both chosen
# packages remove the blocking completely (mean 0, standard deviation 0 in every pilot day), and a
# relative target is undefined for a mean of 0. 15 minutes is the same size as the target of the
# difference (DIFFERENCE_TARGETS).
BLOCKED_PRECISION_MINUTES = 15.0
DIFFERENCE_TARGETS = {PROFIT: 100.0, ON_TIME: 0.02, BLOCKED: 15.0}

# Which direction is better, to read an interval of a difference (T16).
HIGHER_IS_BETTER = {PROFIT: True, ON_TIME: True, BLOCKED: False}


class Experiment:
    def __init__(self, experiment_name, config, base_random_seed, metric_names=METRIC_NAMES,
                 significance_level=run_planner.ALPHA,
                 relative_precision_gamma=run_planner.GAMMA):
        self.experiment_name = experiment_name
        self.config = config
        self.base_random_seed = base_random_seed     # day i uses base_random_seed + i
        self.metric_names = tuple(metric_names)
        self.significance_level = significance_level
        self.relative_precision_gamma = relative_precision_gamma
        self.statistics_per_replication = []         # one closed-day Statistics per day, in seed order

    @property
    def replication_count(self):
        return len(self.statistics_per_replication)

    @property
    def daily_rows(self):
        """The measures of every day (derived from statistics_per_replication, never stored)."""
        return [self.measures_of(statistics) for statistics in self.statistics_per_replication]

    # ------------------------------------------------------------ running days

    def run_initial_replications(self, initial_count=INITIAL_REPLICATIONS):
        """The first batch (n0 days). Allowed once, on an experiment with no days yet."""
        if self.replication_count != 0:
            raise RuntimeError(f"{self.experiment_name}: initial replications were already run")
        self.add_replications(initial_count)

    def add_replications(self, extra_count):
        """Run `extra_count` more independent days. Day i keeps seed base_random_seed + i, so
        running 20 and then 30 more gives exactly the same days as running 50 at once."""
        if extra_count < 1 or int(extra_count) != extra_count:
            raise ValueError(f"extra_count must be a positive integer, got {extra_count!r}")
        for _ in range(int(extra_count)):
            seed = self.base_random_seed + self.replication_count
            self.statistics_per_replication.append(run_day(seed, self.config).statistics)

    def measures_of(self, statistics):
        """The measures of ONE closed day. This is the only place where the package cost is
        subtracted from the profit (OQ-21)."""
        profit_before_cost = statistics.net_daily_profit()
        return {
            PROFIT: profit_before_cost - self.config.package_cost_per_day,    # OQ-21
            ON_TIME: statistics.on_time_delivery_rate(),
            BLOCKED: statistics.total_blocked_minutes,
            PROFIT_BEFORE_PACKAGE_COST: profit_before_cost,
        }

    # ------------------------------------------------------------ reading the results

    def values_of(self, metric_name):
        """The per-day values of one measure, in seed order."""
        return [self.measures_of(statistics)[metric_name]       # KeyError for an unknown name
                for statistics in self.statistics_per_replication]

    def mean_of(self, metric_name):
        values = self.values_of(metric_name)
        if not values:
            raise ValueError(f"{self.experiment_name}: no replications yet")
        return sum(values) / len(values)

    # ------------------------------------------------------------ how many days (level 1)

    def precision_targets(self):
        """Targets for the MEAN of this alternative (PD-38, PD-42): profit and blocked minutes
        absolute, the on-time rate relative."""
        targets = {PROFIT: ("absolute", PROFIT_PRECISION_SHEKELS),
                   ON_TIME: ("relative", self.relative_precision_gamma),
                   BLOCKED: ("absolute", BLOCKED_PRECISION_MINUTES)}
        return {name: targets[name] for name in self.metric_names}

    def compute_required_replications(self, targets=None):
        """N needed for the precision of the means (T14, level 1). Returns (table, N).

        A thin wrapper: the arithmetic is run_planner.plan_one_alternative, applied to the days of
        this experiment (normally its pilot). N is the largest over the measures.
        """
        self._require_days(2)
        return run_planner.plan_one_alternative(
            self.daily_rows, targets or self.precision_targets(), self.significance_level)

    # ------------------------------------------------------------ comparing two alternatives

    def plan_comparison_with(self, other, number_of_comparisons, absolute_targets=None):
        """N per alternative so that the interval of the difference is narrow enough (T14,
        level 2). Returns (table, N). A thin wrapper of run_planner.plan_comparison."""
        self._require_days(2)
        other._require_days(2)
        return run_planner.plan_comparison(
            self.daily_rows, other.daily_rows, absolute_targets or self._difference_targets(),
            number_of_comparisons, self.significance_level)

    def compare_with(self, other, number_of_comparisons=1):
        """Intervals of the differences self - other, independent runs, Welch (PD-04, PD-39).

        alpha is divided by (number of measures x number_of_comparisons) (videos 62-63).
        T4 signature is compare_with(other_experiment): the default of 1 keeps it valid and is
        exactly right for a single pair. With more than two alternatives the caller (T14) must pass
        C = J(J-1)/2, otherwise the intervals are too narrow (A-45). For each
        measure the result has: difference, half_width, low, high, contains_zero and better (the
        name of the better alternative, or None when the interval contains 0: no significant
        difference). The days of the two experiments must come from different seeds (A-41).
        """
        if number_of_comparisons < 1:
            raise ValueError("number_of_comparisons must be at least 1")
        self._require_days(2)
        other._require_days(2)
        alpha_i = run_planner.comparison_alpha(
            self.significance_level, len(self.metric_names), number_of_comparisons)
        result = {}
        for metric in self.metric_names:
            mine, theirs = self.values_of(metric), other.values_of(metric)
            difference = self.mean_of(metric) - other.mean_of(metric)
            half_width = float(run_planner.welch_half_width(mine, theirs, alpha_i))  # plain float
            low, high = difference - half_width, difference + half_width
            contains_zero = low <= 0 <= high
            if contains_zero:
                better = None
            else:
                better = (self if (difference > 0) == HIGHER_IS_BETTER[metric] else other
                          ).experiment_name
            result[metric] = {"difference": difference, "half_width": half_width, "low": low,
                              "high": high, "contains_zero": contains_zero, "better": better}
        return result

    def _difference_targets(self):
        return {name: DIFFERENCE_TARGETS[name] for name in self.metric_names}

    def _require_days(self, minimum):
        if self.replication_count < minimum:
            raise ValueError(f"{self.experiment_name}: needs at least {minimum} replications, "
                             f"has {self.replication_count}")


# ---------------------------------------------------------------- building one alternative

def make_experiment(letters, alternative_index, phase, base_config=None):
    """Build the Experiment of alternative j with the seed range of its phase (A-41).

    alternative_index 0 is the current state (letters must be None); 1, 2, ... are packages.
    phase "pilot" uses the pilot seeds and "final" the final seeds (the pilot days are not reused
    in the final runs, A-44), so no two experiments ever share a day.
    """
    if (alternative_index == 0) != (letters is None):
        raise ValueError("alternative 0 is the current state (letters=None); "
                         "every package has index 1 or more and letters")
    if phase == "pilot":
        first_seed = run_planner.pilot_first_seed(alternative_index)
    elif phase == "final":
        first_seed = run_planner.final_first_seed(alternative_index)
    else:
        raise ValueError(f"phase must be 'pilot' or 'final', got {phase!r}")

    base_config = base_config or Config()
    if letters is None:
        name, config = "current state", base_config
    else:
        ordered = packages.normalize_letters(letters)
        name, config = "package " + "".join(ordered), packages.build_package_config(
            base_config, ordered)
    return Experiment(f"{name} ({phase})", config, first_seed)
