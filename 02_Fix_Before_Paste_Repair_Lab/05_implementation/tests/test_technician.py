"""Checks for Technician. Expected values are computed by hand in the comments.
Run: python3 test_technician.py   (or with pytest)
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from worker import Worker, Technician


class FakeDevice:
    """Test stand-in for Device: serial number and repair end time (not part of the submission)."""

    def __init__(self, serial_number):
        self.serial_number = serial_number
        self.repair_end_time = None


def expect_value_error(action):
    try:
        action()
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_new_technician():
    technician = Technician(1, repairs_before_break=6)
    assert isinstance(technician, Worker)          # a technician is a kind of worker
    assert technician.is_free() is True
    assert technician.repairs_since_last_break == 0
    assert technician.is_on_break is False
    assert technician.is_blocked() is False


def test_start_serving_clears_repair_end_time():
    # a repeat repair: the device still carries the end time of its first repair
    technician = Technician(1, 6)
    device = FakeDevice(3)
    device.repair_end_time = 40.0
    technician.start_serving(device, 55.0)
    assert device.repair_end_time is None
    assert technician.is_blocked() is False        # repairing, not blocked
    assert technician.service_start_time == 55.0


def test_blocked_until_the_device_leaves():
    technician = Technician(1, 6)
    device = FakeDevice(3)
    technician.start_serving(device, 0)
    device.repair_end_time = 10                    # RepairEnd: queue full, device stays
    assert technician.is_blocked() is True
    assert technician.is_free() is False
    technician.finish_serving(14)                  # released by QualityCheckEnd at 14
    assert technician.is_blocked() is False
    assert technician.total_busy_minutes == 14     # 10 repair + 4 blocked (assumption 24)


def test_on_break_is_not_free_and_cannot_start():
    technician = Technician(1, 6)
    technician.start_break()
    assert technician.is_free() is False
    expect_value_error(lambda: technician.start_serving(FakeDevice(1), 5))


def test_needs_break_after_six_repairs():
    technician = Technician(1, 6)
    technician.repairs_since_last_break = 5
    assert technician.needs_break() is False
    technician.repairs_since_last_break = 6
    assert technician.needs_break() is True


def test_blocked_technician_cannot_start_a_break():
    technician = Technician(1, 6)
    device = FakeDevice(3)
    technician.start_serving(device, 0)
    device.repair_end_time = 10
    technician.repairs_since_last_break = 6
    expect_value_error(technician.start_break)     # R-604: only after the device left


def test_end_break_resets_the_counter():
    technician = Technician(1, 6)
    technician.repairs_since_last_break = 6
    technician.start_break()
    assert technician.repairs_since_last_break == 6     # not reset at the start
    technician.end_break()
    assert technician.is_on_break is False
    assert technician.repairs_since_last_break == 0     # reset at the end
    assert technician.is_free() is True


def test_end_break_when_not_on_break_raises():
    expect_value_error(Technician(1, 6).end_break)


def test_break_time_is_not_busy_time():
    technician = Technician(1, 6)
    technician.start_serving(FakeDevice(1), 0)
    technician.finish_serving(8)
    technician.start_break()
    technician.end_break()                         # break time is never added
    assert technician.total_busy_minutes == 8


def test_take_break_if_needed_waits_for_t6():
    technician = Technician(1, 6)
    try:
        technician.take_break_if_needed(None, None)
    except NotImplementedError:
        return
    raise AssertionError("expected NotImplementedError until T6 exists")


if __name__ == "__main__":
    tests = [value for name, value in sorted(globals().items()) if name.startswith("test_")]
    for test in tests:
        test()
        print("passed:", test.__name__)
    print(f"all {len(tests)} checks passed")
