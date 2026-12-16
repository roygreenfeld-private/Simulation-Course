"""Checks for Worker. Expected values are computed by hand in the comments.
Run: python3 test_worker.py   (or with pytest)
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from worker import Worker


class FakeDevice:
    """Test stand-in for Device: only a serial number (not part of the submission)."""

    def __init__(self, serial_number):
        self.serial_number = serial_number


def test_new_worker_is_free_and_idle():
    worker = Worker(1)
    assert worker.worker_number == 1
    assert worker.is_free() is True
    assert worker.current_device is None
    assert worker.service_start_time is None
    assert worker.total_busy_minutes == 0


def test_start_serving_holds_the_device():
    worker = Worker(1)
    device = FakeDevice(7)
    worker.start_serving(device, 10.0)
    assert worker.is_free() is False
    assert worker.current_device is device
    assert worker.service_start_time == 10.0


def test_finish_serving_adds_time_and_frees():
    # service [10, 12.5] -> busy 2.5
    worker = Worker(1)
    worker.start_serving(FakeDevice(7), 10.0)
    worker.finish_serving(12.5)
    assert worker.total_busy_minutes == 2.5
    assert worker.is_free() is True
    assert worker.current_device is None
    assert worker.service_start_time is None


def test_busy_time_accumulates_over_services():
    # [0, 3] and [5, 9] -> busy 3 + 4 = 7 (the idle gap [3, 5] is not counted)
    worker = Worker(2)
    worker.start_serving(FakeDevice(1), 0)
    worker.finish_serving(3)
    worker.start_serving(FakeDevice(2), 5)
    worker.finish_serving(9)
    assert worker.total_busy_minutes == 7


def test_start_serving_when_busy_raises():
    worker = Worker(1)
    worker.start_serving(FakeDevice(1), 0)
    try:
        worker.start_serving(FakeDevice(2), 1)
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_finish_serving_when_free_raises():
    worker = Worker(1)
    try:
        worker.finish_serving(5)
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_regular_worker_takes_no_break():
    # station and simulation are not used by a regular worker
    worker = Worker(1)
    worker.take_break_if_needed(None, None)
    assert worker.is_free() is True
    assert worker.total_busy_minutes == 0


if __name__ == "__main__":
    tests = [value for name, value in sorted(globals().items()) if name.startswith("test_")]
    for test in tests:
        test()
        print("passed:", test.__name__)
    print(f"all {len(tests)} checks passed")
