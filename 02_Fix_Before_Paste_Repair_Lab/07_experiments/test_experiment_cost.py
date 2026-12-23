"""T13, step 5: OQ-21, the package cost is subtracted from the profit, once and only there.

Statistics.net_daily_profit() does not subtract it (T4 decision 26); Experiment does. If this was
forgotten, every package would look more profitable by its daily cost (100 to 900 shekels) and the
comparison between alternatives would be wrong. The expected values are hand-written: the cost is
subtracted exactly once per day, and nothing else changes.
"""
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "05_implementation", "src"))
sys.path.insert(0, os.path.join(HERE, "..", "06_verification"))

import experiment as ex
import packages
from config import Config

DAYS = 5
SEED = 7000


def run(config):
    experiment = ex.Experiment("cost test", config, SEED)
    experiment.add_replications(DAYS)
    return experiment


def test_same_days_with_cost_0_and_cost_240_differ_by_exactly_240_in_profit():
    free = run(Config())
    paid = run(Config().create_modified_copy(package_cost_per_day=240))
    for day in range(DAYS):
        assert free.values_of(ex.PROFIT)[day] - paid.values_of(ex.PROFIT)[day] == 240


def test_the_cost_does_not_change_the_day_itself():
    """The cost is money, not a parameter of the simulation: same seeds, same events."""
    free = run(Config())
    paid = run(Config().create_modified_copy(package_cost_per_day=240))
    assert free.values_of(ex.ON_TIME) == paid.values_of(ex.ON_TIME)
    assert free.values_of(ex.BLOCKED) == paid.values_of(ex.BLOCKED)
    assert free.values_of(ex.PROFIT_BEFORE_PACKAGE_COST) == paid.values_of(ex.PROFIT_BEFORE_PACKAGE_COST)


def test_the_current_state_has_no_deduction():
    experiment = run(Config())
    for statistics, profit in zip(experiment.statistics_per_replication,
                                  experiment.values_of(ex.PROFIT)):
        assert profit == statistics.net_daily_profit()


def test_a_real_package_subtracts_its_own_cost_550_for_cfg():
    config = packages.build_package_config(Config(), "CFG")
    experiment = run(config)
    for day, statistics in enumerate(experiment.statistics_per_replication):
        assert experiment.values_of(ex.PROFIT)[day] == statistics.net_daily_profit() - 550
        assert experiment.values_of(ex.PROFIT)[day] \
            == experiment.values_of(ex.PROFIT_BEFORE_PACKAGE_COST)[day] - 550


def test_statistics_itself_does_not_subtract_the_cost_t4_decision_26():
    """If Statistics started to subtract it, the cost would be deducted twice (here and there)."""
    config = packages.build_package_config(Config(), "AB")
    experiment = run(config)
    for statistics, before in zip(experiment.statistics_per_replication,
                                  experiment.values_of(ex.PROFIT_BEFORE_PACKAGE_COST)):
        assert statistics.net_daily_profit() == before     # Statistics holds the profit before cost
    # and A+B really is a different system from the current state (so the check is not trivial)
    assert experiment.values_of(ex.PROFIT_BEFORE_PACKAGE_COST) \
        != run(Config()).values_of(ex.PROFIT_BEFORE_PACKAGE_COST)


def test_mean_profit_difference_between_two_costs_is_the_difference_of_the_costs():
    cheap = run(Config().create_modified_copy(package_cost_per_day=100))
    dear = run(Config().create_modified_copy(package_cost_per_day=900))
    assert cheap.mean_of(ex.PROFIT) - dear.mean_of(ex.PROFIT) == pytest.approx(800)


def test_the_cost_is_taken_from_the_experiment_config_not_from_a_global():
    experiment = ex.make_experiment("CFG", 1, "pilot")
    experiment.add_replications(2)
    assert experiment.config.package_cost_per_day == 550
    for profit, before in zip(experiment.values_of(ex.PROFIT),
                              experiment.values_of(ex.PROFIT_BEFORE_PACKAGE_COST)):
        assert before - profit == 550
