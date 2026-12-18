"""T9: full random days with the real events AND the real close_day.

Closes T6: trace on, invariants after every event, and check_invariants(after_close=True)
after the closing. A random day has no hand-computed value, so these tests check relations
that must hold for every day: every device classified once, the money identities, bounds of
the averages, and that the same seed gives the same day.
Run: python3 -m pytest test_statistics_full_days.py
"""
import functools
import os
import random
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from enums import FinalStatus
from event_registry import all_event_classes
from run_statistics import SHIPMENT_QUEUE_NAME, Statistics
from sampling_algorithms import SamplingAlgorithms
from simulation import Simulation
from test_t8_random_days import CONFIGURATIONS, configuration

SEEDS = range(10)


def run_closed_day(config, seed):
    simulation = Simulation(config, seed=seed,
                            sampling_algorithms=SamplingAlgorithms(config, random.Random(seed)),
                            event_classes=all_event_classes(), trace=True, check_each_event=True)
    simulation.prepare_day()
    simulation.statistics = Statistics(config)
    simulation.run_until_day_end()
    simulation.check_invariants(after_close=True)
    return simulation


@functools.lru_cache(maxsize=None)
def closed_day(name, seed):
    """One closed day per (configuration, seed), shared by the tests (they only read it)."""
    return run_closed_day(configuration(name), seed)


@pytest.mark.parametrize("name", CONFIGURATIONS)
def test_every_device_is_classified_exactly_once_and_counts_add_up(name):
    config = configuration(name)
    for seed in SEEDS:
        sim = closed_day(name, seed)
        assert all(isinstance(d.final_status, FinalStatus) for d in sim.all_devices)
        assert sum(sim.statistics.status_counts.values()) == len(sim.all_devices) > 0
        assert sim.trace_lines                                   # the trace was recorded


@pytest.mark.parametrize("name", CONFIGURATIONS)
def test_money_identities(name):
    config = configuration(name)
    for seed in SEEDS:
        sim = closed_day(name, seed)
        stats, devices = sim.statistics, sim.all_devices
        delivered = [d for d in devices if d.final_status in
                     (FinalStatus.DELIVERED, FinalStatus.DELIVERED_LATE)]
        assert stats.total_revenue == sum(d.revenue(config) for d in delivered)
        assert stats.total_costs >= config.fixed_cost_per_day
        late = stats.status_counts[FinalStatus.DELIVERED_LATE]
        expected_penalties = (config.penalty_late * late
                              + config.penalty_failed * stats.status_counts[FinalStatus.FAILED]
                              + config.penalty_abandoned_at_intake
                              * stats.status_counts[FinalStatus.ABANDONED_AT_INTAKE]
                              + config.penalty_not_completed * sum(
                                  1 for d in devices if d.final_status == FinalStatus.NOT_COMPLETED
                                  and "intake" in d.started_service_station_names))
        assert stats.total_penalties == expected_penalties
        assert all(d.billable_repair_minutes >= 0 and d.blocked_minutes >= 0 for d in devices)


@pytest.mark.parametrize("name", CONFIGURATIONS)
def test_averages_and_utilization_stay_in_their_bounds(name):
    config = configuration(name)
    for seed in SEEDS:
        stats = closed_day(name, seed).statistics
        assert set(stats.average_queue_length_by_station) == set(stats.utilization_by_station) | {SHIPMENT_QUEUE_NAME}
        assert all(v >= 0 for v in stats.average_queue_length_by_station.values())
        assert all(0 <= v <= 1 + 1e-9 for v in stats.utilization_by_station.values())
        # the quality queue holds at most the limit, so its average cannot exceed it
        assert stats.average_queue_length_by_station["quality_check"] <= config.quality_queue_limit
        assert stats.total_blocked_minutes >= 0


def test_the_same_seed_gives_the_same_day():
    config = configuration("current")
    first = closed_day("current", 7).statistics
    second = run_closed_day(config, 7).statistics     # a fresh run, not the cached one
    assert (first.total_revenue, first.total_costs, first.total_penalties) == \
           (second.total_revenue, second.total_costs, second.total_penalties)
    assert first.status_counts == second.status_counts
    assert first.utilization_by_station == second.utilization_by_station
