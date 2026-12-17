import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

import pytest

from config import STATION_NAMES, Config
from event import Event, ServiceEndEvent
from simulation import Simulation
from worker import Technician, Worker


def make_service_end_classes():
    return {name: type(f"End_{name}", (ServiceEndEvent,), {}) for name in STATION_NAMES}


class PrivateArrival(Event):
    same_time_priority = 1


class StoreBoxArrival(Event):
    same_time_priority = 2


class ShipmentDeparture(Event):
    same_time_priority = 4


def make_event_classes():
    classes = make_service_end_classes()
    classes.update(private_arrival=PrivateArrival, store_box_arrival=StoreBoxArrival,
                   shipment_departure=ShipmentDeparture)
    return classes


class NamedSampler:
    """Fake sampling: each station sampler returns its own station name."""

    def __init__(self, first_arrival=7.5):
        self.first_arrival = first_arrival
        self.asked_for_arrival_at = []

    def service_duration_sampler_for(self, station_name):
        return lambda device: station_name

    def sample_next_private_arrival_time(self, now):
        self.asked_for_arrival_at.append(now)
        return self.first_arrival


def make_sim(config=None, sampling=None, classes=None, seed=1):
    return Simulation(config or Config(), seed,
                      sampling_algorithms=sampling or NamedSampler(),
                      event_classes=classes or make_event_classes())


def pending(sim, event_class):
    return sorted(e.event_time for e in sim.future_event_list if type(e) is event_class)


# ---------------- build_stations ----------------

def test_seven_stations_with_the_contract_names():
    sim = make_sim()
    sim.build_stations()
    assert set(sim.stations_by_name) == set(STATION_NAMES)
    for name, station in sim.stations_by_name.items():
        assert station.station_name == name


def test_worker_counts_per_station():
    sim = make_sim()
    sim.build_stations()
    counts = {n: len(s.workers) for n, s in sim.stations_by_name.items()}
    assert counts == {"intake": 2, "diagnosis": 2, "short_repair": 2, "complex_repair": 2,
                      "quality_check": 1, "packing": 1, "pickup": 1}


def test_workers_are_numbered_from_one():
    sim = make_sim()
    sim.build_stations()
    for station in sim.stations_by_name.values():
        assert [w.worker_number for w in station.workers] == list(range(1, len(station.workers) + 1))


def test_only_repair_stations_have_technicians():
    sim = make_sim()
    sim.build_stations()
    for name, station in sim.stations_by_name.items():
        is_tech = [isinstance(w, Technician) for w in station.workers]
        assert all(is_tech) == (name in ("short_repair", "complex_repair"))
        assert any(is_tech) == (name in ("short_repair", "complex_repair"))
        assert all(isinstance(w, Worker) for w in station.workers)


def test_technicians_get_repairs_before_break_from_config():
    sim = make_sim(Config().create_modified_copy(repairs_before_break=4))
    sim.build_stations()
    assert all(t.repairs_before_break == 4 for t in sim.stations_by_name["short_repair"].workers)


def test_only_the_quality_queue_has_a_limit():
    sim = make_sim()
    sim.build_stations()
    limits = {n: s.waiting_queue.max_waiting_devices for n, s in sim.stations_by_name.items()}
    assert limits.pop("quality_check") == 6
    assert set(limits.values()) == {None}


def test_package_d_raises_the_quality_limit():
    sim = make_sim(Config().create_modified_copy(quality_queue_limit=12))
    sim.build_stations()
    assert sim.stations_by_name["quality_check"].waiting_queue.max_waiting_devices == 12


def test_package_a_adds_a_short_repair_technician_and_package_c_an_inspector():
    cfg = Config().create_modified_copy(
        workers_per_station={**Config().workers_per_station, "short_repair": 3, "quality_check": 2})
    sim = make_sim(cfg)
    sim.build_stations()
    assert len(sim.stations_by_name["short_repair"].workers) == 3
    assert len(sim.stations_by_name["quality_check"].workers) == 2
    assert len(sim.stations_by_name["complex_repair"].workers) == 2


def test_each_station_gets_its_own_event_class():
    classes = make_event_classes()
    sim = make_sim(classes=classes)
    sim.build_stations()
    for name, station in sim.stations_by_name.items():
        assert station.service_end_event_class is classes[name]


