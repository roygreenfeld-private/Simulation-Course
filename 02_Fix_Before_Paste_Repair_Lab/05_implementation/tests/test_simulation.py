import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

import pytest

from config import Config
from device import Device
from enums import DeviceSource, DeviceType, RepairRoute
from event import Event
from sampling_algorithms import SamplingAlgorithms
from simulation import Simulation


class RecordingEvent(Event):
    """Appends (label, clock) to a shared log when processed."""
    same_time_priority = 1

    def __init__(self, event_time, log, label="e", priority=None):
        super().__init__(event_time)
        self.log = log
        self.label = label
        if priority is not None:
            self.same_time_priority = priority

    def process_event(self, simulation):
        self.log.append((self.label, simulation.current_time))


class SpawningEvent(RecordingEvent):
    """When processed, schedules another event (like a self-arc)."""

    def __init__(self, event_time, log, child):
        super().__init__(event_time, log, "parent")
        self.child = child

    def process_event(self, simulation):
        super().process_event(simulation)
        simulation.schedule_event(self.child)


class NoPriorityEvent(Event):
    def process_event(self, simulation):
        pass


class FakeStatistics:
    def __init__(self):
        self.calls = []

    def close_day(self, simulation):
        self.calls.append(simulation.current_time)


@pytest.fixture
def sim():
    simulation = Simulation(Config(), seed=1)
    simulation.statistics = FakeStatistics()      # stub engine tests: no stations, no shipment
    return simulation


@pytest.fixture
def log():
    return []


def labels(log):
    return [label for label, _ in log]


# ---------------- constructor ----------------

def test_initial_state(sim):
    assert sim.current_time == 0
    assert sim.future_event_list == []
    assert sim.next_creation_order == 0
    assert sim.all_devices == []
    assert sim.stations_by_name == {}


def test_sampling_is_created_from_the_seed_by_default():
    assert isinstance(Simulation(Config(), seed=5).sampling_algorithms, SamplingAlgorithms)


def test_same_seed_gives_same_numbers():
    a = Simulation(Config(), seed=7).sampling_algorithms.sample_uniform_zero_one()
    b = Simulation(Config(), seed=7).sampling_algorithms.sample_uniform_zero_one()
    c = Simulation(Config(), seed=8).sampling_algorithms.sample_uniform_zero_one()
    assert a == b and a != c


def test_given_sampling_algorithms_are_used_as_is():
    fake = object()
    assert Simulation(Config(), seed=1, sampling_algorithms=fake).sampling_algorithms is fake


# ---------------- schedule_event: validation ----------------

def test_creation_order_is_consecutive_from_zero(sim, log):
    events = [RecordingEvent(10, log) for _ in range(3)]
    for e in events:
        sim.schedule_event(e)
    assert [e.creation_order for e in events] == [0, 1, 2]
    assert sim.next_creation_order == 3


def test_event_without_priority_is_rejected(sim):
    with pytest.raises(ValueError):
        sim.schedule_event(NoPriorityEvent(10))


def test_event_before_the_clock_is_rejected(sim, log):
    sim.current_time = 50
    with pytest.raises(ValueError):
        sim.schedule_event(RecordingEvent(49.99, log))


def test_event_exactly_at_the_clock_is_allowed(sim, log):
    sim.current_time = 50
    sim.schedule_event(RecordingEvent(50, log))
    assert len(sim.future_event_list) == 1


def test_same_object_scheduled_twice_is_rejected(sim, log):
    e = RecordingEvent(10, log)
    sim.schedule_event(e)
    with pytest.raises(ValueError):
        sim.schedule_event(e)


@pytest.mark.parametrize("bad_time", [math.nan, math.inf, -math.inf])
def test_non_finite_time_is_rejected(sim, log, bad_time):
    with pytest.raises(ValueError):
        sim.schedule_event(RecordingEvent(bad_time, log))


def test_non_event_is_rejected(sim):
    with pytest.raises(TypeError):
        sim.schedule_event("not an event")


def test_rejected_event_does_not_consume_a_creation_order(sim, log):
    with pytest.raises(ValueError):
        sim.schedule_event(NoPriorityEvent(10))
    assert sim.next_creation_order == 0
    assert sim.future_event_list == []


# ---------------- main loop ----------------

def test_events_run_in_time_order(sim, log):
    for t, name in [(30, "c"), (10, "a"), (20, "b")]:
        sim.schedule_event(RecordingEvent(t, log, name))
    sim.run_until_day_end()
    assert labels(log) == ["a", "b", "c"]


def test_clock_equals_event_time_while_processing(sim, log):
    sim.schedule_event(RecordingEvent(12.5, log))
    sim.run_until_day_end()
    assert log == [("e", 12.5)]


def test_event_at_480_exactly_is_processed(sim, log):
    sim.schedule_event(RecordingEvent(480, log, "last"))
    sim.run_until_day_end()
    assert labels(log) == ["last"]


