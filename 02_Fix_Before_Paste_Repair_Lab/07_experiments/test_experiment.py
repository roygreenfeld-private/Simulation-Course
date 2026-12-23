"""Tests of the T13 Experiment class (step 4): running days, seeds, the factory.

The profit subtraction of OQ-21 has its own tests in test_experiment_cost.py (step 5).
"""
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "05_implementation", "src"))
sys.path.insert(0, os.path.join(HERE, "..", "06_verification"))

import experiment as ex
import run_planner as rp
from config import Config
from validation_runs import run_day


def small_experiment(base_seed=7000, config=None):
    return ex.Experiment("test", config or Config(), base_seed)


# ---------------------------------------------------------------- days and seeds

def test_a_new_experiment_has_no_replications():
    experiment = small_experiment()
    assert experiment.replication_count == 0 and experiment.daily_rows == []


def test_day_i_uses_seed_base_plus_i():
    experiment = small_experiment(base_seed=7000)
    experiment.add_replications(3)
    for i, row in enumerate(experiment.daily_rows):
        stats = run_day(7000 + i, Config()).statistics        # the same day, run directly
        assert row[ex.BLOCKED] == stats.total_blocked_minutes
        assert row[ex.ON_TIME] == stats.on_time_delivery_rate()


def test_adding_days_in_two_batches_equals_one_batch():
    one = small_experiment()
    one.add_replications(5)
    two = small_experiment()
    two.add_replications(3)
    two.add_replications(2)
    assert two.daily_rows == one.daily_rows and two.replication_count == 5


def test_different_seed_ranges_give_different_days():
    a, b = small_experiment(7000), small_experiment(8000)
    a.add_replications(3)
    b.add_replications(3)
    assert a.values_of(ex.PROFIT) != b.values_of(ex.PROFIT)


def test_the_rows_hold_the_three_measures_of_pd_36():
    experiment = small_experiment()
    experiment.add_replications(1)
    assert set(ex.METRIC_NAMES) <= set(experiment.daily_rows[0])
    assert ex.METRIC_NAMES == ("net daily profit", "on-time delivery rate", "blocked minutes")


def test_one_closed_statistics_object_is_kept_per_day_as_in_t4():
    from run_statistics import Statistics
    experiment = small_experiment()
    experiment.add_replications(3)
    assert len(experiment.statistics_per_replication) == experiment.replication_count == 3
    assert all(isinstance(s, Statistics) for s in experiment.statistics_per_replication)
    first = experiment.statistics_per_replication[0]
    # the per-day figures that the analysis of "who is hurt" (T16) needs are still there
    assert set(first.utilization_by_station) and sum(first.status_counts.values()) > 0


def test_rows_are_derived_from_the_statistics_not_stored():
    experiment = small_experiment()
    experiment.add_replications(2)
    for row, statistics in zip(experiment.daily_rows, experiment.statistics_per_replication):
        assert row == experiment.measures_of(statistics)
    experiment.daily_rows.clear()                    # a copy: the experiment is unaffected
    assert experiment.replication_count == 2 and len(experiment.daily_rows) == 2


def test_replication_count_cannot_be_set_so_it_never_disagrees_with_the_days():
    experiment = small_experiment()
    with pytest.raises(AttributeError):
        experiment.replication_count = 5


def test_initial_replications_run_once_and_use_n0_by_default(monkeypatch):
    calls = []
    experiment = small_experiment()
    monkeypatch.setattr(experiment, "add_replications", lambda n: calls.append(n))
    experiment.run_initial_replications()
    assert rp.N0 == 20 and calls == [20]


def test_initial_replications_cannot_run_twice():
    experiment = small_experiment()
    experiment.run_initial_replications(2)
    with pytest.raises(RuntimeError, match="already"):
        experiment.run_initial_replications(2)


@pytest.mark.parametrize("bad", [0, -3, 2.5])
def test_extra_replications_must_be_a_positive_integer(bad):
    with pytest.raises(ValueError):
        small_experiment().add_replications(bad)


def test_mean_of_needs_days_and_unknown_metric_is_an_error():
    experiment = small_experiment()
    with pytest.raises(ValueError, match="no replications"):
        experiment.mean_of(ex.PROFIT)
    experiment.add_replications(2)
    with pytest.raises(KeyError):
        experiment.values_of("no such measure")
    assert experiment.mean_of(ex.BLOCKED) == sum(experiment.values_of(ex.BLOCKED)) / 2


# ---------------------------------------------------------------- the factory

def test_factory_current_state_uses_the_base_config_and_pilot_seeds():
    experiment = ex.make_experiment(None, 0, "pilot")
    assert experiment.base_random_seed == rp.pilot_first_seed(0) == 5000
    assert experiment.config.package_cost_per_day == 0
    assert experiment.experiment_name == "current state (pilot)"


def test_factory_package_has_its_own_config_cost_and_seeds():
    pilot = ex.make_experiment("GFC", 1, "pilot")          # letters in any order
    final = ex.make_experiment("CFG", 1, "final")
    assert pilot.base_random_seed == 6000 and final.base_random_seed == 200_000
    assert pilot.config.package_cost_per_day == final.config.package_cost_per_day == 550
    assert pilot.experiment_name == "package CFG (pilot)"
    from enums import RepairRoute
    assert final.config.first_failure_probability_by_route[RepairRoute.SHORT] == 0.15


def test_pilot_and_final_ranges_never_overlap_for_up_to_three_alternatives():
    ranges = []
    for j in range(4):
        letters = None if j == 0 else "CFG"
        for phase, size in (("pilot", 20), ("final", 5000)):
            first = ex.make_experiment(letters, j, phase).base_random_seed
            ranges.append((first, first + size))
    ranges.sort()
    assert all(a_end <= b_start for (_, a_end), (b_start, _) in zip(ranges, ranges[1:]))


def test_factory_refuses_inconsistent_arguments():
    with pytest.raises(ValueError):
        ex.make_experiment("CF", 0, "pilot")      # index 0 is the current state
    with pytest.raises(ValueError):
        ex.make_experiment(None, 1, "pilot")      # a package needs letters
    with pytest.raises(ValueError):
        ex.make_experiment("CF", 1, "middle")
    with pytest.raises(ValueError):
        ex.make_experiment("A", 1, "pilot")       # one improvement is not a package
