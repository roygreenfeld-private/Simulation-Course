"""The 8 scenarios of T7_test_scenarios.md (and unit check U-1), run on the real engine.

Expected values were computed by hand before the code (PD-20); the comments name
the scenario and the PDF page. FakeSampling fixes every duration and choice.
T8 does not exist yet: its four event classes are empty test-only stand-ins.
Every day ends with the real Statistics.close_day (T9), so the "at closing" values of
scenarios 6 and 8 are checked here too.
Run: python3 -m pytest test_t7_scenarios.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from config import Config
from device import Device
from enums import DeviceSource, DeviceType, FinalStatus, RepairRoute
from event import Event, ServiceEndEvent
from events_stations_1_4 import event_classes_for_stations_1_4
from fake_sampling import FakeSampling
from run_statistics import Statistics
from simulation import Simulation


# ---------------- test-only stand-ins for T8 (not part of the submission) ----------------

class EmptyQualityCheckEndEvent(ServiceEndEvent):
    def hand_over_device(self, simulation, device):
        return True


class EmptyPackingEndEvent(ServiceEndEvent):
    def hand_over_device(self, simulation, device):
        return True


class EmptyPickupServiceEndEvent(ServiceEndEvent):
    def hand_over_device(self, simulation, device):
        return True


class EmptyShipmentDepartureEvent(Event):
    same_time_priority = 4

    def process_event(self, simulation):
        pass


def event_classes():
    classes = event_classes_for_stations_1_4()
    classes.update({"quality_check": EmptyQualityCheckEndEvent,
                    "packing": EmptyPackingEndEvent,
                    "pickup": EmptyPickupServiceEndEvent,
                    "shipment_departure": EmptyShipmentDepartureEvent})
    return classes


def run_scenario(store_box_times=(), workers=None, quality_queue_limit=6, **fake):
    workers_per_station = dict(Config().workers_per_station)
    workers_per_station.update(workers or {})
    config = Config().create_modified_copy(
        store_box_times=list(store_box_times), shipment_departure_times=[],
        workers_per_station=workers_per_station, quality_queue_limit=quality_queue_limit)
    sampling = FakeSampling(config, **fake)
    simulation = Simulation(config, seed=0, sampling_algorithms=sampling,
                            event_classes=event_classes(), trace=True, check_each_event=True)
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


# ---------------- T-1: FIFO and the lowest-numbered clerk (PDF p.5) ----------------

def test_t1_fifo_and_lowest_numbered_clerk():
    sim = run_scenario(arrival_times=[1.0, 1.5, 2.0], intake=3.0, diagnosis=1000.0)
    clerk_1, clerk_2 = station(sim, "intake").workers
    assert clerk_1.total_busy_minutes == 6            # [1,4] and device 3 in [4,7]
    assert clerk_2.total_busy_minutes == 3            # [1.5,4.5]
    assert station(sim, "intake").waiting_queue.queue_length_time_area == 2
    diagnosis_queue = station(sim, "diagnosis").waiting_queue
    assert serials(diagnosis_queue.waiting_devices) == [3]
    diagnosis_queue.update_length_area(480)
    assert diagnosis_queue.queue_length_time_area == 473
    assert device(sim, 1).started_service_station_names == {"intake", "diagnosis"}
    assert device(sim, 2).started_service_station_names == {"intake", "diagnosis"}
    assert device(sim, 3).started_service_station_names == {"intake"}
    assert all(d.final_status == FinalStatus.NOT_COMPLETED for d in sim.all_devices)
    assert processed(sim, "IntakePatienceExpiryEvent") == 3   # all three are stale


# ---------------- T-2: intake patience (PDF p.2, p.5; R-1002) ----------------

def test_t2a_patience_ends_when_the_clerk_frees_the_customer_stays():
    sim = run_scenario(workers={"intake": 1}, arrival_times=[0.5, 1.0],
                       intake_by_serial={1: 20.5}, diagnosis=1000.0)
    b = device(sim, 2)
    assert b.final_status == FinalStatus.NOT_COMPLETED
    assert "intake" in b.started_service_station_names
    clerk = station(sim, "intake").workers[0]
    assert clerk.total_busy_minutes == 21.5           # A [0.5,21] + B [21,22]: B started at 21
    assert station(sim, "intake").waiting_queue.queue_length_time_area == 20


def test_t2b_urgent_customer_abandons_after_14_minutes():
    sim = run_scenario(workers={"intake": 1}, arrival_times=[0.5, 1.0],
                       intake_by_serial={1: 20.5}, diagnosis=1000.0, urgent_calls={2: True})
    b = device(sim, 2)
    assert b.is_urgent
    assert b.final_status == FinalStatus.ABANDONED_AT_INTAKE
    assert b.started_service_station_names == set()
    assert station(sim, "intake").waiting_queue.is_empty()
    assert station(sim, "intake").waiting_queue.queue_length_time_area == 14
    assert station(sim, "intake").workers[0].total_busy_minutes == 20.5


def test_t2c_tie_decided_by_priority_not_by_creation_order():
    # Added after a mutation check: in T-2a the service end was created before the
    # patience event, so creation order alone gave the right answer. Here the patience
    # event of B (created at 1.0) is OLDER than the competing service end of C
    # (created at 10.0); only priority 0 < 3 keeps B (PDF p.5, R-1002).
    sim = run_scenario(workers={"intake": 1}, arrival_times=[0.5, 0.7, 1.0],
                       intake_by_serial={1: 9.5, 2: 11.0}, diagnosis=1000.0)
    b = device(sim, 3)                                # A=1 [0.5,10], C=2 [10,21], B=3 waits [1,21]
    assert b.final_status == FinalStatus.NOT_COMPLETED
    assert "intake" in b.started_service_station_names
    assert station(sim, "intake").workers[0].total_busy_minutes == 21.5   # 9.5 + 11 + 1
    assert abs(station(sim, "intake").waiting_queue.queue_length_time_area - 29.3) < 1e-9


# ---------------- T-3: private before box, order in the box (PDF p.3, p.5) ----------------

def test_t3_private_before_box_and_box_order():
    sim = run_scenario(store_box_times=[30], arrival_times=[30.0], box_size=4,
                       intake=5.0, diagnosis=1000.0)
    assert device(sim, 1).source == DeviceSource.PRIVATE
    assert [device(sim, k).source for k in range(2, 6)] == [DeviceSource.STORE] * 4
    assert serials(station(sim, "diagnosis").waiting_queue.waiting_devices) == [3, 4, 5]
    assert station(sim, "intake").waiting_queue.queue_length_time_area == 20
    clerk_1, clerk_2 = station(sim, "intake").workers
    assert (clerk_1.total_busy_minutes, clerk_2.total_busy_minutes) == (15, 10)
    store = [d for d in sim.all_devices if d.source == DeviceSource.STORE]
    assert all(not d.is_urgent and d.customer is None for d in store)
    assert processed(sim, "IntakePatienceExpiryEvent") == 1   # only the private device
    assert sim.sampling_algorithms.event_happens_calls == 1   # urgency drawn for private only


def test_t3b_private_before_box_also_when_the_private_event_is_newer():
    # Added after a mutation check: in T-3 the private arrival was scheduled at 00:00
    # before the box, so creation order alone gave the right answer. Here the private
    # arrival at 30 is created at minute 10, AFTER the box event; only priority 1 < 2
    # registers it first (PDF p.5).
    sim = run_scenario(store_box_times=[30], arrival_times=[10.0, 30.0], box_size=4,
                       intake=5.0, diagnosis=1000.0)
    assert device(sim, 2).source == DeviceSource.PRIVATE
    assert device(sim, 2).arrival_time == 30
    assert [device(sim, k).source for k in range(3, 7)] == [DeviceSource.STORE] * 4


# ---------------- T-4: route at diagnosis end, first repair (PDF p.3-4) ----------------

def test_t4_route_at_diagnosis_end_and_first_repair():
    sim = run_scenario(arrival_times=[1.0], intake=1.0, diagnosis=2.0,
                       routes={1: RepairRoute.COMPLEX}, complex_repair=20.0)
    d = device(sim, 1)
    assert d.repair_route == RepairRoute.COMPLEX
    assert d.started_service_station_names == {"intake", "diagnosis", "complex_repair",
                                               "quality_check"}
    assert d.billable_repair_minutes == 20
    assert d.repair_end_time == 24
    technician = station(sim, "complex_repair").workers[0]
    assert technician.repairs_since_last_break == 1
    assert technician.total_busy_minutes == 20
    assert technician.is_free()
    assert all(t.total_busy_minutes == 0 for t in station(sim, "short_repair").workers)


# ---------------- T-5: break after 6 repairs (PDF p.4; R-601..603) ----------------

def test_t5_break_after_six_repairs_then_next_repair():
    sim = run_scenario(workers={"short_repair": 1}, arrival_times=[1, 2, 3, 4, 5, 6, 7],
                       intake=1.0, diagnosis=1.0, short_repair=10.0)
    technician = station(sim, "short_repair").workers[0]
    assert technician.repairs_since_last_break == 1
    assert not technician.is_on_break
    assert technician.total_busy_minutes == 70        # the break [63,73] is not busy time
    assert processed(sim, "TechnicianBreakEndEvent") == 1
    d7 = device(sim, 7)
    assert d7.repair_end_time == 83                   # repair [73,83]: started at the break end
    assert d7.billable_repair_minutes == 10
    assert serials(station(sim, "quality_check").waiting_queue.waiting_devices) == [2, 3, 4, 5, 6, 7]
    assert station(sim, "short_repair").waiting_queue.queue_length_time_area == 199


# ---------------- T-6: blocked at the 6th repair, no break (PDF p.4; R-604) ----------------

def test_t6_blocked_on_sixth_repair_takes_no_break():
    sim = run_scenario(workers={"short_repair": 1}, quality_queue_limit=4,
                       arrival_times=[1, 2, 3, 4, 5, 6, 7], intake=1.0, diagnosis=1.0,
                       short_repair=10.0)
    technician = station(sim, "short_repair").workers[0]
    assert technician.repairs_since_last_break == 6
    assert not technician.is_on_break
    assert technician.is_blocked()
    assert technician.current_device is device(sim, 6)
    # 5 repairs of 10 are finished (50); the 6th started at 53 and is still at the desk at 480,
    # so closing adds 480 - 53 = 427: 477. Blocked since 63: 480 - 63 = 417 (not billed).
    assert technician.total_busy_minutes == 477
    assert device(sim, 6).blocked_minutes == 417
    assert device(sim, 6).repair_end_time == 63
    assert device(sim, 6).billable_repair_minutes == 10
    assert processed(sim, "TechnicianBreakEndEvent") == 0
    assert in_event_list(sim, "TechnicianBreakEndEvent") == []
    assert serials(station(sim, "short_repair").waiting_queue.waiting_devices) == [7]


# ---------------- T-7: minute 480, no break and no new repair (PDF p.6; R-107) ----------------

def test_t7_no_break_and_no_repair_from_minute_480():
    sim = run_scenario(workers={"short_repair": 1}, arrival_times=[1, 2, 3, 4, 5, 6, 7],
                       intake=1.0, diagnosis=1.0, short_repair=79.5)
    technician = station(sim, "short_repair").workers[0]
    assert device(sim, 6).repair_end_time == 480      # 3 + 6 * 79.5, exact
    assert technician.repairs_since_last_break == 6
    assert not technician.is_on_break
    assert technician.is_free()
    assert serials(station(sim, "short_repair").waiting_queue.waiting_devices) == [7]
    assert device(sim, 7).started_service_station_names == {"intake", "diagnosis"}
    assert in_event_list(sim, "TechnicianBreakEndEvent") == []
    assert in_event_list(sim, "RepairEndEvent") == []


# ---------------- T-8: intake end at 480, store device waiting at closing (PDF p.6) ----------------

def test_t8_intake_end_at_480_starts_nothing():
    sim = run_scenario(workers={"intake": 1}, store_box_times=[360], box_size=4,
                       intake=40.0, diagnosis=1.0, short_repair=1000.0)
    d3, d4 = device(sim, 3), device(sim, 4)
    assert serials(station(sim, "diagnosis").waiting_queue.waiting_devices) == [3]
    assert all(w.is_free() for w in station(sim, "diagnosis").workers)   # free, yet no start
    assert d3.started_service_station_names == {"intake"}
    assert serials(station(sim, "intake").waiting_queue.waiting_devices) == [4]
    assert d4.started_service_station_names == set()
    holders = [t.current_device for t in station(sim, "short_repair").workers]
    assert serials(holders) == [1, 2]                 # repairs from 401 and 441


# T-8 at closing (T8_handoff_to_T9.md, section 5), all hand-computed before the code:
#   devices 1-3: intake started -> NOT_COMPLETED with penalty 50; device 4 (store, intake never
#   started) -> NOT_COMPLETED without a penalty. Billable repair minutes: device 1 repairs from 401
#   (480 - 401 = 79), device 2 from 441 (480 - 441 = 39). Devices 1 and 2 were diagnosed (SHORT),
#   so parts 15 each; device 3 has no route yet: no parts.
#   Costs: 4500 + (2*79 + 15) + (2*39 + 15) = 4766. Penalties: 3 * 50 = 150. Revenue 0.
def test_t8_closing_penalties_and_billable_minutes():
    sim = run_scenario(workers={"intake": 1}, store_box_times=[360], box_size=4,
                       intake=40.0, diagnosis=1.0, short_repair=1000.0)
    d1, d2, d3, d4 = (device(sim, k) for k in (1, 2, 3, 4))
    assert all(d.final_status == FinalStatus.NOT_COMPLETED for d in (d1, d2, d3, d4))
    assert (d1.billable_repair_minutes, d2.billable_repair_minutes) == (79, 39)
    stats = sim.statistics
    assert [stats.penalty_of(d) for d in (d1, d2, d3, d4)] == [50, 50, 50, 0]
    assert [stats.device_costs(d) for d in (d1, d2, d3, d4)] == [173, 93, 0, 0]
    assert (stats.total_revenue, stats.total_costs, stats.total_penalties) == (0, 4766, 150)
    assert stats.status_counts[FinalStatus.NOT_COMPLETED] == 4


# ---------------- U-1: repair duration multipliers (PDF p.4, p.7; decision 31) ----------------

def test_u1_repair_duration_multipliers():
    def duration(station_name, failed, fast_factor, base_short=10.0, base_complex=20.0):
        config = Config().create_modified_copy(short_repair_duration_factor=fast_factor)
        sampling = FakeSampling(config, short_repair=base_short, complex_repair=base_complex)
        d = Device(DeviceSource.PRIVATE, DeviceType.SPEAKER, 0.0, False, None)
        d.failed_inspections_count = failed
        return sampling.service_duration_sampler_for(station_name)(d)

    assert duration("short_repair", 0, 1.0) == 10
    assert duration("short_repair", 1, 1.0) == 6
    assert duration("short_repair", 0, 0.8) == 8
    assert abs(duration("short_repair", 1, 0.8) - 4.8) < 1e-12
    assert duration("complex_repair", 1, 0.8) == 12  # fast mode does not apply to complex
