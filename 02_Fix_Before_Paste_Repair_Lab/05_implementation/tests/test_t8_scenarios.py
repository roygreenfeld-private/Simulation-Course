"""The scenarios of T8 (stations 5-7 and shipments) and the quality-check contract of T7.

Expected values were computed by hand BEFORE the code (PD-20): see T8_test_scenarios.md
(T-12 to T-18) and T7_test_scenarios.md (T-9, T-10a, T-10b, T-11a, T-11b). Every scenario
runs on the real engine with the real event classes, check_each_event=True (the structural
invariants after every event), and FakeSampling for the fixed durations and choices.
Run: python3 -m pytest test_t8_scenarios.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from config import Config
from enums import DeviceType, FinalStatus, RepairRoute
from event_registry import all_event_classes
from fake_sampling import FakeSampling
from run_statistics import Statistics
from simulation import Simulation
from conservation import ConservationCheckedSimulation


def run_scenario(store_box_times=(), workers=None, quality_queue_limit=6,
                 departures=(), config_changes=None, **fake):
    workers_per_station = dict(Config().workers_per_station)
    workers_per_station.update(workers or {})
    changes = dict(store_box_times=list(store_box_times), shipment_departure_times=list(departures),
                   workers_per_station=workers_per_station, quality_queue_limit=quality_queue_limit)
    changes.update(config_changes or {})
    config = Config().create_modified_copy(**changes)
    sampling = FakeSampling(config, **fake)
    simulation = ConservationCheckedSimulation(
        config, seed=0, sampling_algorithms=sampling, event_classes=all_event_classes(),
        trace=True, check_each_event=True)
    simulation.prepare_day()
    simulation.statistics = Statistics(config)
    simulation.run_until_day_end()
    return simulation


def station(simulation, name):
    return simulation.stations_by_name[name]


def device(simulation, serial):
    return simulation.all_devices[serial - 1]


def processed(simulation, event_name):
    return sum(1 for line in simulation.trace_lines if f" {event_name}(" in line)


def in_event_list(simulation, event_name):
    return [e for e in simulation.future_event_list if type(e).__name__ == event_name]


def serials(devices):
    return [d.serial_number for d in devices]


# ============ quality-check contract (T7_test_scenarios.md: T-9, T-10, T-11) ============

def test_t9_blocked_technician_released_and_break_starts_after_release():
    sim = run_scenario(workers={"short_repair": 1}, quality_queue_limit=3,
                       arrival_times=[1, 2, 3, 4, 5, 6, 7], intake=1.0, diagnosis=1.0,
                       short_repair=10.0, quality=35.0)
    technician = station(sim, "short_repair").workers[0]
    assert technician.current_device is None and not technician.is_on_break
    assert technician.repairs_since_last_break == 1
    assert technician.total_busy_minutes == 105       # [3,83] + [93,118]; the break is not counted
    d6, d7 = device(sim, 6), device(sim, 7)
    assert (d6.repair_end_time, d6.billable_repair_minutes, d6.blocked_minutes) == (63, 10, 20)
    assert (d7.repair_end_time, d7.billable_repair_minutes, d7.blocked_minutes) == (103, 10, 15)
    assert processed(sim, "TechnicianBreakEndEvent") == 1
    # entry order to the inspector: 1..7. Device 1 is at the packer, the rest wait in order.
    assert station(sim, "packing").workers[0].current_device is device(sim, 1)
    assert serials(station(sim, "packing").waiting_queue.waiting_devices) == [2, 3, 4, 5, 6, 7]


def test_t10a_first_failure_full_repeat_repair():
    sim = run_scenario(workers={"short_repair": 1}, arrival_times=[1], intake=1.0,
                       diagnosis=1.0, short_repair=10.0, quality=5.0,
                       inspection_failures=[True, False])
    d = device(sim, 1)
    assert d.failed_inspections_count == 1
    assert d.repair_end_time == 24
    assert d.billable_repair_minutes == 16            # 10 + 0.6 * 10
    assert sim.sampling_algorithms.inspection_calls == [(1, RepairRoute.SHORT),
                                                        (2, RepairRoute.SHORT)]
    technician = station(sim, "short_repair").workers[0]
    assert technician.repairs_since_last_break == 2
    assert technician.total_busy_minutes == 16 and technician.is_free()
    assert station(sim, "packing").workers[0].current_device is d     # packing from 29
    assert d.final_status == FinalStatus.NOT_COMPLETED
    assert [n for n in d.started_service_station_names if n.endswith("repair")] == ["short_repair"]


def test_t10b_second_failure_is_recycled_without_packing():
    sim = run_scenario(workers={"short_repair": 1}, arrival_times=[1], intake=1.0,
                       diagnosis=1.0, short_repair=10.0, quality=5.0,
                       inspection_failures=[True, True])
    d = device(sim, 1)
    assert d.final_status == FinalStatus.FAILED
    assert d.failed_inspections_count == 2
    assert "packing" not in d.started_service_station_names
    assert station(sim, "packing").waiting_queue.is_empty()
    assert station(sim, "packing").workers[0].is_free()
    assert station(sim, "quality_check").workers[0].total_busy_minutes == 10


def test_t11a_blocked_release_crosses_both_repair_stations():
    sim = run_scenario(workers={"short_repair": 1, "complex_repair": 1}, quality_queue_limit=1,
                       arrival_times=[1, 2, 3, 4], intake=1.0, diagnosis=1.0,
                       short_repair=10.0, complex_repair=20.0, quality=40.0,
                       routes={4: RepairRoute.COMPLEX})
    d1, d2, d3, d4 = (device(sim, k) for k in (1, 2, 3, 4))
    assert (d4.blocked_minutes, d3.blocked_minutes, d1.blocked_minutes, d2.blocked_minutes) == \
        (27, 60, 0, 0)                                 # 4 (complex, ended 26) before 3 (short, 33)
    # order of the inspections: 1, 2, 4, 3; the packer holds 1, the others wait in that order
    assert station(sim, "packing").workers[0].current_device is d1
    assert serials(station(sim, "packing").waiting_queue.waiting_devices) == [2, 4, 3]
    short, = station(sim, "short_repair").workers
    complex_, = station(sim, "complex_repair").workers
    assert (short.repairs_since_last_break, short.total_busy_minutes) == (3, 90)
    assert (complex_.repairs_since_last_break, complex_.total_busy_minutes) == (1, 47)
    assert short.is_free() and complex_.is_free()
    assert station(sim, "quality_check").workers[0].total_busy_minutes == 160
    assert processed(sim, "TechnicianBreakEndEvent") == 0


def test_t11b_failed_device_waits_while_its_only_technician_is_blocked():
    sim = run_scenario(workers={"short_repair": 1}, quality_queue_limit=1,
                       arrival_times=[1, 2, 3], intake=1.0, diagnosis=1.0, short_repair=10.0,
                       quality=40.0, inspection_failures=[True, False, False, False])
    d1, d2, d3 = (device(sim, k) for k in (1, 2, 3))
    assert d1.failed_inspections_count == 1
    assert (d1.billable_repair_minutes, d1.blocked_minutes, d1.repair_end_time) == (16, 34, 59)
    assert (d3.blocked_minutes, d2.blocked_minutes) == (20, 0)
    technician = station(sim, "short_repair").workers[0]
    assert technician.repairs_since_last_break == 4   # the repeat repair counts
    assert technician.total_busy_minutes == 90 and technician.is_free()
    assert sim.sampling_algorithms.inspection_calls == [
        (1, RepairRoute.SHORT), (1, RepairRoute.SHORT), (1, RepairRoute.SHORT),
        (2, RepairRoute.SHORT)]
    assert station(sim, "quality_check").workers[0].total_busy_minutes == 160
    assert station(sim, "packing").workers[0].current_device is d2
    assert serials(station(sim, "packing").waiting_queue.waiting_devices) == [3, 1]


# ============ T-12: two failures on the complex route ============

def test_t12_complex_route_failures():
    sim = run_scenario(arrival_times=[1], intake=1.0, diagnosis=1.0, complex_repair=20.0,
                       quality=5.0, routes={1: RepairRoute.COMPLEX},
                       inspection_failures=[True, True])
    d = device(sim, 1)
    assert sim.sampling_algorithms.inspection_calls == [(1, RepairRoute.COMPLEX),
                                                        (2, RepairRoute.COMPLEX)]
    assert d.final_status == FinalStatus.FAILED and d.failed_inspections_count == 2
    assert d.billable_repair_minutes == 32 and d.repair_end_time == 40   # 20 + 0.6 * 20
    technician = station(sim, "complex_repair").workers[0]
    assert (technician.repairs_since_last_break, technician.total_busy_minutes) == (2, 32)
    assert "packing" not in d.started_service_station_names
    assert sorted(n for n in d.started_service_station_names if "repair" in n) == ["complex_repair"]


# ============ T-13: a private customer from arrival to delivery ============

def test_t13_private_device_full_route_to_delivery():
    sim = run_scenario(arrival_times=[1], intake=1.0, diagnosis=1.0, short_repair=10.0,
                       quality=5.0, packing=3.0, pickup_arrival_delay=10.0, pickup_service=2.0)
    d = device(sim, 1)
    assert d.packing_end_time == 21
    assert d.final_status == FinalStatus.DELIVERED
    assert d.started_service_station_names == {"intake", "diagnosis", "short_repair",
                                               "quality_check", "packing", "pickup"}
    assert station(sim, "packing").workers[0].total_busy_minutes == 3
    assert station(sim, "pickup").workers[0].total_busy_minutes == 2
    assert station(sim, "pickup").waiting_queue.queue_length_time_area == 0
    assert d.customer.current_visit_token == 1


# ============ T-14: the customer leaves after 15 minutes, returns after 30 ============

def pickup_scenario(**changes):
    config_changes = changes.pop("config_changes", None)
    return run_scenario(arrival_times=[1, 3], intake=1.0, diagnosis=1.0, short_repair=10.0,
                        quality=5.0, packing=3.0, pickup_arrival_delay=10.0,
                        pickup_service=25.0, config_changes=config_changes, **changes)


def test_t14_pickup_leave_and_return_with_a_new_visit():
    sim = pickup_scenario()
    a, b = device(sim, 1), device(sim, 2)
    assert a.final_status == FinalStatus.DELIVERED and b.final_status == FinalStatus.DELIVERED
    assert (a.customer.current_visit_token, b.customer.current_visit_token) == (1, 2)
    assert processed(sim, "PickupArrivalEvent") == 3
    assert processed(sim, "PickupPatienceExpiryEvent") == 3   # A's and B's second are stale
    clerk = station(sim, "pickup").workers[0]
    assert clerk.total_busy_minutes == 50
    assert station(sim, "pickup").waiting_queue.queue_length_time_area == 15   # B in [36, 51]


def test_t14_while_away_the_device_is_in_no_station_and_a_return_is_scheduled():
    sim = pickup_scenario(config_changes={"day_end_minutes": 60})
    a, b = device(sim, 1), device(sim, 2)
    # A is served in [31, 56] and delivered; B left at 51 and returns at 81 (after the cut-off)
    assert a.final_status == FinalStatus.DELIVERED
    assert station(sim, "pickup").workers[0].current_device is None
    assert b.final_status == FinalStatus.NOT_COMPLETED
    assert station(sim, "pickup").waiting_queue.is_empty()
    returns = [e for e in in_event_list(sim, "PickupArrivalEvent") if e.device is b]
    assert [e.event_time for e in returns] == [81]


# ============ T-16: shipment loading with skipping ============

def shipment_scenario(**changes):
    return run_scenario(store_box_times=[30], box_size=3, intake=1.0, diagnosis=1.0,
                        short_repair=10.0, quality=5.0, packing=3.0,
                        departures=[60, 300],
                        config_changes={"shipment_capacity_units": 3},
                        device_types_by_serial={1: DeviceType.PROJECTOR, 2: DeviceType.PROJECTOR},
                        **changes)


def test_t16_skip_exact_departure_minute_and_late_delivery():
    sim = shipment_scenario()
    d1, d2, d3 = (device(sim, k) for k in (1, 2, 3))
    assert (d1.packing_end_time, d2.packing_end_time, d3.packing_end_time) == (50, 55, 60)
    assert d1.final_status == FinalStatus.DELIVERED
    assert d3.final_status == FinalStatus.DELIVERED   # packed exactly at 60, still loaded at 60
    assert d2.final_status == FinalStatus.DELIVERED_LATE   # skipped at 60, loaded at 300 > 270
    assert sim.shipment.waiting_queue.is_empty()
    assert sim.shipment.waiting_queue.queue_length_time_area == 255
    assert station(sim, "packing").workers[0].total_busy_minutes == 9
    assert station(sim, "quality_check").workers[0].total_busy_minutes == 15
    short_1, short_2 = station(sim, "short_repair").workers
    assert (short_1.total_busy_minutes, short_2.total_busy_minutes) == (20, 10)
    assert all(d.billable_repair_minutes == 10 for d in (d1, d2, d3))


def test_t16_the_skipped_device_is_still_waiting_between_the_departures():
    sim = run_scenario(store_box_times=[30], box_size=3, intake=1.0, diagnosis=1.0,
                       short_repair=10.0, quality=5.0, packing=3.0, departures=[60],
                       config_changes={"shipment_capacity_units": 3, "day_end_minutes": 100},
                       device_types_by_serial={1: DeviceType.PROJECTOR, 2: DeviceType.PROJECTOR})
    assert serials(sim.shipment.waiting_queue.waiting_devices) == [2]
    assert device(sim, 2).final_status == FinalStatus.NOT_COMPLETED


# ============ T-17: minute 480 ============

def store_chain(**fake):
    return run_scenario(store_box_times=[390], box_size=1, intake=20.0, diagnosis=20.0,
                        short_repair=20.0, departures=list(range(60, 481, 60)), **fake)


def test_t17a_packing_ends_exactly_at_480_and_is_shipped_at_480():
    sim = store_chain(quality=20.0, packing=10.0)
    d = device(sim, 1)
    assert d.packing_end_time == 480
    assert d.final_status == FinalStatus.DELIVERED
    assert sim.shipment.waiting_queue.is_empty()


def test_t17b_quality_check_ends_at_480_and_packing_does_not_start():
    sim = store_chain(quality=30.0, packing=10.0)
    d = device(sim, 1)
    assert d.final_status == FinalStatus.NOT_COMPLETED
    assert "packing" not in d.started_service_station_names
    assert serials(station(sim, "packing").waiting_queue.waiting_devices) == [1]
    assert station(sim, "packing").workers[0].is_free()
    assert processed(sim, "PackingEndEvent") == 0


def private_chain(pickup_delay, pickup_service):
    return run_scenario(arrival_times=[1], intake=1.0, diagnosis=1.0, short_repair=10.0,
                        quality=5.0, packing=3.0, pickup_arrival_delay=pickup_delay,
                        pickup_service=pickup_service)


def test_t17c_customer_arrives_at_480_joins_the_queue_but_is_not_served():
    sim = private_chain(459.0, 30.0)
    d = device(sim, 1)
    assert d.customer.current_visit_token == 1
    assert serials(station(sim, "pickup").waiting_queue.waiting_devices) == [1]
    assert "pickup" not in d.started_service_station_names
    assert [e.event_time for e in in_event_list(sim, "PickupPatienceExpiryEvent")] == [495]
    assert d.final_status == FinalStatus.NOT_COMPLETED


def test_t17c_customer_arriving_after_480_is_never_processed():
    sim = private_chain(460.0, 30.0)
    d = device(sim, 1)
    assert d.customer.current_visit_token == 0
    assert [e.event_time for e in in_event_list(sim, "PickupArrivalEvent")] == [481]
    assert station(sim, "pickup").waiting_queue.is_empty()
    assert d.final_status == FinalStatus.NOT_COMPLETED


def test_t17d_pickup_service_ending_exactly_at_480_is_delivered_late():
    sim = private_chain(429.0, 30.0)
    assert device(sim, 1).final_status == FinalStatus.DELIVERED_LATE   # 480 > 1 + 180


def test_t17e_pickup_service_running_at_480_is_not_finished():
    sim = private_chain(429.0, 40.0)
    d = device(sim, 1)
    assert d.final_status == FinalStatus.NOT_COMPLETED
    assert station(sim, "pickup").workers[0].current_device is d


# ============ T-18: the inspector ends at 480 with a full queue and a blocked technician ============

def test_t18_no_release_at_480():
    sim = run_scenario(workers={"short_repair": 1}, quality_queue_limit=1,
                       arrival_times=[368, 369, 370], intake=1.0, diagnosis=1.0,
                       short_repair=10.0, quality=100.0)
    d1, d2, d3 = (device(sim, k) for k in (1, 2, 3))
    technician = station(sim, "short_repair").workers[0]
    assert technician.is_blocked() and technician.current_device is d3
    # devices 1 and 2 are finished (10 + 10); the third service started at 390 and is not
    # finished: closing adds 480 - 390 = 90, so 20 + 90 = 110
    assert (technician.repairs_since_last_break, technician.total_busy_minutes) == (3, 110)
    assert technician.service_start_time == 390
    # blocked since 400 and never released: closing adds 480 - 400 = 80 (reported, not billed)
    assert (d3.repair_end_time, d3.blocked_minutes) == (400, 80)
    inspector = station(sim, "quality_check").workers[0]
    assert inspector.is_free() and inspector.total_busy_minutes == 100
    assert serials(station(sim, "quality_check").waiting_queue.waiting_devices) == [2]
    assert serials(station(sim, "packing").waiting_queue.waiting_devices) == [1]
    assert "packing" not in d1.started_service_station_names


def test_t11c_tie_in_repair_end_time_is_broken_by_the_device_serial_number():
    sim = run_scenario(workers={"short_repair": 1, "complex_repair": 1}, quality_queue_limit=1,
                       arrival_times=[1, 2, 3, 4], intake=1.0, diagnosis=1.0,
                       short_repair=10.0, complex_repair=28.0, quality=40.0,
                       routes={3: RepairRoute.COMPLEX})
    d3, d4 = device(sim, 3), device(sim, 4)
    assert d3.repair_end_time == d4.repair_end_time == 33
    assert (d3.blocked_minutes, d4.blocked_minutes) == (20, 60)
    assert serials(station(sim, "packing").waiting_queue.waiting_devices) == [2, 3, 4]
