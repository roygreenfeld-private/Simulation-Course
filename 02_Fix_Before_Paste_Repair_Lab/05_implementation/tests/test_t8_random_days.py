"""Full random days with the real events (T8): the structural invariants and the conservation
law of devices hold after EVERY event, for many seeds and for package-like configurations.

This is not a check of the results (no hand-computed value exists for a random day); it checks
that no event loses, duplicates or double-classifies a device, that no technician stays blocked
without reason and that nothing is left in a place that the day-end rule forbids.
Run: python3 -m pytest test_t8_random_days.py
"""
import os
import random
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from config import Config
from run_statistics import Statistics
from conservation import ConservationCheckedSimulation
from enums import FinalStatus
from event_registry import all_event_classes
from sampling_algorithms import SamplingAlgorithms


def configuration(name):
    base = Config()
    workers = dict(base.workers_per_station)
    if name == "current":
        return base
    if name == "tiny_quality_queue":                    # blocking all the time
        return base.create_modified_copy(quality_queue_limit=1)
    if name == "quality_queue_12_and_two_inspectors":   # packages D and C
        workers["quality_check"] = 2
        return base.create_modified_copy(quality_queue_limit=12, workers_per_station=workers)
    if name == "shipment_every_30":                     # package E
        return base.create_modified_copy(shipment_departure_times=list(range(30, 481, 30)))
    if name == "fast_mode_and_training":                # package F + G
        return base.create_modified_copy(
            short_repair_duration_factor=0.8,
            first_failure_probability_by_route={r: 0.15 if r.name == "SHORT" else 0.10
                                                for r in base.first_failure_probability_by_route})
    raise ValueError(name)


CONFIGURATIONS = ("current", "tiny_quality_queue", "quality_queue_12_and_two_inspectors",
                  "shipment_every_30", "fast_mode_and_training")
# package H (urgent priority) has no queue class yet (T4 decision 20): add it here when it is built


def run_day(config, seed):
    sampling = SamplingAlgorithms(config, random.Random(seed))
    simulation = ConservationCheckedSimulation(
        config, seed=seed, sampling_algorithms=sampling, event_classes=all_event_classes(),
        check_each_event=True)
    simulation.prepare_day()
    simulation.statistics = Statistics(config)
    simulation.run_until_day_end()
    return simulation


@pytest.mark.parametrize("name", CONFIGURATIONS)
def test_random_days_keep_every_invariant_after_every_event(name):
    config = configuration(name)
    for seed in range(20):
        simulation = run_day(config, seed)
        assert len(simulation.all_devices) > 0


@pytest.mark.parametrize("name", CONFIGURATIONS)
def test_classification_is_consistent_with_the_device_history(name):
    config = configuration(name)
    for seed in range(15):
        simulation = run_day(config, seed)
        for device in simulation.all_devices:
            status = device.final_status
            if status in (FinalStatus.DELIVERED, FinalStatus.DELIVERED_LATE):
                assert device.packing_end_time is not None
                assert device.failed_inspections_count <= 1
            if status == FinalStatus.FAILED:
                assert device.failed_inspections_count == 2
            assert device.blocked_minutes >= 0


def test_shipment_queue_holds_only_unshipped_store_devices_at_day_end():
    config = configuration("current")
    for seed in range(15):
        simulation = run_day(config, seed)
        for device in simulation.shipment.waiting_queue.waiting_devices:
            assert device.final_status == FinalStatus.NOT_COMPLETED   # unshipped at closing