def test_event_after_480_is_not_processed_and_stays_in_the_list(sim, log):
    sim.schedule_event(RecordingEvent(480.0001, log, "late"))
    sim.run_until_day_end()
    assert log == []
    assert len(sim.future_event_list) == 1  # peeked, never popped


def test_later_events_do_not_stop_earlier_ones(sim, log):
    sim.schedule_event(RecordingEvent(500, log, "after"))
    sim.schedule_event(RecordingEvent(100, log, "before"))
    sim.run_until_day_end()
    assert labels(log) == ["before"]


def test_same_minute_priority_decides_order(sim, log):
    sim.schedule_event(RecordingEvent(60, log, "shipment", priority=4))
    sim.schedule_event(RecordingEvent(60, log, "service_end", priority=0))
    sim.schedule_event(RecordingEvent(60, log, "box", priority=2))
    sim.schedule_event(RecordingEvent(60, log, "private", priority=1))
    sim.run_until_day_end()
    assert labels(log) == ["service_end", "private", "box", "shipment"]


def test_same_time_same_priority_keeps_scheduling_order(sim, log):
    for name in "abc":
        sim.schedule_event(RecordingEvent(5, log, name))
    sim.run_until_day_end()
    assert labels(log) == ["a", "b", "c"]


def test_event_scheduled_during_the_loop_is_processed(sim, log):
    child = RecordingEvent(20, log, "child")
    sim.schedule_event(SpawningEvent(10, log, child))
    sim.run_until_day_end()
    assert labels(log) == ["parent", "child"]


def test_event_spawned_at_the_same_minute_runs_in_the_same_minute(sim, log):
    child = RecordingEvent(10, log, "child")
    sim.schedule_event(SpawningEvent(10, log, child))
    sim.run_until_day_end()
    assert log == [("parent", 10), ("child", 10)]


def test_child_scheduled_beyond_480_is_left_unprocessed(sim, log):
    child = RecordingEvent(481, log, "child")
    sim.schedule_event(SpawningEvent(479, log, child))
    sim.run_until_day_end()
    assert labels(log) == ["parent"]


def test_clock_never_goes_backwards(sim, log):
    import random
    rnd = random.Random(3)
    for _ in range(200):
        sim.schedule_event(RecordingEvent(rnd.uniform(0, 480), log))
    sim.run_until_day_end()
    times = [t for _, t in log]
    assert times == sorted(times) and len(times) == 200


def test_empty_list_ends_without_error(sim):
    sim.run_until_day_end()
    assert sim.current_time == 0


def test_running_the_day_twice_is_an_error(sim):
    sim.run_until_day_end()
    with pytest.raises(RuntimeError):
        sim.run_until_day_end()


def test_close_day_is_called_once_after_the_loop(sim, log):
    sim.statistics = FakeStatistics()
    sim.schedule_event(RecordingEvent(100, log))
    sim.run_until_day_end()
    assert sim.statistics.calls == [100]


def test_close_day_without_statistics_is_an_error(sim):
    sim.statistics = None
    with pytest.raises(RuntimeError, match="needs sim.statistics"):
        sim.close_day()


# ---------------- helpers ----------------

def test_can_start_work_before_480_only(sim):
    sim.current_time = 479.99
    assert sim.can_start_work_now() is True
    sim.current_time = 480
    assert sim.can_start_work_now() is False


def test_can_start_work_follows_modified_config():
    s = Simulation(Config().create_modified_copy(day_end_minutes=600), seed=1)
    s.current_time = 480
    assert s.can_start_work_now() is True
    s.current_time = 600
    assert s.can_start_work_now() is False


def make_device():
    return Device(DeviceSource.STORE, DeviceType.CAMERA, 0.0, False, None)


def test_serial_numbers_start_at_one_and_are_consecutive(sim):
    a, b = make_device(), make_device()
    sim.register_new_device(a)
    sim.register_new_device(b)
    assert (a.serial_number, b.serial_number) == (1, 2)
    assert sim.all_devices == [a, b]


def test_each_simulation_numbers_its_own_devices():
    one, two = Simulation(Config(), seed=1), Simulation(Config(), seed=1)
    d1, d2 = make_device(), make_device()
    one.register_new_device(make_device())
    one.register_new_device(d1)
    two.register_new_device(d2)
    assert d1.serial_number == 2 and d2.serial_number == 1


def test_repair_station_by_route(sim):
    sim.stations_by_name = {"short_repair": "S", "complex_repair": "C"}
    d = make_device()
    d.repair_route = RepairRoute.SHORT
    assert sim.get_repair_station_for(d) == "S"
    d.repair_route = RepairRoute.COMPLEX
    assert sim.get_repair_station_for(d) == "C"


def test_repair_station_without_route_is_an_error(sim):
    sim.stations_by_name = {"short_repair": "S", "complex_repair": "C"}
    with pytest.raises(ValueError):
        sim.get_repair_station_for(make_device())
