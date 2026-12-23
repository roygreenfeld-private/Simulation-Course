"""T13, step 3: full random days with package Configs (the first time the simulation runs them).

Step 2 only checked that a Config is built correctly. Here the SIMULATION runs with it, and after
EVERY event the structural invariants and the conservation law of devices are checked (the same
checks as T8), and after the closing the day-end invariants. Nothing is changed in src/.

Run: python3 -m pytest test_package_days.py
"""
import itertools
import os
import random
import statistics
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "05_implementation", "src"))
sys.path.insert(0, os.path.join(HERE, "..", "05_implementation", "tests"))   # test-only helper

import packages
from config import Config
from conservation import ConservationCheckedSimulation
from event_registry import all_event_classes
from run_statistics import Statistics
from simulation import Simulation
from sampling_algorithms import SamplingAlgorithms

IMPLEMENTED = sorted(letter for letter, item in packages.IMPROVEMENTS.items() if item["implemented"])

# Every pair of implemented improvements (21 pairs: each improvement appears in 6 of them),
# plus bigger packages, among them the most expensive allowed one (900) and the T11 example.
PAIRS = ["".join(pair) for pair in itertools.combinations(IMPLEMENTED, 2)]
BIGGER = ["CFG", "ABEG", "ABDE", "CDEF", "ACDFG"]
PACKAGES = PAIRS + BIGGER


def run_day(config, seed):
    sampling = SamplingAlgorithms(config, random.Random(seed))
    simulation = ConservationCheckedSimulation(
        config, seed=seed, sampling_algorithms=sampling, event_classes=all_event_classes(),
        check_each_event=True)
    simulation.prepare_day()
    simulation.statistics = Statistics(config)
    simulation.run_until_day_end()          # the invariants run after every event, then close_day
    return simulation


@pytest.mark.parametrize("letters", PACKAGES)
def test_package_days_keep_every_invariant(letters):
    config = packages.build_package_config(Config(), letters)
    for seed in range(8):
        simulation = run_day(config, seed)
        # After the closing, only the day-end invariants of Simulation apply: the conservation
        # law is a rule for the time between events, and NOT_COMPLETED devices stay in place (PD-30)
        Simulation.check_invariants(simulation, after_close=True)
        statistics_of_day = simulation.statistics
        # every device is classified exactly once: the counts add up to the devices of the day
        assert sum(statistics_of_day.status_counts.values()) == len(simulation.all_devices)


def test_all_pairs_are_valid_packages_and_nothing_is_skipped():
    assert len(PAIRS) == 21
    for letters in PACKAGES:
        assert packages.package_cost(letters) <= packages.MAX_DAILY_COST


# ---- the day really runs with the package parameters (not with the base ones)

def test_the_stations_are_built_from_the_package_config():
    config = packages.build_package_config(Config(), "ABC")
    simulation = ConservationCheckedSimulation(config, seed=1, event_classes=all_event_classes())
    simulation.prepare_day()
    assert len(simulation.stations_by_name["short_repair"].workers) == 3
    assert len(simulation.stations_by_name["complex_repair"].workers) == 3
    assert len(simulation.stations_by_name["quality_check"].workers) == 2


def test_quality_queue_limit_of_package_d_reaches_the_queue():
    config = packages.build_package_config(Config(), "DE")
    simulation = ConservationCheckedSimulation(config, seed=1, event_classes=all_event_classes())
    simulation.prepare_day()
    assert simulation.stations_by_name["quality_check"].waiting_queue.max_waiting_devices == 12


# ---- the T11 hypotheses, as measured on fixed seeds (deterministic)

def mean_over_days(config, measure, days=30, first_seed=6000):
    values = []
    for seed in range(first_seed, first_seed + days):
        simulation = run_day(config, seed)
        values.append(measure(simulation.statistics))
    return statistics.mean(values)


def test_more_technicians_only_increase_blocking_t11_hypothesis():
    """T11: A+B add technicians, but the quality check (rho 1.9) stays the bottleneck, so the
    extra flow turns into blocking. Measured: about 929 against 162 minutes per day."""
    base = Config()
    blocked = lambda s: s.total_blocked_minutes
    current = mean_over_days(base, blocked)
    technicians = mean_over_days(packages.build_package_config(base, "AB"), blocked)
    assert technicians > 2 * current


def test_an_extra_inspector_removes_the_blocking_and_raises_on_time_delivery():
    base = Config()
    package = packages.build_package_config(base, "CFG")
    blocked = lambda s: s.total_blocked_minutes
    on_time = lambda s: s.on_time_delivery_rate()
    assert mean_over_days(package, blocked) < 0.1 * mean_over_days(base, blocked)
    assert mean_over_days(package, on_time) > mean_over_days(base, on_time) + 0.15