def test_each_station_gets_its_own_sampler():
    sim = make_sim()
    sim.build_stations()
    for name, station in sim.stations_by_name.items():
        assert station.sample_service_duration(None) == name


def test_queues_are_separate_objects():
    sim = make_sim()
    sim.build_stations()
    queues = [s.waiting_queue for s in sim.stations_by_name.values()]
    assert len({id(q) for q in queues}) == 7


def test_real_sampling_algorithms_provide_all_station_samplers():
    sim = Simulation(Config(), seed=1, event_classes=make_event_classes())
    sim.build_stations()
    assert all(callable(s.sample_service_duration) for s in sim.stations_by_name.values())


def test_building_twice_is_an_error():
    sim = make_sim()
    sim.build_stations()
    with pytest.raises(RuntimeError):
        sim.build_stations()


def test_package_h_flag_is_not_supported_yet():
    sim = make_sim(Config().create_modified_copy(prioritize_urgent_in_repair_queues=True))
    with pytest.raises(NotImplementedError):
        sim.build_stations()


def test_missing_event_class_is_reported_by_name():
    classes = make_event_classes()
    del classes["packing"]
    sim = make_sim(classes=classes)
    with pytest.raises(ValueError, match="packing"):
        sim.build_stations()


# ---------------- schedule_initial_events ----------------

def test_initial_event_counts():
    sim = make_sim()
    sim.schedule_initial_events()
    assert len(pending(sim, PrivateArrival)) == 1
    assert len(pending(sim, StoreBoxArrival)) == 7
    assert len(pending(sim, ShipmentDeparture)) == 8
    assert len(sim.future_event_list) == 16


def test_store_boxes_at_30_90_to_390():
    sim = make_sim()
    sim.schedule_initial_events()
    assert pending(sim, StoreBoxArrival) == [30, 90, 150, 210, 270, 330, 390]


def test_shipments_every_hour_up_to_480():
    sim = make_sim()
    sim.schedule_initial_events()
    assert pending(sim, ShipmentDeparture) == [60, 120, 180, 240, 300, 360, 420, 480]


def test_package_e_shipments_every_30_minutes():
    cfg = Config().create_modified_copy(shipment_departure_times=list(range(30, 481, 30)))
    sim = make_sim(cfg)
    sim.schedule_initial_events()
    assert pending(sim, ShipmentDeparture) == list(range(30, 481, 30))


def test_first_private_arrival_is_sampled_from_time_zero():
    sampling = NamedSampler(first_arrival=7.5)
    sim = make_sim(sampling=sampling)
    sim.schedule_initial_events()
    assert sampling.asked_for_arrival_at == [0]
    assert pending(sim, PrivateArrival) == [7.5]


def test_no_private_event_if_sampler_returns_none():
    sim = make_sim(sampling=NamedSampler(first_arrival=None))
    sim.schedule_initial_events()
    assert pending(sim, PrivateArrival) == []
    assert len(sim.future_event_list) == 15


def test_initial_events_get_creation_orders():
    sim = make_sim()
    sim.schedule_initial_events()
    assert sorted(e.creation_order for e in sim.future_event_list) == list(range(16))


def test_missing_initial_event_class_is_reported_by_name():
    classes = make_event_classes()
    del classes["store_box_arrival"]
    sim = make_sim(classes=classes)
    with pytest.raises(ValueError, match="store_box_arrival"):
        sim.schedule_initial_events()


def test_same_seed_gives_same_first_arrival():
    a = Simulation(Config(), seed=11, event_classes=make_event_classes())
    b = Simulation(Config(), seed=11, event_classes=make_event_classes())
    a.schedule_initial_events()
    b.schedule_initial_events()
    assert pending(a, PrivateArrival) == pending(b, PrivateArrival)
    assert 0 < pending(a, PrivateArrival)[0] < 420


# ---------------- prepare_day ----------------

def test_prepare_day_builds_and_schedules():
    sim = make_sim()
    sim.prepare_day()
    assert len(sim.stations_by_name) == 7
    assert len(sim.future_event_list) == 16
