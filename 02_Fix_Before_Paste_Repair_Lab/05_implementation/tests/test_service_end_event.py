"""Unit tests for ServiceEndEvent (T6, part 1b).

Fake station and worker record what happens to them, so each test can check
which steps of the template ran and in what order (decision 29).
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

import pytest

from event import Event, ServiceEndEvent  # adjust to the import path used in the repo


# ---------- fakes ----------

class FakeWorker:
    def __init__(self, current_device):
        self.current_device = current_device


class FakeStation:
    def __init__(self, call_log):
        self.call_log = call_log

    def release_worker(self, worker, simulation):
        self.call_log.append(("release_worker", worker, simulation))


class DeviceLeavesEnd(ServiceEndEvent):
    """Like IntakeEnd: the device always moves on."""

    def hand_over_device(self, simulation, device):
        self.station.call_log.append(("hand_over_device", device))
        return True


class DeviceBlockedEnd(ServiceEndEvent):
    """Like RepairEnd with a full quality queue: the device stays."""

    def hand_over_device(self, simulation, device):
        self.station.call_log.append(("hand_over_device", device))
        return False


class EndWithHook(DeviceLeavesEnd):
    """Like QualityCheckEnd: extra steps after the release."""

    def after_service_end(self, simulation):
        self.station.call_log.append(("after_service_end",))


class EndForgotReturn(ServiceEndEvent):
    """A subclass that moved the device but forgot to return True."""

    def hand_over_device(self, simulation, device):
        self.station.call_log.append(("hand_over_device", device))


class EndWithoutHandOver(ServiceEndEvent):
    """A subclass that forgot to implement hand_over_device."""


def make_event(event_class, device="device-1"):
    call_log = []
    station = FakeStation(call_log)
    worker = FakeWorker(device)
    event = event_class(30.0, station, worker)
    return event, station, worker, call_log


SIMULATION = "simulation"  # stands in for the simulation object


# ---------- 1. structure ----------

def test_service_end_is_an_event_with_priority_zero():
    assert issubclass(ServiceEndEvent, Event)
    assert ServiceEndEvent.same_time_priority == 0
    assert DeviceLeavesEnd.same_time_priority == 0  # inherited by every subclass


def test_uniform_constructor_stores_time_station_and_worker():
    event, station, worker, _ = make_event(DeviceLeavesEnd)
    assert event.event_time == 30.0
    assert event.station is station
    assert event.worker is worker
    assert event.creation_order is None  # still set only by the simulation


# ---------- 2. device leaves: hand over, then release ----------

def test_device_leaves_then_worker_is_released():
    event, _, worker, call_log = make_event(DeviceLeavesEnd)
    event.process_event(SIMULATION)
    assert call_log == [
        ("hand_over_device", "device-1"),
        ("release_worker", worker, SIMULATION),
    ]


# ---------- 3. device blocked: no release ----------

def test_blocked_device_keeps_worker_busy():
    event, _, _, call_log = make_event(DeviceBlockedEnd)
    event.process_event(SIMULATION)
    assert call_log == [("hand_over_device", "device-1")]


# ---------- 4. the hook runs last ----------

def test_hook_runs_after_release():
    event, _, worker, call_log = make_event(EndWithHook)
    event.process_event(SIMULATION)
    assert call_log == [
        ("hand_over_device", "device-1"),
        ("release_worker", worker, SIMULATION),
        ("after_service_end",),
    ]


def test_hook_runs_even_when_device_is_blocked():
    class BlockedWithHook(DeviceBlockedEnd):
        def after_service_end(self, simulation):
            self.station.call_log.append(("after_service_end",))

    event, _, _, call_log = make_event(BlockedWithHook)
    event.process_event(SIMULATION)
    assert call_log == [("hand_over_device", "device-1"), ("after_service_end",)]


# ---------- 5. the device comes from the worker ----------

def test_device_is_read_from_the_worker():
    event, _, _, call_log = make_event(DeviceLeavesEnd, device="speaker-17")
    event.process_event(SIMULATION)
    assert call_log[0] == ("hand_over_device", "speaker-17")


# ---------- 6. defensive checks ----------

def test_worker_without_device_fails_immediately():
    event, _, _, call_log = make_event(DeviceLeavesEnd, device=None)
    with pytest.raises(RuntimeError):
        event.process_event(SIMULATION)
    assert call_log == []  # nothing was handed over or released


def test_forgotten_return_value_fails_instead_of_blocking_silently():
    event, _, _, call_log = make_event(EndForgotReturn)
    with pytest.raises(TypeError):
        event.process_event(SIMULATION)
    assert ("release_worker",) not in [entry[:1] for entry in call_log]


def test_subclass_without_hand_over_fails_immediately():
    event, _, _, _ = make_event(EndWithoutHandOver)
    with pytest.raises(NotImplementedError):
        event.process_event(SIMULATION)
