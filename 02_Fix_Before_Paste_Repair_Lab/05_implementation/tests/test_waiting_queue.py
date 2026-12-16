"""Checks for WaitingQueue. Expected values are computed by hand in the comments.
Run: python3 test_waiting_queue.py   (or with pytest)
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from waiting_queue import WaitingQueue


class FakeDevice:
    """Test stand-in for Device: only a serial number (not part of the submission)."""

    def __init__(self, serial_number):
        self.serial_number = serial_number


def test_time_average_length_hand_example():
    # t=0 add (L=1), t=2 add (L=2), t=5 take (L=1), t=9 take (L=0), close at t=10
    # area = 1*2 + 2*3 + 1*4 + 0*1 = 12, average over T=10 is 1.2
    queue = WaitingQueue()
    a, b = FakeDevice(1), FakeDevice(2)
    queue.add_device(a, 0)
    queue.add_device(b, 2)
    assert queue.take_next_device(5) is a
    assert queue.take_next_device(9) is b
    queue.update_length_area(10)
    assert queue.queue_length_time_area == 12
    assert queue.average_queue_length(10) == 1.2


def test_fifo_order():
    queue = WaitingQueue()
    devices = [FakeDevice(n) for n in range(1, 5)]
    for device in devices:
        queue.add_device(device, 0)
    assert [queue.take_next_device(1) for _ in range(4)] == devices


def test_remove_device_from_the_middle_keeps_order():
    queue = WaitingQueue()
    a, b, c = FakeDevice(1), FakeDevice(2), FakeDevice(3)
    for device in (a, b, c):
        queue.add_device(device, 0)
    assert queue.remove_device(b, 4) is True
    assert queue.waiting_devices == [a, c]
    assert queue.queue_length_time_area == 3 * 4      # L=3 during [0,4]


def test_remove_device_not_waiting_changes_nothing():
    # A stale patience event: the device already left the queue
    queue = WaitingQueue()
    a, b = FakeDevice(1), FakeDevice(2)
    queue.add_device(a, 0)
    area_before = queue.queue_length_time_area
    time_before = queue.last_length_change_time
    assert queue.remove_device(b, 7) is False
    assert queue.queue_length_time_area == area_before
    assert queue.last_length_change_time == time_before
    assert queue.waiting_devices == [a]


def test_is_full_with_and_without_limit():
    limited = WaitingQueue(max_waiting_devices=6)
    unlimited = WaitingQueue()
    for n in range(6):
        assert limited.is_full() is False
        limited.add_device(FakeDevice(n), 0)
        unlimited.add_device(FakeDevice(n), 0)
    assert limited.is_full() is True      # 6 waiting = full (the device in service is not counted)
    assert unlimited.is_full() is False   # no limit is never full
    assert limited.waiting_count() == 6


def test_take_from_empty_queue_raises():
    queue = WaitingQueue()
    try:
        queue.take_next_device(0)
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_empty_period_adds_no_area_but_moves_time():
    queue = WaitingQueue()
    queue.update_length_area(5)           # empty during [0,5]
    assert queue.queue_length_time_area == 0
    assert queue.last_length_change_time == 5
    queue.add_device(FakeDevice(1), 5)
    queue.update_length_area(8)           # L=1 during [5,8]
    assert queue.queue_length_time_area == 3


if __name__ == "__main__":
    tests = [value for name, value in sorted(globals().items()) if name.startswith("test_")]
    for test in tests:
        test()
        print("passed:", test.__name__)
    print(f"all {len(tests)} checks passed")
