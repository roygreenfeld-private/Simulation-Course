import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

import pytest

from config import Config
from device import Device
from enums import DeviceSource, DeviceType, FinalStatus
from event import Event
from simulation import Simulation
from test_simulation_setup import make_event_classes, NamedSampler


class Tick(Event):
    same_time_priority = 1

    def process_event(self, simulation):
        pass


class BreakingEvent(Tick):
    """Corrupts the state: puts the same device in two queues."""

    def process_event(self, simulation):
        d = simulation.all_devices[0]
        simulation.stations_by_name["intake"].waiting_queue.waiting_devices.append(d)
        simulation.stations_by_name["diagnosis"].waiting_queue.waiting_devices.append(d)


def new_sim(**kwargs):
    sim = Simulation(Config(), 1, sampling_algorithms=NamedSampler(),
                     event_classes=make_event_classes(), **kwargs)
    sim.prepare_day()
    sim.statistics = type("NoStatistics", (), {"close_day": lambda self, simulation: None})()
    return sim


def new_device(sim):
    d = Device(DeviceSource.STORE, DeviceType.CAMERA, 0.0, False, None)
    sim.register_new_device(d)
    return d


def message_of(sim, **kwargs):
    with pytest.raises(AssertionError) as info:
        sim.check_invariants(**kwargs)
    return str(info.value)


# ---------------- trace ----------------

def test_trace_is_off_by_default():
    sim = new_sim()
    sim.future_event_list.clear()
    sim.schedule_event(Tick(10))
    sim.run_until_day_end()
    assert sim.trace_lines == []


def test_trace_lists_processed_events_in_order():
    sim = new_sim(trace=True)
    sim.future_event_list.clear()
    for t in (30, 10, 20):
        sim.schedule_event(Tick(t))
    sim.schedule_event(Tick(600))
    sim.run_until_day_end()
    assert len(sim.trace_lines) == 3
    times = [float(line.split("t=")[1].split()[0]) for line in sim.trace_lines]
    assert times == [10, 20, 30]


def test_trace_line_names_the_event_class():
    sim = new_sim(trace=True)
    sim.future_event_list.clear()
    sim.schedule_event(Tick(5))
    sim.run_until_day_end()
    assert "Tick" in sim.trace_lines[0]


def test_print_trace_prints_requested_lines(capsys):
    sim = new_sim(trace=True)
    sim.future_event_list.clear()
    for t in (1, 2, 3):
        sim.schedule_event(Tick(t))
    sim.run_until_day_end()
    sim.print_trace(first=2)
    assert len(capsys.readouterr().out.strip().splitlines()) == 2


# ---------------- invariants: healthy states ----------------

def test_fresh_prepared_day_is_healthy():
    new_sim().check_invariants()


def test_device_in_a_queue_and_another_at_a_worker_is_healthy():
    sim = new_sim()
    a, b = new_device(sim), new_device(sim)
    for worker in sim.stations_by_name["intake"].workers:      # both clerks busy: a really waits
        worker.start_serving(new_device(sim), 0)
    sim.stations_by_name["intake"].waiting_queue.add_device(a, 0)
    sim.stations_by_name["diagnosis"].workers[0].start_serving(b, 0)
    sim.check_invariants()


def test_device_in_no_place_is_healthy():
    sim = new_sim()
    new_device(sim)
    sim.check_invariants()


# ---------------- invariants: broken states are reported ----------------

def test_device_in_two_queues_is_reported():
    sim = new_sim()
    d = new_device(sim)
    sim.stations_by_name["intake"].waiting_queue.waiting_devices.append(d)
    sim.stations_by_name["diagnosis"].waiting_queue.waiting_devices.append(d)
    assert "two places" in message_of(sim)


