"""Checks for the T7 events with the real engine (T6).

T8 does not exist yet, so its service-end classes are test-only stubs:
hand_over_device does nothing and returns True. With shipment_departure_times=[]
no shipment event is scheduled. Stations 1-4 run for real.
Run: python3 test_events_stations_1_4.py   (prints a short trace)
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from config import Config
from enums import DeviceSource, FinalStatus
from event import ServiceEndEvent
from events_stations_1_4 import (
    DiagnosisEndEvent, IntakeEndEvent, IntakePatienceExpiryEvent, PrivateArrivalEvent,
    RepairEndEvent, StoreBoxArrivalEvent, TechnicianBreakEndEvent,
    event_classes_for_stations_1_4)
from run_statistics import Statistics
from simulation import Simulation


# ---------------- test-only stubs for T8 (not part of the submission) ----------------

class StubQualityCheckEndEvent(ServiceEndEvent):
    def hand_over_device(self, simulation, device):
        return True          # the device simply leaves the inspector


class StubPackingEndEvent(ServiceEndEvent):
    def hand_over_device(self, simulation, device):
        return True


class StubPickupServiceEndEvent(ServiceEndEvent):
    def hand_over_device(self, simulation, device):
        return True


def make_event_classes():
    classes = event_classes_for_stations_1_4()
    classes.update({
        "quality_check": StubQualityCheckEndEvent,
        "packing": StubPackingEndEvent,
        "pickup": StubPickupServiceEndEvent,
    })
    return classes


def run_day(seed, trace=False):
    config = Config().create_modified_copy(shipment_departure_times=[])
    simulation = Simulation(config, seed, event_classes=make_event_classes(),
                            trace=trace, check_each_event=True)
    simulation.check_blocked_technician_rule = False   # the quality event here is a stub
    simulation.prepare_day()
    simulation.statistics = Statistics(config)
    simulation.run_until_day_end()
    return simulation


# ---------------- checks ----------------

def test_priorities_match_decision_28():
    expected = {PrivateArrivalEvent: 1, StoreBoxArrivalEvent: 2, IntakePatienceExpiryEvent: 3,
                IntakeEndEvent: 0, DiagnosisEndEvent: 0, RepairEndEvent: 0,
                TechnicianBreakEndEvent: 0}
    for event_class, priority in expected.items():
        assert event_class.same_time_priority == priority, event_class.__name__


def test_full_days_keep_the_invariants():
    # check_each_event=True raises at the first event that breaks the state
    for seed in range(1, 21):
        run_day(seed)


def test_arrivals_and_serials():
    simulation = run_day(seed=3)
    devices = simulation.all_devices
    assert [d.serial_number for d in devices] == list(range(1, len(devices) + 1))
    private = [d for d in devices if d.source == DeviceSource.PRIVATE]
    store = [d for d in devices if d.source == DeviceSource.STORE]
    assert all(0 < d.arrival_time < 420 for d in private)
    assert {d.arrival_time for d in store} <= set(simulation.config.store_box_times)
    assert all(d.customer is None and not d.is_urgent for d in store)
    assert all(d.customer is not None for d in private)


def test_abandoned_devices_never_started_intake():
    for seed in range(1, 21):
        for device in run_day(seed).all_devices:
            if device.final_status == FinalStatus.ABANDONED_AT_INTAKE:
                assert device.source == DeviceSource.PRIVATE
                assert device.started_service_station_names == set()


def test_route_only_after_diagnosis():
    for device in run_day(seed=5).all_devices:
        started = device.started_service_station_names
        if device.repair_route is not None:
            assert "diagnosis" in started
        if {"short_repair", "complex_repair"} & started:
            assert device.repair_route is not None


def test_no_new_work_from_minute_480():
    simulation = run_day(seed=7)
    # events scheduled from 480 on stay in the FEL and are never processed
    assert all(e.event_time > 480 for e in simulation.future_event_list)



def test_trace_lines_name_station_worker_and_device():
    """The trace identifies the subject of service-end and patience events."""
    sim = run_day(seed=1, trace=True)
    lines = sim.trace_lines
    service_ends = [l for l in lines if "IntakeEndEvent" in l]
    assert service_ends
    assert all("station=intake" in l and "worker=" in l and "device=" in l
               for l in service_ends)
    expiries = [l for l in lines if "IntakePatienceExpiryEvent" in l]
    assert expiries and all("device=" in l for l in expiries)
    arrivals = [l for l in lines if "PrivateArrivalEvent" in l]
    assert arrivals and all("device=" not in l for l in arrivals)


if __name__ == "__main__":
    tests = [value for name, value in sorted(globals().items()) if name.startswith("test_")]
    for test in tests:
        test()
        print("passed:", test.__name__)
    print(f"all {len(tests)} checks passed\n")
    demo = run_day(seed=1, trace=True)
    demo.print_trace(first=40)
