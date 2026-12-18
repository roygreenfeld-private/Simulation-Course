"""T9, steps 7-8 of close_day, and close_day end to end. Hand-computed values (PD-20).

Run: python3 -m pytest test_statistics_steps7_8.py
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from config import Config
from device import Device
from enums import DeviceSource, DeviceType, FinalStatus, RepairRoute
from event_registry import all_event_classes
from run_statistics import SHIPMENT_QUEUE_NAME, Statistics
from simulation import Simulation

DAY_END = 480
D, DL, A, F, NC = (FinalStatus.DELIVERED, FinalStatus.DELIVERED_LATE,
                   FinalStatus.ABANDONED_AT_INTAKE, FinalStatus.FAILED, FinalStatus.NOT_COMPLETED)


@pytest.fixture
def sim():
    simulation = Simulation(Config(), seed=1, event_classes=all_event_classes())
    simulation.prepare_day()
    simulation.statistics = Statistics(simulation.config)
    return simulation


def make(sim, status=None, source=DeviceSource.PRIVATE, route=None, billable=0, started=(),
         blocked=0):
    device = Device(source, DeviceType.SPEAKER, 0.0, False, None)
    sim.register_new_device(device)
    device.repair_route = route
    device.billable_repair_minutes = billable
    device.blocked_minutes = blocked
    device.started_service_station_names = set(started)
    if status is not None:
        device.classify(status)
    return device


def worker_of(sim, station_name, number=1):
    return sim.stations_by_name[station_name].workers[number - 1]


# ---------------- step 7 ----------------

# Two delivered, one late, one failed, none abandoned, one not completed.
def test_status_counts_include_every_status(sim):
    for status in (D, D, DL, F, NC):
        make(sim, status)
    sim.statistics.compute_aggregates(sim, DAY_END)
    assert sim.statistics.status_counts == {D: 2, DL: 1, A: 0, F: 1, NC: 1}


# Blocked minutes 20 + 0 + 437 = 457.
def test_total_blocked_minutes_adds_all_devices(sim):
    for blocked in (20, 0, 437):
        make(sim, D, blocked=blocked)
    sim.statistics.compute_aggregates(sim, DAY_END)
    assert sim.statistics.total_blocked_minutes == 457


# Diagnosis queue: waits 100..150 (50), then one device from 200 (280) -> area 330, 330/480 = 0.6875.
# Shipment queue: one device from 421 -> 59/480.
def test_average_queue_length_per_station_and_shipment(sim):
    queue = sim.stations_by_name["diagnosis"].waiting_queue
    queue.add_device(make(sim, NC), 100)
    queue.take_next_device(150)
    queue.add_device(make(sim, NC), 200)
    sim.shipment.waiting_queue.add_device(make(sim, NC, source=DeviceSource.STORE), 421)
    sim.statistics.complete_queue_areas(sim, DAY_END)
    sim.statistics.compute_aggregates(sim, DAY_END)
    averages = sim.statistics.average_queue_length_by_station
    assert averages["diagnosis"] == pytest.approx(0.6875)
    assert averages[SHIPMENT_QUEUE_NAME] == pytest.approx(59 / 480)
    assert averages["intake"] == 0
    assert len(averages) == 8                      # seven stations + shipment


# Intake: two clerks, busy 120 and 60 -> 180 / (480 * 2) = 0.1875.
# Quality check: one worker busy 240 -> 0.5. Packing: nobody worked -> 0.
def test_utilization_is_busy_minutes_over_480_times_the_workers(sim):
    worker_of(sim, "intake", 1).total_busy_minutes = 120
    worker_of(sim, "intake", 2).total_busy_minutes = 60
    worker_of(sim, "quality_check").total_busy_minutes = 240
    sim.statistics.compute_aggregates(sim, DAY_END)
    utilization = sim.statistics.utilization_by_station
    assert utilization["intake"] == pytest.approx(0.1875)
    assert utilization["quality_check"] == pytest.approx(0.5)
    assert utilization["packing"] == 0
    assert SHIPMENT_QUEUE_NAME not in utilization  # the shipment has no workers


# ---------------- step 8 ----------------

def test_aggregates_refuse_an_unclassified_device(sim):
    make(sim, None)
    with pytest.raises(RuntimeError, match="no final status"):
        sim.statistics.compute_aggregates(sim, DAY_END)


def test_check_passes_when_every_device_has_a_status(sim):
    devices = [make(sim, D), make(sim, NC)]
    sim.statistics.compute_aggregates(sim, DAY_END)
    sim.statistics.check_every_device_classified_once(devices)


def test_check_catches_a_forgotten_device(sim):
    devices = [make(sim, D), make(sim, None)]
    sim.statistics.status_counts = {D: 1}
    with pytest.raises(AssertionError, match="has no final status"):
        sim.statistics.check_every_device_classified_once(devices)


def test_check_catches_counts_that_do_not_add_up(sim):
    devices = [make(sim, D), make(sim, NC)]
    sim.statistics.status_counts = {D: 1, NC: 0}
    with pytest.raises(AssertionError, match="add up to 1"):
        sim.statistics.check_every_device_classified_once(devices)


def test_check_catches_a_device_listed_twice(sim):
    device = make(sim, D)
    sim.statistics.status_counts = {D: 2}
    with pytest.raises(AssertionError, match="more than once"):
        sim.statistics.check_every_device_classified_once([device, device])


# ---------------- close_day end to end ----------------
# State at 480:
#  d1: repairing (short) since 450, billable 0           -> billable 30, NC, penalty 50, costs 60 + 15 = 75
#  d2: blocked at a complex technician, started 3, repair ended 63, billable 60
#                                                         -> blocked 417, NC, penalty 50, costs 120 + 45 = 165
#  d3: delivered on time, short, billable 10, all stations -> revenue 160, costs 20 + 15 + 4 = 39
#  d4: waits in diagnosis since 100, only intake started  -> NC, penalty 50, costs 0
# Totals: revenue 160; costs 4500 + 75 + 165 + 39 + 0 = 4779; penalties 150; blocked 417.
# Counts: D 1, NC 3. Short technician 1 busy 480-450 = 30 -> 30 / 960 = 0.03125.
# Complex technician 1 busy 480-3 = 477 -> 477 / 960 = 0.496875. Diagnosis queue area 380 -> 380/480.
def test_close_day_end_to_end(sim):
    d1 = make(sim, route=RepairRoute.SHORT, started={"intake", "diagnosis", "short_repair"})
    d2 = make(sim, route=RepairRoute.COMPLEX, billable=60,
              started={"intake", "diagnosis", "complex_repair"})
    d3 = make(sim, D, route=RepairRoute.SHORT, billable=10,
              started={"intake", "diagnosis", "short_repair", "quality_check", "packing", "pickup"})
    d4 = make(sim, started={"intake"})
    worker_of(sim, "short_repair").start_serving(d1, 450)
    worker_of(sim, "complex_repair").start_serving(d2, 3)
    d2.repair_end_time = 63
    sim.stations_by_name["diagnosis"].waiting_queue.add_device(d4, 100)

    sim.statistics.close_day(sim)
    stats = sim.statistics

    assert d1.billable_repair_minutes == 30
    assert d2.blocked_minutes == 417 and d2.billable_repair_minutes == 60
    assert [d.final_status for d in (d1, d2, d3, d4)] == [NC, NC, D, NC]
    assert stats.total_revenue == 160
    assert stats.total_costs == 4779
    assert stats.total_penalties == 150
    assert stats.total_blocked_minutes == 417
    assert stats.status_counts == {D: 1, DL: 0, A: 0, F: 0, NC: 3}
    assert stats.utilization_by_station["short_repair"] == pytest.approx(0.03125)
    assert stats.utilization_by_station["complex_repair"] == pytest.approx(0.496875)
    assert stats.average_queue_length_by_station["diagnosis"] == pytest.approx(380 / 480)


# Step 8 inside close_day: a device registered twice must stop the closing.
def test_close_day_stops_when_a_device_is_registered_twice(sim):
    device = make(sim, D)
    sim.all_devices.append(device)
    with pytest.raises(AssertionError, match="more than once"):
        sim.statistics.close_day(sim)


# ---------------- the metrics ----------------

# Same day as the end-to-end test: revenue 160, costs 4779, penalties 150 -> 160 - 4779 - 150 = -4769.
# Delivered on time: 1 of 4 devices -> 0.25.
def test_metrics_of_the_end_to_end_day(sim):
    d1 = make(sim, route=RepairRoute.SHORT, started={"intake", "diagnosis", "short_repair"})
    d2 = make(sim, route=RepairRoute.COMPLEX, billable=60,
              started={"intake", "diagnosis", "complex_repair"})
    make(sim, D, route=RepairRoute.SHORT, billable=10,
         started={"intake", "diagnosis", "short_repair", "quality_check", "packing", "pickup"})
    make(sim, started={"intake"})
    worker_of(sim, "short_repair").start_serving(d1, 450)
    worker_of(sim, "complex_repair").start_serving(d2, 3)
    d2.repair_end_time = 63
    sim.statistics.close_day(sim)
    assert sim.statistics.net_daily_profit() == -4769
    assert sim.statistics.on_time_delivery_rate() == pytest.approx(0.25)


# Option A: the denominator is ALL devices. 1 on time out of 5 (late, abandoned, failed, not
# completed do not count as on time) = 0.2. Option B would have given 1 / 2 = 0.5.
def test_on_time_rate_counts_every_device_in_the_denominator(sim):
    for status in (D, DL, A, F, NC):
        make(sim, status)
    sim.statistics.close_day(sim)
    assert sim.statistics.on_time_delivery_rate() == pytest.approx(0.2)


# A late delivery is not "on time": two late deliveries only -> 0.
def test_late_deliveries_are_not_on_time(sim):
    make(sim, DL)
    make(sim, DL)
    sim.statistics.close_day(sim)
    assert sim.statistics.on_time_delivery_rate() == 0


def test_metrics_need_a_closed_day(sim):
    with pytest.raises(RuntimeError, match="not called yet"):
        sim.statistics.net_daily_profit()
    with pytest.raises(RuntimeError, match="not called yet"):
        sim.statistics.on_time_delivery_rate()


def test_on_time_rate_of_a_day_without_devices_is_undefined(sim):
    sim.statistics.close_day(sim)
    with pytest.raises(ValueError, match="undefined"):
        sim.statistics.on_time_delivery_rate()


# The package cost is not in the profit (Experiment subtracts it).
def test_net_profit_ignores_the_package_cost(sim):
    sim.statistics.config = sim.config.create_modified_copy(package_cost_per_day=500)
    sim.statistics.close_day(sim)
    assert sim.statistics.net_daily_profit() == -4500


# ---------------- Simulation.check_invariants after the closing ----------------

def put_in_diagnosis_queue(sim, status):
    sim.current_time = 480                         # no free-worker rule at 480 and later
    sim.future_event_list.clear()                  # the events before 480 were never run here
    device = make(sim, status)
    sim.stations_by_name["diagnosis"].waiting_queue.waiting_devices.append(device)


def test_a_not_completed_device_may_stay_in_its_queue_after_the_closing(sim):
    put_in_diagnosis_queue(sim, NC)
    sim.check_invariants(after_close=True)         # no error


def test_before_the_closing_a_classified_device_in_a_queue_is_still_an_error(sim):
    put_in_diagnosis_queue(sim, NC)
    with pytest.raises(AssertionError, match="classified device"):
        sim.check_invariants()


@pytest.mark.parametrize("status", [D, DL, A, F])
def test_any_other_classified_device_in_a_queue_is_an_error_even_after_the_closing(sim, status):
    put_in_diagnosis_queue(sim, status)
    with pytest.raises(AssertionError, match="classified device"):
        sim.check_invariants(after_close=True)