def test_device_in_queue_and_at_worker_is_reported():
    sim = new_sim()
    d = new_device(sim)
    sim.stations_by_name["intake"].waiting_queue.waiting_devices.append(d)
    sim.stations_by_name["packing"].workers[0].start_serving(d, 0)
    assert "two places" in message_of(sim)


def test_unregistered_device_is_reported():
    sim = new_sim()
    stray = Device(DeviceSource.STORE, DeviceType.CAMERA, 0.0, False, None)
    sim.stations_by_name["intake"].waiting_queue.waiting_devices.append(stray)
    assert "not in all_devices" in message_of(sim)


def test_quality_queue_above_its_limit_is_reported():
    sim = new_sim()
    queue = sim.stations_by_name["quality_check"].waiting_queue
    for _ in range(7):
        queue.waiting_devices.append(new_device(sim))
    assert "limit 6" in message_of(sim)


def test_worker_with_device_but_no_start_time_is_reported():
    sim = new_sim()
    worker = sim.stations_by_name["packing"].workers[0]
    worker.current_device = new_device(sim)
    assert "service_start_time" in message_of(sim)


def test_technician_on_break_holding_a_device_is_reported():
    sim = new_sim()
    tech = sim.stations_by_name["short_repair"].workers[0]
    tech.start_serving(new_device(sim), 0)
    tech.is_on_break = True
    assert "break" in message_of(sim)


def test_event_without_creation_order_in_the_fel_is_reported():
    sim = new_sim()
    sim.future_event_list.append(Tick(100))
    assert "creation order" in message_of(sim)


def test_event_before_the_clock_in_the_fel_is_reported():
    sim = new_sim()
    sim.schedule_event(Tick(10))
    sim.current_time = 50
    assert "before the clock" in message_of(sim)


def test_broken_heap_order_is_reported():
    sim = new_sim()
    sim.future_event_list.clear()
    for t in (10, 20, 30):
        sim.schedule_event(Tick(t))
    sim.future_event_list.reverse()
    assert "heap" in message_of(sim)


def test_wrong_serial_numbers_are_reported():
    sim = new_sim()
    a, b = new_device(sim), new_device(sim)
    a.serial_number, b.serial_number = 2, 1
    assert "serial" in message_of(sim)


def test_all_problems_are_listed_together():
    sim = new_sim()
    d = new_device(sim)
    sim.stations_by_name["intake"].waiting_queue.waiting_devices.append(d)
    sim.stations_by_name["diagnosis"].waiting_queue.waiting_devices.append(d)
    sim.future_event_list.append(Tick(100))
    text = message_of(sim)
    assert "two places" in text and "creation order" in text


# ---------------- after the day closes ----------------

def test_missing_final_status_is_reported_only_after_close():
    sim = new_sim()
    d = new_device(sim)
    sim.check_invariants()  # fine during the day
    assert "final_status" in message_of(sim, after_close=True)
    d.final_status = FinalStatus.DELIVERED
    sim.check_invariants(after_close=True)


# ---------------- checking after every event ----------------

def test_check_each_event_stops_at_the_event_that_broke_the_state():
    sim = new_sim(check_each_event=True)
    new_device(sim)
    sim.future_event_list.clear()
    sim.schedule_event(Tick(5))
    sim.schedule_event(BreakingEvent(10))
    sim.schedule_event(Tick(20))
    with pytest.raises(AssertionError):
        sim.run_until_day_end()
    assert sim.current_time == 10


def test_check_each_event_is_silent_on_a_healthy_run():
    sim = new_sim(check_each_event=True)
    sim.future_event_list.clear()
    for t in (5, 10, 15):
        sim.schedule_event(Tick(t))
    sim.run_until_day_end()


def test_without_check_each_event_a_broken_state_goes_unnoticed():
    sim = new_sim()
    new_device(sim)
    sim.future_event_list.clear()
    sim.schedule_event(BreakingEvent(10))
    sim.run_until_day_end()  # no error: only an explicit call finds it
    assert "two places" in message_of(sim)
