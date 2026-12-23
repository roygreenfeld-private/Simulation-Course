"""T15: the comparison of the alternatives (comparison_run.py).

The expected numbers of the small example were computed BY HAND before the code was written
(PD-20), with the closed forms of the t quantile for 1 and 2 degrees of freedom:
  df = 2:  t_p = (2p - 1) / sqrt(2p(1 - p))
  df = 1:  t_p = tan(pi (p - 0.5))
With 3 alternatives C = 3, K = 3, so alpha_i = 0.05 / 9 and p = 1 - alpha_i / 2 = 0.9972222,
which gives t(2) = 13.3605 and t(1) = 114.589.
"""
import csv
import math
import statistics

import pytest
from scipy import stats as scipy_stats

import comparison_run as cr
import experiment as ex
from config import Config
from test_experiment_compare import FakeDay

PROFIT, ON_TIME, BLOCKED = ex.METRIC_NAMES


def two_day_experiment(name, profit, on_time, blocked):
    experiment = ex.Experiment(name, Config(), 0)
    experiment.statistics_per_replication = [FakeDay(*day)
                                             for day in zip(profit, on_time, blocked)]
    return experiment


def three_alternatives():
    return [two_day_experiment("now", (0, 2), (0.2, 0.2), (100, 102)),
            two_day_experiment("first", (10, 12), (0.8, 0.8), (0, 0)),
            two_day_experiment("second", (100, 102), (0.5, 0.5), (0, 0))]


def row_of(rows, a, b, measure):
    (row,) = [r for r in rows
              if (r["alternative a"], r["alternative b"], r["measure"]) == (a, b, measure)]
    return row


def test_every_pair_is_compared_once_as_later_minus_earlier():
    rows = cr.compare_all_pairs(three_alternatives())
    pairs = [(r["alternative a"], r["alternative b"]) for r in rows]
    assert pairs == [("first", "now")] * 3 + [("second", "now")] * 3 + [("second", "first")] * 3


def test_intervals_of_the_hand_example():
    rows = cr.compare_all_pairs(three_alternatives())

    profit = row_of(rows, "first", "now", PROFIT)            # f = 2, half = t(2) * sqrt(2)
    assert profit["difference"] == pytest.approx(10)
    assert profit["half width"] == pytest.approx(18.8946, abs=1e-3)
    assert profit["contains zero"] and profit["better"] is None

    on_time = row_of(rows, "first", "now", ON_TIME)          # both samples constant: width 0
    assert on_time["difference"] == pytest.approx(0.6)
    assert on_time["half width"] == pytest.approx(0, abs=1e-12)
    assert not on_time["contains zero"] and on_time["better"] == "first"

    blocked = row_of(rows, "first", "now", BLOCKED)          # one constant sample: f = 1
    assert blocked["difference"] == pytest.approx(-101)
    assert blocked["half width"] == pytest.approx(114.589, abs=1e-2)
    assert blocked["better"] is None

    far = row_of(rows, "second", "now", PROFIT)
    assert far["low"] == pytest.approx(100 - 18.8946, abs=1e-3)
    assert far["high"] == pytest.approx(100 + 18.8946, abs=1e-3)
    assert far["better"] == "second"


def test_saved_days_must_match_the_days_that_were_run(tmp_path):
    experiment = two_day_experiment("now", (0, 2), (0.2, 0.3), (100, 102))
    experiment.base_random_seed = 7
    path = tmp_path / "days.csv"

    def write(rows):
        with open(path, "w", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["seed"] + list(ex.METRIC_NAMES))
            writer.writerows(rows)

    good = [[7, 0, 0.2, 100], [8, 2, 0.3, 102]]
    write(good)
    assert cr.read_saved_days(path)[1] == {"seed": 8, PROFIT: 2, ON_TIME: 0.3, BLOCKED: 102}
    cr.check_against_saved(experiment, path)

    for bad in ([good[0]],                                   # a missing day
                [good[0], [9, 2, 0.3, 102]],                 # another seed
                [good[0], [8, 2.5, 0.3, 102]]):              # another result
        write(bad)
        with pytest.raises(RuntimeError):
            cr.check_against_saved(experiment, path)


def test_the_simulation_reproduces_the_first_saved_days_of_every_alternative():
    experiments = cr.run_final_experiments(3)
    assert [e.base_random_seed for e in experiments] == [100_000, 200_000, 300_000]
    for j, experiment in enumerate(experiments):
        saved = cr.read_saved_days(cr.saved_days_path(j))[:3]
        for i, (row, stored) in enumerate(zip(experiment.daily_rows, saved)):
            assert stored["seed"] == experiment.base_random_seed + i
            for measure in ex.METRIC_NAMES:
                assert math.isclose(row[measure], stored[measure], rel_tol=1e-9, abs_tol=1e-9)


def test_saved_intervals_match_an_independent_computation_from_the_saved_days():
    """Welch recomputed here from the CSV files of stage B, without run_planner or Experiment."""
    names = ["current state (final)", "package ABC (final)", "package ACFG (final)"]
    days = {name: cr.read_saved_days(cr.saved_days_path(j)) for j, name in enumerate(names)}
    with open(cr.INTERVALS_PATH, newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 9

    for row in rows:
        a = [day[row["measure"]] for day in days[row["alternative a"]]]
        b = [day[row["measure"]] for day in days[row["alternative b"]]]
        part_a = statistics.variance(a) / len(a)
        part_b = statistics.variance(b) / len(b)
        f = (part_a + part_b) ** 2 / (part_a ** 2 / (len(a) - 1) + part_b ** 2 / (len(b) - 1))
        half = scipy_stats.t.ppf(1 - 0.05 / 18, f) * math.sqrt(part_a + part_b)
        difference = statistics.fmean(a) - statistics.fmean(b)
        assert float(row["difference"]) == pytest.approx(difference, abs=1e-9)
        assert float(row["half width"]) == pytest.approx(half, rel=1e-9)
        assert (row["contains zero"] == "True") == (abs(difference) <= half)
