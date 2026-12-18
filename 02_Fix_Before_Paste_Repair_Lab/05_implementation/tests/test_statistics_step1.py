"""T9, step 1 of close_day: the open step of every queue is closed at minute 480.

Expected values are hand-computed (PD-20), see the comment above each test.
Run: python3 -m pytest test_statistics_step1.py
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from config import Config
from device import Device
from enums import DeviceSource, DeviceType
from event_registry import all_event_classes
from run_statistics import Statistics
from simulation import Simulation

DAY_END = 480


@pytest.fixture
def sim():
    simulation = Simulation(Config(), seed=1, event_classes=all_event_classes())
    simulation.prepare_day()
    simulation.statistics = Statistics(simulation.config)
    return simulation


def new_device(serial):
    device = Device(DeviceSource.PRIVATE, DeviceType.SPEAKER, 0.0, False, None)
    device.serial_number = serial
    return device


def close_step_1(sim):
    sim.statistics.complete_queue_areas(sim, DAY_END)


# Shipment queue: one device from 421 to 480, length 1 for 59 minutes -> area 59.
def test_shipment_queue_last_step_is_counted(sim):
    sim.shipment.waiting_queue.add_device(new_device(1), 421)
    assert sim.shipment.waiting_queue.queue_length_time_area == 0     # the step is still open
    close_step_1(sim)
    assert sim.shipment.waiting_queue.queue_length_time_area == 59
    assert sim.shipment.waiting_queue.average_queue_length(DAY_END) == pytest.approx(59 / 480)


# Diagnosis queue: device A waits 100..150 (area 50, closed by take), device B enters at 200
# and stays: length 1 for 280 minutes -> total 50 + 280 = 330.
def test_station_queue_adds_the_open_step_to_the_closed_one(sim):
    queue = sim.stations_by_name["diagnosis"].waiting_queue
    queue.add_device(new_device(1), 100)
    queue.take_next_device(150)
    queue.add_device(new_device(2), 200)
    assert queue.queue_length_time_area == 50
    close_step_1(sim)
    assert queue.queue_length_time_area == 330


# Length 2 from 300 to 480 in the quality queue -> area 360.
def test_a_longer_queue_is_weighted_by_its_length(sim):
    queue = sim.stations_by_name["quality_check"].waiting_queue
    queue.add_device(new_device(1), 300)
    queue.add_device(new_device(2), 300)
    close_step_1(sim)
    assert queue.queue_length_time_area == 360


def test_empty_queues_stay_at_zero(sim):
    close_step_1(sim)
    assert all(q.queue_length_time_area == 0 for q in Statistics.all_waiting_queues(sim))


def test_every_one_of_the_eight_queues_is_closed_at_480(sim):
    queues = Statistics.all_waiting_queues(sim)
    assert len(queues) == 8                      # 7 stations + shipment
    assert len({id(q) for q in queues}) == 8     # no queue is shared or missed
    close_step_1(sim)
    assert all(q.last_length_change_time == DAY_END for q in queues)


def test_close_day_cannot_run_twice(sim):
    sim.statistics.close_day(sim)               # all eight steps exist now: an empty day is fine
    with pytest.raises(RuntimeError, match="already called"):
        sim.statistics.close_day(sim)
