"""T14, stage A: planning the number of runs (course videos 46-52 and 57-63).

This file only does arithmetic on results of finished days. It does not touch the simulation
(src/) and it does not sample anything. scipy is used for the t quantile only, instead of
the table of the course (same convention as T11).

Two levels of significance (do not mix them):
  level 1, planning N of ONE alternative:   alpha_i = alpha / K            (K measures, video 48)
  level 2, comparing alternatives (Welch):  alpha_i = alpha / (K * C)      (C comparisons, videos 62-63)

Precision targets (video 49), per measure:
  ("relative", gamma)  ->  delta / |mean| <= gamma / (1 + gamma)           (video 50-52)
  ("absolute", beta)   ->  delta <= beta
where delta is the half-width of the confidence interval.

Why the formula for N works (first order approximation, assumption A-39):
  delta = t * s / sqrt(n), so delta falls like 1 / sqrt(n). The pilot has n0 runs and gives
  delta0. We need delta_N <= beta, i.e. delta0 * sqrt(n0 / N) <= beta, i.e.
  N >= n0 * (delta0 / beta)^2. The same step with beta = gamma' * |mean| gives the relative case.
  The quantile t and the standard deviation s are kept at their pilot values, so N is an
  estimate. After the extra runs the condition is checked again (precision_met) and, if it
  still fails, another batch is planned (next_batch_size).
"""
import math
import statistics

from scipy import stats as scipy_stats

N0 = 20          # pilot size of the course (videos 50-52)
ALPHA = 0.05     # overall significance level (as in PD-10)
GAMMA = 0.05     # relative precision (assumption A-38)

# Seed ranges, so that no two experiments ever share a seed (assumption A-41).
# Alternative j: 0 = current state, 1..P = packages.
VALIDATION_SEEDS = (1000, 1199)    # T10, taken
PLANNER_CHECK_FIRST_SEED = 9_000_000  # checks of this file on the real simulation
SECOND_PILOT_FIRST_SEED = 9_500_000   # second pilot of the current state (indicative comparison)


def pilot_first_seed(alternative_index):
    """Pilot of alternative j: 5000, 6000, 7000, ... (j = 0 is the T11 range 5000..5019)."""
    return 5000 + 1000 * alternative_index


def final_first_seed(alternative_index):
    """Final runs of alternative j: 100000, 200000, ... Day i uses first_seed + i (PD-04, PD-02)."""
    return 100_000 * (alternative_index + 1)


# ---------------------------------------------------------------- significance levels

def planning_alpha(alpha, number_of_measures):
    """Level 1: Bonferroni over the K measures of one alternative (video 48)."""
    return alpha / number_of_measures


def comparison_alpha(alpha, number_of_measures, number_of_comparisons):
    """Level 2: Bonferroni over K measures AND C comparisons (videos 48, 62, 63).

    All pairs of J alternatives: C = J (J - 1) / 2. Against the current state only: C = J - 1.
    """
    return alpha / (number_of_measures * number_of_comparisons)


def t_quantile(alpha_i, degrees_of_freedom):
    """t_{df, 1 - alpha_i / 2}. A non integer df is allowed (Welch), no table interpolation."""
    return scipy_stats.t.ppf(1 - alpha_i / 2, degrees_of_freedom)


# ---------------------------------------------------------------- half widths of intervals

def mean_half_width(values, alpha_i):
    """delta of the interval of one mean (video 46): t_{n-1} * s / sqrt(n)."""
    n = len(values)
    if n < 2:
        raise ValueError("a confidence interval needs at least 2 runs")
    return t_quantile(alpha_i, n - 1) * statistics.stdev(values) / math.sqrt(n)


def welch_degrees_of_freedom(values_a, values_b):
    """Welch-Satterthwaite degrees of freedom f (video 58)."""
    n_a, n_b = len(values_a), len(values_b)
    if n_a < 2 or n_b < 2:
        raise ValueError("Welch needs at least 2 runs per alternative")
    part_a = statistics.variance(values_a) / n_a
    part_b = statistics.variance(values_b) / n_b
    if part_a + part_b == 0:
        # Both samples are constant (for example blocked minutes of two packages that remove the
        # blocking, PD-42): the formula is 0/0. The interval has width 0 whatever f is, so use the
        # pooled value n_a + n_b - 2.
        return float(n_a + n_b - 2)
    return (part_a + part_b) ** 2 / (part_a ** 2 / (n_a - 1) + part_b ** 2 / (n_b - 1))


