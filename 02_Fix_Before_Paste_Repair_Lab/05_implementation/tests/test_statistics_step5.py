"""T9, step 5 of close_day: every device without a final status becomes NOT_COMPLETED.

Run: python3 -m pytest test_statistics_step5.py
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from config import Config
from device import Device
from enums import DeviceSource, DeviceType, FinalStatus
from event_registry import all_event_classes
from run_statistics import Statistics
from simulation import Simulation


@pytest.fixture
def sim():
    simulation = Simulation(Config(), seed=1, event_classes=all_event_classes())
    simulation.prepare_day()
    simulation.statistics = Statistics(simulation.config)
    return simulation


def registered(sim, source=DeviceSource.PRIVATE, status=None):
    device = Device(source, DeviceType.SPEAKER, 0.0, False, None)
    sim.register_new_device(device)
    if status is not None:
        device.classify(status)
    return device


def test_devices_in_many_places_all_become_not_completed(sim):
    in_queue = registered(sim)
    sim.stations_by_name["diagnosis"].waiting_queue.add_device(in_queue, 100)
    in_service = registered(sim)
    sim.stations_by_name["intake"].workers[0].start_serving(in_service, 450)
    blocked = registered(sim)
    sim.stations_by_name["short_repair"].workers[0].start_serving(blocked, 10)
    blocked.repair_end_time = 40
    waiting_for_vehicle = registered(sim, DeviceSource.STORE)
    waiting_for_vehicle.packing_end_time = 400
    sim.shipment.add_packed_device(waiting_for_vehicle, 400)
    ready_not_collected = registered(sim)          # in no station at all (waiting for its owner)

    sim.statistics.classify_unfinished_devices(sim)

    devices = [in_queue, in_service, blocked, waiting_for_vehicle, ready_not_collected]
    assert all(d.final_status == FinalStatus.NOT_COMPLETED for d in devices)


def test_devices_already_classified_are_not_touched(sim):
    kept = {status: registered(sim, status=status) for status in
            (FinalStatus.DELIVERED, FinalStatus.DELIVERED_LATE,
             FinalStatus.ABANDONED_AT_INTAKE, FinalStatus.FAILED)}
    unfinished = registered(sim)
    sim.statistics.classify_unfinished_devices(sim)
    for status, device in kept.items():
        assert device.final_status == status
    assert unfinished.final_status == FinalStatus.NOT_COMPLETED


def test_a_store_device_waiting_for_intake_is_not_completed(sim):
    store_device = registered(sim, DeviceSource.STORE)
    sim.stations_by_name["intake"].waiting_queue.add_device(store_device, 390)
    sim.statistics.classify_unfinished_devices(sim)
    assert store_device.final_status == FinalStatus.NOT_COMPLETED


def test_no_devices_is_fine(sim):
    sim.statistics.classify_unfinished_devices(sim)
    assert sim.all_devices == []
