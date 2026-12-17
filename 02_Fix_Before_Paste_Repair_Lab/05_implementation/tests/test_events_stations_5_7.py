"""Unit tests of the events of stations 5-7 with a hand-built state (T8).

Each test sets one state, calls ONE event (process_event) and checks the effect, so a failure
points to a single event. Hand calculations are in T8_test_scenarios.md (T-15, T-17).
Run: python3 -m pytest test_events_stations_5_7.py
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from config import Config
from customer import Customer
from device import Device
from enums import DeviceSource, DeviceType, FinalStatus, RepairRoute
from event_registry import all_event_classes
from events_stations_5_7 import (PackingEndEvent, PickupArrivalEvent, PickupPatienceExpiryEvent,
                                 ShipmentDepartureEvent)
from fake_sampling import FakeSampling
from simulation import Simulation


def new_sim(config=None, **fake):
    config = config or Config().create_modified_copy(store_box_times=[], shipment_departure_times=[])
    sim = Simulation(config, 0, sampling_algorithms=FakeSampling(config, **fake),
                     event_classes=all_event_classes())
    sim.prepare_day()
    return sim


def private_device(sim, arrival=1.0):
    device = Device(DeviceSource.PRIVATE, DeviceType.SPEAKER, arrival, False, Customer(20))
    sim.register_new_device(device)
    device.repair_route = RepairRoute.SHORT
    return device


def store_device(sim, arrival=1.0):
    device = Device(DeviceSource.STORE, DeviceType.SPEAKER, arrival, False, None)
    sim.register_new_device(device)
    device.repair_route = RepairRoute.SHORT
    return device


def fire(sim, event):
    """Process one event at its own time, like the main loop does."""
    sim.current_time = event.event_time
    event.process_event(sim)


def scheduled(sim, event_name):
    return [e for e in sim.future_event_list if type(e).__name__ == event_name]


# ---------------- PackingEndEvent ----------------

def test_packing_end_of_a_private_device_schedules_the_owner_and_not_the_shipment():
    sim = new_sim(pickup_arrival_delay=12.0)
    device = private_device(sim)
    sim.current_time = 30.0
    assert PackingEndEvent(30.0, None, None).hand_over_device(sim, device) is True
    assert device.packing_end_time == 30.0
    arrivals = scheduled(sim, "PickupArrivalEvent")
    assert [e.event_time for e in arrivals] == [42.0] and arrivals[0].device is device
    assert sim.shipment.waiting_queue.is_empty()


def test_packing_end_of_a_store_device_waits_for_the_vehicle():
    sim = new_sim()
    device = store_device(sim)
    sim.current_time = 30.0
    assert PackingEndEvent(30.0, None, None).hand_over_device(sim, device) is True
    assert list(sim.shipment.waiting_queue.waiting_devices) == [device]
    assert scheduled(sim, "PickupArrivalEvent") == []
    assert device.final_status is None


# ---------------- pickup ----------------

def test_pickup_arrival_to_a_busy_clerk_queues_and_schedules_the_expiry_of_this_visit():
    sim = new_sim()
    pickup = sim.stations_by_name["pickup"]
    pickup.workers[0].start_serving(private_device(sim), 0.0)       # the clerk is busy
    device = private_device(sim)
    fire(sim, PickupArrivalEvent(40.0, device))
    assert list(pickup.waiting_queue.waiting_devices) == [device]
    expiry = scheduled(sim, "PickupPatienceExpiryEvent")
    assert [(e.event_time, e.visit_token) for e in expiry] == [(55.0, 1)]


def test_pickup_arrival_to_a_free_clerk_starts_the_service_at_once():
    sim = new_sim(pickup_service=7.0)
    device = private_device(sim)
    fire(sim, PickupArrivalEvent(40.0, device))
    assert sim.stations_by_name["pickup"].workers[0].current_device is device
    assert [e.event_time for e in scheduled(sim, "PickupServiceEndEvent")] == [47.0]


def test_a_classified_device_cannot_arrive_for_pickup():
    sim = new_sim()
    device = private_device(sim)
    device.final_status = FinalStatus.DELIVERED
    with pytest.raises(RuntimeError):
        fire(sim, PickupArrivalEvent(40.0, device))


def test_expiry_of_a_waiting_customer_removes_him_and_schedules_the_return_30_later():
    sim = new_sim()
    pickup = sim.stations_by_name["pickup"]
    pickup.workers[0].start_serving(private_device(sim), 0.0)
    device = private_device(sim)
    fire(sim, PickupArrivalEvent(40.0, device))
    fire(sim, scheduled(sim, "PickupPatienceExpiryEvent")[0])
    assert pickup.waiting_queue.is_empty()
    assert device.final_status is None                        # leaving is not a penalty
    assert [e.event_time for e in scheduled(sim, "PickupArrivalEvent")] == [85.0]


def test_expiry_with_an_old_visit_token_does_nothing_even_if_the_customer_waits_again():
    sim = new_sim()
    pickup = sim.stations_by_name["pickup"]
    pickup.workers[0].start_serving(private_device(sim), 0.0)
    device = private_device(sim)
    fire(sim, PickupArrivalEvent(40.0, device))               # visit 1
    old_expiry = scheduled(sim, "PickupPatienceExpiryEvent")[0]
    pickup.waiting_queue.remove_device(device, 41.0)          # leaves; returns as visit 2
    fire(sim, PickupArrivalEvent(70.0, device))
    assert list(pickup.waiting_queue.waiting_devices) == [device]
    fire(sim, PickupPatienceExpiryEvent(55.0, device, old_expiry.visit_token))
    assert list(pickup.waiting_queue.waiting_devices) == [device]   # the new visit is untouched


def test_expiry_after_the_service_started_is_stale():
    sim = new_sim(pickup_service=30.0)
    device = private_device(sim)
    fire(sim, PickupArrivalEvent(40.0, device))               # served at once
    before = len(sim.future_event_list)
    fire(sim, scheduled(sim, "PickupPatienceExpiryEvent")[0])
    assert len(sim.future_event_list) == before
    assert sim.stations_by_name["pickup"].workers[0].current_device is device


def test_tie_between_a_return_and_an_arrival_is_resolved_by_the_creation_order():
    """T-15: two pickup arrivals at the same minute, both with priority 1: the earlier created first."""
    sim = new_sim()
    first, second = private_device(sim), private_device(sim)
    sim.schedule_event(PickupArrivalEvent(50.0, second))
    sim.schedule_event(PickupArrivalEvent(50.0, first))
    import heapq
    order = [heapq.heappop(sim.future_event_list).device for _ in range(2)]
    assert order == [second, first]


def test_service_end_before_expiry_in_the_same_minute():
    """Service end (priority 0) is processed before the expiry (3): the customer is not lost."""
    classes = all_event_classes()
    assert classes["pickup"].same_time_priority < classes["pickup_patience_expiry"].same_time_priority


# ---------------- classification and shipment ----------------

def test_a_device_cannot_be_classified_twice():
    sim = new_sim()
    device = store_device(sim)
    sim.current_time = 10.0
    device.classify_as_delivered(sim.current_time, sim.config)
    with pytest.raises(RuntimeError):
        device.classify_as_delivered(sim.current_time, sim.config)
    with pytest.raises(RuntimeError):
        device.classify(FinalStatus.FAILED)       # every status goes through the same guard


def test_delivery_exactly_at_the_deadline_is_not_late_and_one_minute_later_is():
    sim = new_sim()
    on_time, late = store_device(sim, 0.0), store_device(sim, 0.0)
    sim.current_time = 240.0                                  # the store commitment is 240
    on_time.classify_as_delivered(sim.current_time, sim.config)
    sim.current_time = 241.0
    late.classify_as_delivered(sim.current_time, sim.config)
    assert on_time.final_status == FinalStatus.DELIVERED
    assert late.final_status == FinalStatus.DELIVERED_LATE


def test_departure_with_an_empty_shipment_does_nothing():
    sim = new_sim()
    fire(sim, ShipmentDepartureEvent(60.0))
    assert sim.shipment.waiting_queue.is_empty()


def test_departure_classifies_exactly_the_loaded_devices():
    sim = new_sim()
    fits = [store_device(sim, 0.0) for _ in range(9)]
    for device in fits:
        device.packing_end_time = 5.0
        sim.shipment.add_packed_device(device, 5.0)
    fire(sim, ShipmentDepartureEvent(60.0))
    statuses = [d.final_status for d in fits]
    assert statuses[:8] == [FinalStatus.DELIVERED] * 8 and statuses[8] is None   # 8 units, speakers
    assert list(sim.shipment.waiting_queue.waiting_devices) == [fits[8]]
