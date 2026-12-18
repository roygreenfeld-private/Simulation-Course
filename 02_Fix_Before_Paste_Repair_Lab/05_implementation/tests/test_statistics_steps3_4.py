"""T9, steps 3-4 of close_day: repair minutes and blocked minutes still open at minute 480.

Expected values are hand-computed (PD-20), see the comment above each test.
Run: python3 -m pytest test_statistics_steps3_4.py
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


def close_steps_3_and_4(sim):
    sim.statistics.add_open_repair_minutes(sim, DAY_END)
    sim.statistics.add_open_blocked_minutes(sim, DAY_END)


# Repair started at 450 and is still running: 480 - 450 = 30 billable minutes. Not blocked.
def test_a_running_repair_is_billed_until_480(sim):
    technician = worker_of(sim, "short_repair")
    device = new_device(1)
    technician.start_serving(device, 450)
    close_steps_3_and_4(sim)
    assert device.billable_repair_minutes == 30
    assert device.blocked_minutes == 0


# A repeat repair: the first repair (16 minutes) was billed when it ended; the second
# started at 400 and is still running: 16 + (480 - 400) = 96.
def test_a_repeat_repair_adds_to_the_minutes_already_billed(sim):
    technician = worker_of(sim, "complex_repair")
    device = new_device(1)
    device.billable_repair_minutes = 16
    technician.start_serving(device, 400)
    close_steps_3_and_4(sim)
    assert device.billable_repair_minutes == 96


# Blocked technician (T7 scenario 6): repair 3..63 was billed at its end (60 minutes);
# the device waits from 63. Billing stays 60, blocked time is 480 - 63 = 417.
def test_a_blocked_technician_adds_blocked_time_but_no_billing(sim):
    technician = worker_of(sim, "complex_repair")
    device = new_device(6)
    device.billable_repair_minutes = 60
    technician.start_serving(device, 3)
    device.repair_end_time = 63
    close_steps_3_and_4(sim)
    assert device.billable_repair_minutes == 60
    assert device.blocked_minutes == 417


# Blocked time that was already released earlier (20 minutes) is kept: 20 + 417 = 437.
def test_blocked_time_is_added_to_what_was_counted_before(sim):
    technician = worker_of(sim, "short_repair")
    device = new_device(1)
    device.blocked_minutes = 20
    technician.start_serving(device, 3)
    device.repair_end_time = 63
    close_steps_3_and_4(sim)
    assert device.blocked_minutes == 437


# Free technician, and technician on a break: no device, nothing to add.
def test_free_and_resting_technicians_change_nothing(sim):
    resting = worker_of(sim, "short_repair", 2)
    resting.start_break()
    close_steps_3_and_4(sim)       # must not raise
    assert worker_of(sim, "short_repair", 1).current_device is None


# Only repair stations bill repair minutes: a device in diagnosis is not touched.
def test_a_device_in_another_station_is_not_billed(sim):
    diagnostician = worker_of(sim, "diagnosis")
    device = new_device(1)
    diagnostician.start_serving(device, 400)
    close_steps_3_and_4(sim)
    assert device.billable_repair_minutes == 0
    assert device.blocked_minutes == 0


# Both stations, both technicians of the short station: 480-300 = 180, 480-420 = 60, 480-100 = 380.
def test_every_technician_of_both_repair_stations_is_covered(sim):
    devices = [new_device(k) for k in (1, 2, 3)]
    worker_of(sim, "short_repair", 1).start_serving(devices[0], 300)
    worker_of(sim, "short_repair", 2).start_serving(devices[1], 420)
    worker_of(sim, "complex_repair", 2).start_serving(devices[2], 100)
    close_steps_3_and_4(sim)
    assert [d.billable_repair_minutes for d in devices] == [180, 60, 380]


# The two steps are independent of the order of the technicians: one blocked, one repairing.
def test_blocked_and_repairing_technicians_side_by_side(sim):
    blocked_device, running_device = new_device(1), new_device(2)
    blocked_technician = worker_of(sim, "short_repair", 1)
    running_technician = worker_of(sim, "short_repair", 2)
    blocked_technician.start_serving(blocked_device, 10)
    blocked_device.repair_end_time = 40
    running_technician.start_serving(running_device, 460)
    close_steps_3_and_4(sim)
    assert (blocked_device.billable_repair_minutes, blocked_device.blocked_minutes) == (0, 440)
    assert (running_device.billable_repair_minutes, running_device.blocked_minutes) == (20, 0)
