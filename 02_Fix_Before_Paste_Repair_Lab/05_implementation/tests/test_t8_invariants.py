"""Each new invariant of T8 is violated on purpose, so we know it can fire (a check that never
fires proves nothing). Healthy states are in test_simulation_debug.py and test_t8_random_days.py.
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from device import Device
from enums import DeviceSource, DeviceType, FinalStatus, RepairRoute
from test_events_stations_5_7 import new_sim, private_device, store_device


def problems_of(sim):
    with pytest.raises(AssertionError) as info:
        sim.check_invariants()
    return str(info.value)


def test_a_classified_device_in_a_queue_is_reported():
    sim = new_sim()
    device = store_device(sim)
    for worker in sim.stations_by_name["intake"].workers:
        worker.start_serving(store_device(sim), 0.0)
    sim.stations_by_name["intake"].waiting_queue.add_device(device, 0.0)
    device.final_status = FinalStatus.DELIVERED
    assert "classified device" in problems_of(sim)


def test_a_private_device_in_the_shipment_queue_is_reported():
    sim = new_sim()
    device = private_device(sim)
    device.packing_end_time = 5.0
    sim.shipment.waiting_queue.add_device(device, 5.0)
    assert "not a store device" in problems_of(sim)


def test_an_unpacked_device_in_the_shipment_queue_is_reported():
    sim = new_sim()
    sim.shipment.waiting_queue.add_device(store_device(sim), 5.0)
    assert "was not packed" in problems_of(sim)


def test_a_device_in_the_shipment_and_at_a_worker_is_reported_as_two_places():
    sim = new_sim()
    device = store_device(sim)
    device.packing_end_time = 5.0
    sim.shipment.waiting_queue.add_device(device, 5.0)
    sim.stations_by_name["pickup"].workers[0].start_serving(device, 5.0)
    assert "two places" in problems_of(sim)


def test_a_blocked_technician_with_a_free_place_in_the_quality_queue_is_reported():
    sim = new_sim()
    technician = sim.stations_by_name["short_repair"].workers[0]
    device = store_device(sim)
    technician.start_serving(device, 0.0)
    device.repair_end_time = 10.0                         # finished, but nobody released it
    assert "blocked while the quality queue is not full" in problems_of(sim)


def test_a_blocked_technician_while_the_quality_queue_is_full_is_healthy():
    sim = new_sim()
    quality = sim.stations_by_name["quality_check"]
    quality.workers[0].start_serving(store_device(sim), 0.0)
    for _ in range(sim.config.quality_queue_limit):
        quality.waiting_queue.add_device(store_device(sim), 0.0)
    technician = sim.stations_by_name["short_repair"].workers[0]
    device = store_device(sim)
    technician.start_serving(device, 0.0)
    device.repair_end_time = 10.0
    sim.check_invariants()


def test_a_free_worker_next_to_a_waiting_device_is_reported():
    sim = new_sim()
    sim.stations_by_name["packing"].waiting_queue.add_device(store_device(sim), 0.0)
    assert "packing has a free worker and a waiting device" in problems_of(sim)


def test_after_minute_480_a_waiting_device_next_to_a_free_worker_is_allowed():
    sim = new_sim()
    sim.stations_by_name["packing"].waiting_queue.add_device(store_device(sim), 0.0)
    sim.current_time = 480.0
    sim.check_invariants()
