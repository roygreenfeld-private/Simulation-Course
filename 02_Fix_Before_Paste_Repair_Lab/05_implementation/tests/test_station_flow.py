"""Station.admit_device / start_next_service / release_worker and
Technician.take_break_if_needed, running on a real Simulation with stub events."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

import pytest

from config import STATION_NAMES, Config
from device import Device
from enums import DeviceSource, DeviceType
from event import Event, ServiceEndEvent
from simulation import Simulation
from worker import Technician


class StubServiceEnd(ServiceEndEvent):
    """Device always leaves the worker (like IntakeEndEvent without the next station)."""

    def hand_over_device(self, simulation, device):
        return True


class StubBreakEnd(Event):
    same_time_priority = 0

    def __init__(self, event_time, station, technician):
        super().__init__(event_time)
        self.station = station
        self.technician = technician

    def process_event(self, simulation):
        self.technician.end_break()
        self.station.start_next_service(simulation)


class StubArrival(Event):
    same_time_priority = 1

    def __init__(self, event_time, station_name="intake", count=1):
        super().__init__(event_time)
        self.station_name = station_name
        self.count = count

    def process_event(self, simulation):
        for _ in range(self.count):
            d = Device(DeviceSource.STORE, DeviceType.SPEAKER, simulation.current_time, False, None)
            simulation.register_new_device(d)
            simulation.stations_by_name[self.station_name].admit_device(d, simulation)


class FixedDurations:
    """Fake sampling: every service at a station takes a fixed number of minutes."""

    def __init__(self, minutes=5.0):
        self.minutes = minutes

    def service_duration_sampler_for(self, station_name):
        return lambda device: self.minutes

    def sample_next_private_arrival_time(self, now):
        return None


def make_sim(config=None, minutes=5.0):
    classes = {name: type(f"End_{name}", (StubServiceEnd,), {}) for name in STATION_NAMES}
    classes["technician_break_end"] = StubBreakEnd
    sim = Simulation(config or Config(), 1, sampling_algorithms=FixedDurations(minutes),
                     event_classes=classes)
    sim.build_stations()
    return sim


def new_device(sim, at=0.0):
    d = Device(DeviceSource.STORE, DeviceType.SPEAKER, at, False, None)
    sim.register_new_device(d)
    return d


def end_events(sim):
    return sorted((e for e in sim.future_event_list if isinstance(e, ServiceEndEvent)),
                  key=lambda e: e.event_time)


# ---------------- admit_device / start_next_service ----------------

def test_device_starts_at_once_when_a_worker_is_free():
    sim = make_sim()
    sim.current_time = 10
    d = new_device(sim)
    station = sim.stations_by_name["intake"]
    station.admit_device(d, sim)
    assert station.waiting_queue.is_empty()
    assert station.workers[0].current_device is d
    [event] = end_events(sim)
    assert event.event_time == 15 and event.station is station and event.worker is station.workers[0]


def test_service_end_uses_the_station_event_class():
    sim = make_sim()
    station = sim.stations_by_name["intake"]
    station.admit_device(new_device(sim), sim)
    assert type(end_events(sim)[0]) is station.service_end_event_class


def test_station_name_is_recorded_on_the_device():
    sim = make_sim()
    d = new_device(sim)
    sim.stations_by_name["diagnosis"].admit_device(d, sim)
    assert d.started_service_station_names == {"diagnosis"}


def test_lowest_numbered_free_worker_is_chosen():
    sim = make_sim()
    station = sim.stations_by_name["intake"]
    a, b = new_device(sim), new_device(sim)
    station.admit_device(a, sim)
    station.admit_device(b, sim)
    assert station.workers[0].current_device is a and station.workers[1].current_device is b


def test_device_waits_when_everybody_is_busy():
    sim = make_sim()
    station = sim.stations_by_name["intake"]
    devices = [new_device(sim) for _ in range(3)]
    for d in devices:
        station.admit_device(d, sim)
    assert station.waiting_queue.waiting_devices == [devices[2]]
    assert len(end_events(sim)) == 2
    assert devices[2].started_service_station_names == set()


def test_waiting_device_is_served_in_arrival_order():
    sim = make_sim()
    station = sim.stations_by_name["packing"]  # one worker
    first, second, third = new_device(sim), new_device(sim), new_device(sim)
    for d in (first, second, third):
        station.admit_device(d, sim)
    assert station.waiting_queue.waiting_devices == [second, third]
    sim.current_time = 5
    station.release_worker(station.workers[0], sim)
    assert station.workers[0].current_device is second


def test_nothing_starts_from_minute_480():
    sim = make_sim()
    sim.current_time = 480
    station = sim.stations_by_name["intake"]
    d = new_device(sim)
    station.admit_device(d, sim)
    assert station.waiting_queue.waiting_devices == [d]
    assert end_events(sim) == []


def test_service_starts_just_before_480():
    sim = make_sim()
    sim.current_time = 479.99
    station = sim.stations_by_name["intake"]
    station.admit_device(new_device(sim), sim)
    assert len(end_events(sim)) == 1  # may end after 480; the engine will not process it


def test_start_next_service_fills_every_free_worker_in_one_call():
    sim = make_sim()
    station = sim.stations_by_name["intake"]
    for _ in range(3):
        station.waiting_queue.add_device(new_device(sim), 0)
    station.start_next_service(sim)
    assert len(end_events(sim)) == 2
    assert station.waiting_queue.waiting_count() == 1


def test_duration_comes_from_the_station_sampler_for_that_device():
    sim = make_sim()
    station = sim.stations_by_name["intake"]
    seen = []
    station.sample_service_duration = lambda device: seen.append(device) or 7.5
    d = new_device(sim)
    station.admit_device(d, sim)
    assert seen == [d]
    assert end_events(sim)[0].event_time == 7.5


def test_queue_waiting_area_is_updated_on_admit_and_take():
    sim = make_sim()
    station = sim.stations_by_name["packing"]
    station.admit_device(new_device(sim), sim)          # served at once
    sim.current_time = 2
    station.admit_device(new_device(sim), sim)          # waits from 2
    sim.current_time = 7
    station.release_worker(station.workers[0], sim)     # second leaves the queue at 7
    assert station.waiting_queue.queue_length_time_area == 5


# ---------------- release_worker ----------------

def test_release_frees_the_worker_and_adds_busy_time():
    sim = make_sim()
    station = sim.stations_by_name["packing"]
    worker = station.workers[0]
    station.admit_device(new_device(sim), sim)
    sim.current_time = 5
    station.release_worker(worker, sim)
    assert worker.is_free() and worker.total_busy_minutes == 5


def test_release_starts_the_next_waiting_device_and_schedules_its_end():
    sim = make_sim()
    station = sim.stations_by_name["packing"]
    worker = station.workers[0]
    station.admit_device(new_device(sim), sim)
    waiting = new_device(sim)
    station.admit_device(waiting, sim)
    sim.current_time = 5
    station.release_worker(worker, sim)
    assert worker.current_device is waiting
    assert [e.event_time for e in end_events(sim)] == [5, 10]


def test_release_at_480_frees_the_worker_but_starts_nothing():
    sim = make_sim()
    station = sim.stations_by_name["packing"]
    worker = station.workers[0]
    station.admit_device(new_device(sim), sim)
    waiting = new_device(sim)
    station.admit_device(waiting, sim)
    sim.current_time = 480
    station.release_worker(worker, sim)
    assert worker.is_free()
    assert station.waiting_queue.waiting_devices == [waiting]


def test_regular_worker_never_takes_a_break():
    sim = make_sim()
    station = sim.stations_by_name["packing"]
    for i in range(10):
        sim.current_time = i * 5
        station.admit_device(new_device(sim), sim)
        sim.current_time = i * 5 + 5
        station.release_worker(station.workers[0], sim)
    assert not any(isinstance(e, StubBreakEnd) for e in sim.future_event_list)


# ---------------- technician breaks ----------------

def repair_cycle(sim, station, tech, start):
    """One repair on this technician: admit, then release at start + 5."""
    sim.current_time = start
    station.admit_device(new_device(sim, start), sim)
    sim.current_time = start + 5
    tech.repairs_since_last_break += 1  # RepairEndEvent does this before release
    station.release_worker(tech, sim)


def one_technician_sim():
    cfg = Config().create_modified_copy(
        workers_per_station={**Config().workers_per_station, "short_repair": 1})
    return make_sim(cfg)


def test_break_starts_after_the_sixth_repair_and_ends_ten_minutes_later():
    sim = one_technician_sim()
    station = sim.stations_by_name["short_repair"]
    tech = station.workers[0]
    for i in range(6):
        repair_cycle(sim, station, tech, i * 5)
    assert tech.is_on_break
    [break_end] = [e for e in sim.future_event_list if isinstance(e, StubBreakEnd)]
    assert break_end.event_time == 30 + 10
    assert break_end.station is station and break_end.technician is tech


def test_no_break_before_the_sixth_repair():
    sim = one_technician_sim()
    station = sim.stations_by_name["short_repair"]
    tech = station.workers[0]
    for i in range(5):
        repair_cycle(sim, station, tech, i * 5)
    assert not tech.is_on_break


def test_technician_on_break_does_not_get_the_waiting_device():
    sim = one_technician_sim()
    station = sim.stations_by_name["short_repair"]
    tech = station.workers[0]
    for i in range(5):
        repair_cycle(sim, station, tech, i * 5)
    sim.current_time = 25
    station.admit_device(new_device(sim, 25), sim)       # 6th device, being repaired
    waiting = new_device(sim, 26)
    station.admit_device(waiting, sim)                   # waits
    sim.current_time = 30
    tech.repairs_since_last_break += 1
    station.release_worker(tech, sim)
    assert tech.is_on_break and tech.is_free() is False
    assert station.waiting_queue.waiting_devices == [waiting]


def test_counter_is_reset_only_when_the_break_ends():
    sim = one_technician_sim()
    station = sim.stations_by_name["short_repair"]
    tech = station.workers[0]
    for i in range(6):
        repair_cycle(sim, station, tech, i * 5)
    assert tech.repairs_since_last_break == 6
    sim.current_time = 40
    tech.end_break()
    assert tech.repairs_since_last_break == 0


def test_no_break_starts_at_480():
    sim = one_technician_sim()
    station = sim.stations_by_name["short_repair"]
    tech = station.workers[0]
    sim.current_time = 470
    station.admit_device(new_device(sim), sim)
    tech.repairs_since_last_break = 6
    sim.current_time = 480
    station.release_worker(tech, sim)
    assert not tech.is_on_break
    assert not any(isinstance(e, StubBreakEnd) for e in sim.future_event_list)


def test_break_just_before_480_is_allowed():
    sim = one_technician_sim()
    station = sim.stations_by_name["short_repair"]
    tech = station.workers[0]
    sim.current_time = 470
    station.admit_device(new_device(sim), sim)
    tech.repairs_since_last_break = 6
    sim.current_time = 479.9
    station.release_worker(tech, sim)
    assert tech.is_on_break


def test_break_length_comes_from_the_config():
    cfg = Config().create_modified_copy(break_duration_minutes=3, repairs_before_break=1)
    sim = make_sim(cfg)
    station = sim.stations_by_name["short_repair"]
    tech = station.workers[0]
    repair_cycle(sim, station, tech, 0)
    [break_end] = [e for e in sim.future_event_list if isinstance(e, StubBreakEnd)]
    assert break_end.event_time == 5 + 3


def test_break_end_event_is_looked_up_by_name():
    sim = one_technician_sim()
    del sim.event_classes["technician_break_end"]
    station = sim.stations_by_name["short_repair"]
    tech = station.workers[0]
    tech.repairs_since_last_break = 6
    sim.current_time = 5
    tech.current_device = None
    with pytest.raises(ValueError, match="technician_break_end"):
        tech.take_break_if_needed(station, sim)


# ---------------- a small day end to end ----------------

def test_small_day_runs_with_invariants_after_every_event():
    cfg = Config().create_modified_copy(repairs_before_break=2)
    classes = {name: type(f"End_{name}", (StubServiceEnd,), {}) for name in STATION_NAMES}
    classes["technician_break_end"] = StubBreakEnd
    sim = Simulation(cfg, 1, sampling_algorithms=FixedDurations(5.0), event_classes=classes,
                     check_each_event=True)
    sim.statistics = type("NoStatistics", (), {"close_day": lambda self, simulation: None})()
    sim.build_stations()
    for t in (1, 2, 3, 4, 5, 6):
        sim.schedule_event(StubArrival(t, "short_repair", count=2))
    sim.run_until_day_end()
    station = sim.stations_by_name["short_repair"]
    assert len(sim.all_devices) == 12
    assert station.waiting_queue.is_empty()
    assert all(w.is_free() or w.is_on_break for w in station.workers)
    # 12 repairs of 5 minutes each: busy time adds up exactly
    assert sum(w.total_busy_minutes for w in station.workers) == 60
    assert all(d.started_service_station_names == {"short_repair"} for d in sim.all_devices)
