"""Checks for Station.find_lowest_numbered_free_worker and the constructor.
Run: python3 test_station.py   (or with pytest)
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from station import Station
from waiting_queue import WaitingQueue
from worker import Worker, Technician


class FakeDevice:
    """Test stand-in for Device (not part of the submission)."""

    def __init__(self, serial_number):
        self.serial_number = serial_number
        self.repair_end_time = None


def make_station(workers, name="intake"):
    # event class and duration function are not used by these checks
    return Station(name, workers, WaitingQueue(), None, None)


def test_both_free_choose_number_one():
    station = make_station([Worker(1), Worker(2)])
    assert station.find_lowest_numbered_free_worker().worker_number == 1


def test_number_one_busy_choose_number_two():
    first, second = Worker(1), Worker(2)
    first.start_serving(FakeDevice(1), 0)
    station = make_station([first, second])
    assert station.find_lowest_numbered_free_worker() is second


def test_nobody_free_returns_none():
    first, second = Worker(1), Worker(2)
    first.start_serving(FakeDevice(1), 0)
    second.start_serving(FakeDevice(2), 0)
    assert make_station([first, second]).find_lowest_numbered_free_worker() is None


def test_choice_does_not_depend_on_list_order():
    station = make_station([Worker(2), Worker(1)])
    assert station.find_lowest_numbered_free_worker().worker_number == 1


def test_technician_on_break_is_skipped():
    first, second = Technician(1, 6), Technician(2, 6)
    first.start_break()
    station = make_station([first, second], name="short_repair")
    assert station.find_lowest_numbered_free_worker() is second


def test_blocked_technician_is_skipped():
    first, second = Technician(1, 6), Technician(2, 6)
    device = FakeDevice(5)
    first.start_serving(device, 0)
    device.repair_end_time = 10            # repair ended, quality queue full: blocked
    station = make_station([first, second], name="complex_repair")
    assert station.find_lowest_numbered_free_worker() is second


def test_station_keeps_its_own_copy_of_the_workers_list():
    workers = [Worker(1), Worker(2)]
    station = make_station(workers)
    workers.append(Worker(3))              # a later change by the caller
    assert len(station.workers) == 2


def test_constructor_fields():
    queue = WaitingQueue(max_waiting_devices=6)
    duration = lambda device: 4.0
    station = Station("quality_check", [Worker(1)], queue, None, duration)
    assert station.station_name == "quality_check"
    assert station.waiting_queue is queue
    assert station.sample_service_duration(FakeDevice(1)) == 4.0


if __name__ == "__main__":
    tests = [value for name, value in sorted(globals().items()) if name.startswith("test_")]
    for test in tests:
        test()
        print("passed:", test.__name__)
    print(f"all {len(tests)} checks passed")
