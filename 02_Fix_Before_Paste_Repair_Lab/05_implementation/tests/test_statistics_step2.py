"""T9, step 2 of close_day: workers who still hold a device at minute 480.

Expected values are hand-computed (PD-20), see the comment above each test.
Run: python3 -m pytest test_statistics_step2.py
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


def worker_of(sim, station_name, number=1):
    return sim.stations_by_name[station_name].workers[number - 1]


def close_step_2(sim):
    sim.statistics.add_busy_minutes_of_working_staff(sim, DAY_END)


# Free worker: nothing is added.
def test_free_worker_is_unchanged(sim):
    clerk = worker_of(sim, "intake")
    clerk.total_busy_minutes = 30
    close_step_2(sim)
    assert clerk.total_busy_minutes == 30


# Started at 400 with 30 busy minutes before: 30 + (480 - 400) = 110.
def test_serving_worker_gets_the_time_until_480(sim):
    diagnostician = worker_of(sim, "diagnosis")
    diagnostician.total_busy_minutes = 30
    diagnostician.start_serving(new_device(1), 400)
    close_step_2(sim)
    assert diagnostician.total_busy_minutes == 110


# Blocked technician (T7 scenario 6): service from 3, repair ended at 63, still blocked at 480.
# The whole stay counts as busy (T4 assumption 24): 480 - 3 = 477.
def test_blocked_technician_is_counted_for_the_whole_stay(sim):
    technician = worker_of(sim, "complex_repair")
    device = new_device(6)
    technician.start_serving(device, 3)
    device.repair_end_time = 63
    assert technician.is_blocked()
    close_step_2(sim)
    assert technician.total_busy_minutes == 477


# On a break the technician holds no device: not busy.
def test_technician_on_a_break_is_not_busy(sim):
    technician = worker_of(sim, "short_repair")
    technician.total_busy_minutes = 50
    technician.start_break()
    close_step_2(sim)
    assert technician.total_busy_minutes == 50


# The device must stay at the worker, because steps 3-4 read it from there.
def test_the_device_stays_at_the_worker(sim):
    technician = worker_of(sim, "short_repair")
    device = new_device(1)
    technician.start_serving(device, 450)
    close_step_2(sim)
    assert technician.current_device is device
    assert technician.service_start_time == 450


# Two stations, three workers: 480-100 = 380, 480-200 = 280, the third is free.
def test_every_station_is_covered(sim):
    quality_inspector = worker_of(sim, "quality_check")
    packer = worker_of(sim, "packing")
    second_clerk = worker_of(sim, "intake", 2)
    quality_inspector.start_serving(new_device(1), 100)
    packer.start_serving(new_device(2), 200)
    close_step_2(sim)
    assert quality_inspector.total_busy_minutes == 380
    assert packer.total_busy_minutes == 280
    assert second_clerk.total_busy_minutes == 0


# Both technicians of one station are serving: 480-300 = 180 and 480-420 = 60.
def test_every_worker_of_a_station_is_covered(sim):
    first = worker_of(sim, "short_repair", 1)
    second = worker_of(sim, "short_repair", 2)
    first.start_serving(new_device(1), 300)
    second.start_serving(new_device(2), 420)
    close_step_2(sim)
    assert first.total_busy_minutes == 180
    assert second.total_busy_minutes == 60
