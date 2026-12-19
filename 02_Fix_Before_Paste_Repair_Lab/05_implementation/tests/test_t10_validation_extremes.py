"""T10 validation (A-37, part b): extreme-condition tests on full random days.

Each test pushes one parameter to an extreme where the right answer is known without
the simulation. If the model breaks one of these, it does not represent the lab, even if
every hand-computed scenario passes. Real samplers and real events; seeds 0..9.

  V-1 no arrivals at all            -> no devices, profit exactly -4,500, nothing busy
  V-2 quality queue without limit   -> no technician is ever blocked (0 blocked minutes)
  V-3 failure probabilities 0       -> no FAILED device and no repeat repair
  V-4 30 workers at every station   -> nobody abandons, nobody is blocked, and every device
                                       that arrived by minute 240 is finished by 480
Run: python3 -m pytest test_t10_validation_extremes.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from config import Config
from enums import FinalStatus, RepairRoute
from event_registry import all_event_classes
from run_statistics import Statistics
from simulation import Simulation

SEEDS = range(10)


def run_day(config, seed):
    simulation = Simulation(config, seed=seed, event_classes=all_event_classes(),
                            check_each_event=True)
    simulation.prepare_day()
    simulation.statistics = Statistics(config)
    simulation.run_until_day_end()
    simulation.check_invariants(after_close=True)
    return simulation


def test_v1_a_day_without_arrivals_costs_exactly_the_fixed_cost():
    # mean inter-arrival 1e12 minutes: P(an arrival before 420) ~ 4e-10
    config = Config().create_modified_copy(private_arrival_segments=[(0, 420, 1e12)],
                                           store_box_times=[])
    for seed in SEEDS:
        sim = run_day(config, seed)
        stats = sim.statistics
        assert sim.all_devices == []
        assert stats.net_daily_profit() == -config.fixed_cost_per_day
        assert all(value == 0 for value in stats.utilization_by_station.values())
        assert stats.total_blocked_minutes == 0


def test_v2_without_a_quality_queue_limit_nobody_is_blocked():
    config = Config().create_modified_copy(quality_queue_limit=10_000)
    for seed in SEEDS:
        sim = run_day(config, seed)
        assert sim.statistics.total_blocked_minutes == 0
        assert all(d.blocked_minutes == 0 for d in sim.all_devices)


def test_v3_without_failures_nothing_is_repaired_twice_or_recycled():
    config = Config().create_modified_copy(
        first_failure_probability_by_route={RepairRoute.SHORT: 0.0, RepairRoute.COMPLEX: 0.0},
        second_failure_probability=0.0)
    for seed in SEEDS:
        sim = run_day(config, seed)
        assert sim.statistics.status_counts[FinalStatus.FAILED] == 0
        assert all(d.failed_inspections_count == 0 for d in sim.all_devices)


def test_v4_with_ample_staff_early_devices_are_always_finished():
    base = Config()
    config = base.create_modified_copy(
        workers_per_station={name: 30 for name in base.workers_per_station})
    for seed in SEEDS:
        sim = run_day(config, seed)
        stats = sim.statistics
        assert stats.status_counts[FinalStatus.ABANDONED_AT_INTAKE] == 0
        assert stats.total_blocked_minutes == 0
        for device in sim.all_devices:
            if device.arrival_time <= 240:
                assert device.final_status != FinalStatus.NOT_COMPLETED, device