def welch_half_width(values_a, values_b, alpha_i):
    """delta of the interval of the difference of means, independent runs (video 58).

    The center of the interval is mean(a) - mean(b).
    """
    part_a = statistics.variance(values_a) / len(values_a)
    part_b = statistics.variance(values_b) / len(values_b)
    f = welch_degrees_of_freedom(values_a, values_b)
    return t_quantile(alpha_i, f) * math.sqrt(part_a + part_b)


# ---------------------------------------------------------------- required number of runs

def precision_met(mean, delta, target):
    """The course condition for one measure; target is ("relative", gamma) or ("absolute", beta)."""
    kind, size = _check_target(target)
    if kind == "relative":
        if mean == 0:
            raise ValueError("relative precision is undefined for a mean of 0: use an absolute target")
        return delta / abs(mean) <= size / (1 + size)
    return delta <= size


def required_runs(n0, mean, delta, target):
    """N of the course for one measure, from the pilot (n0 runs, half-width delta, mean).

    relative: N = n0 * ((delta / |mean|) / gamma')^2, gamma' = gamma / (1 + gamma)
    absolute: N = n0 * (delta / beta)^2
    The result is rounded up and is never below n0.
    """
    kind, size = _check_target(target)
    if kind == "relative":
        if mean == 0:
            raise ValueError("relative precision is undefined for a mean of 0: use an absolute target")
        ratio = (delta / abs(mean)) / (size / (1 + size))
    else:
        ratio = delta / size
    return max(n0, math.ceil(n0 * ratio ** 2))


def next_batch_size(current_runs, mean, delta, target):
    """Extra runs still needed after `current_runs` runs (0 when the condition already holds)."""
    if precision_met(mean, delta, target):
        return 0
    needed = required_runs(current_runs, mean, delta, target)
    return max(needed - current_runs, 1)


def plan_one_alternative(pilot_rows, targets, alpha=ALPHA):
    """Level 1. {measure: dict(mean, delta, n_required)} and the maximum over the measures.

    pilot_rows: list of per-day dicts (as run_many_days returns), targets: {measure: target}.
    One alternative needs the LARGEST N over its measures, so that all of them are precise.
    """
    alpha_i = planning_alpha(alpha, len(targets))
    n0 = len(pilot_rows)
    table = {}
    for measure, target in targets.items():
        values = [row[measure] for row in pilot_rows]
        mean, delta = statistics.fmean(values), mean_half_width(values, alpha_i)
        table[measure] = {"mean": mean, "delta": delta,
                          "n_required": required_runs(n0, mean, delta, target)}
    return table, max(entry["n_required"] for entry in table.values())


def plan_comparison(pilot_a, pilot_b, absolute_targets, number_of_comparisons, alpha=ALPHA):
    """Level 2. N per alternative (equal for both) so that the interval of the DIFFERENCE
    is at most beta wide on each side, for every measure.

    absolute_targets: {measure: beta}. The difference of two means can be close to 0, so a
    relative target makes no sense here. The quantile uses the final alpha_i of the
    comparison, so that the planned N is enough for the intervals that T16 will report.
    """
    alpha_i = comparison_alpha(alpha, len(absolute_targets), number_of_comparisons)
    n0 = min(len(pilot_a), len(pilot_b))
    table = {}
    for measure, beta in absolute_targets.items():
        a = [row[measure] for row in pilot_a]
        b = [row[measure] for row in pilot_b]
        delta = welch_half_width(a, b, alpha_i)
        table[measure] = {"difference": statistics.fmean(a) - statistics.fmean(b), "delta": delta,
                          "n_required": required_runs(n0, 1.0, delta, ("absolute", beta))}
    return table, max(entry["n_required"] for entry in table.values())


def _check_target(target):
    kind, size = target
    if kind not in ("relative", "absolute") or size <= 0:
        raise ValueError(f"bad precision target {target!r}: use ('relative', gamma) or ('absolute', beta)")
    return kind, size
