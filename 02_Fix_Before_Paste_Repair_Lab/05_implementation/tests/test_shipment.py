"""Shipment (T4 decision 24): a waiting line for packed store devices, loaded with skipping.

Hand-computed cases of T8_test_scenarios.md (unit tests, ת-16ב).
Run: python3 -m pytest test_shipment.py
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from config import Config
from device import Device
from enums import DeviceSource, DeviceType
from shipment import Shipment

PROJECTOR, SPEAKER, CAMERA = DeviceType.PROJECTOR, DeviceType.SPEAKER, DeviceType.CAMERA


def packed(serial, device_type, packing_end_time):
    device = Device(DeviceSource.STORE, device_type, 0.0, False, None)
    device.serial_number = serial
    device.packing_end_time = packing_end_time
    return device


def shipment_with(devices, capacity=None):
    config = Config()
    if capacity is not None:
        config = config.create_modified_copy(shipment_capacity_units=capacity)
    shipment = Shipment(config)
    for device in devices:
        shipment.add_packed_device(device, device.packing_end_time)
    return shipment


def serials(devices):
    return [d.serial_number for d in devices]


def test_capacity_is_counted_in_units_not_in_devices():
    shipment = shipment_with([packed(k, PROJECTOR, k) for k in range(1, 6)])   # 5 x 2 units
    assert serials(shipment.load_next_shipment(100)) == [1, 2, 3, 4]           # 8 units
    assert serials(shipment.waiting_queue.waiting_devices) == [5]


def test_a_device_that_does_not_fit_is_skipped_and_keeps_its_place():
    order = [PROJECTOR, PROJECTOR, PROJECTOR, CAMERA, PROJECTOR, SPEAKER]
    shipment = shipment_with([packed(k + 1, t, k + 1) for k, t in enumerate(order)])
    loaded = shipment.load_next_shipment(100)
    assert serials(loaded) == [1, 2, 3, 4, 6]          # 2+2+2+1, device 5 (2) skipped, then 1
    assert serials(shipment.waiting_queue.waiting_devices) == [5]
    shipment.add_packed_device(packed(7, SPEAKER, 101), 101)
    assert serials(shipment.waiting_queue.waiting_devices) == [5, 7]   # 5 stays ahead of 7
    assert serials(shipment.load_next_shipment(120)) == [5, 7]


def test_scanning_continues_after_a_skip_until_the_capacity_is_used():
    shipment = shipment_with([packed(1, PROJECTOR, 1), packed(2, PROJECTOR, 2)], capacity=3)
    shipment.add_packed_device(packed(3, SPEAKER, 3), 3)
    assert serials(shipment.load_next_shipment(10)) == [1, 3]


def test_tie_in_packing_end_time_is_broken_by_serial_number():
    late_serial = packed(9, SPEAKER, 50)
    early_serial = packed(4, SPEAKER, 50)
    shipment = Shipment(Config().create_modified_copy(shipment_capacity_units=2))
    shipment.add_packed_device(late_serial, 50)        # inserted first, but serial 9
    shipment.add_packed_device(early_serial, 50)
    assert serials(shipment.load_next_shipment(60)) == [4, 9]


def test_loading_follows_packing_end_time_even_if_added_in_another_order():
    shipment = Shipment(Config().create_modified_copy(shipment_capacity_units=2))
    shipment.add_packed_device(packed(1, SPEAKER, 50), 50)
    shipment.add_packed_device(packed(2, SPEAKER, 40), 50)    # packed earlier, recorded later
    shipment.add_packed_device(packed(3, SPEAKER, 45), 50)
    assert serials(shipment.load_next_shipment(60)) == [2, 3]


def test_an_empty_departure_is_not_an_error():
    shipment = Shipment(Config())
    assert shipment.load_next_shipment(60) == []


def test_loading_updates_the_queue_area_before_each_removal():
    shipment = shipment_with([packed(1, SPEAKER, 50), packed(2, SPEAKER, 55)])
    shipment.load_next_shipment(60)                    # [50,55] length 1, [55,60] length 2
    assert shipment.waiting_queue.queue_length_time_area == 15


def test_capacity_and_units_come_from_the_config():
    config = Config().create_modified_copy(
        shipment_capacity_units=4,
        shipment_units_by_type={SPEAKER: 1, PROJECTOR: 3, CAMERA: 1})
    shipment = Shipment(config)
    for device in (packed(1, PROJECTOR, 1), packed(2, PROJECTOR, 2), packed(3, CAMERA, 3)):
        shipment.add_packed_device(device, device.packing_end_time)
    assert serials(shipment.load_next_shipment(10)) == [1, 3]   # 3 + 1; the second projector skipped


def test_only_packed_store_devices_can_wait_for_a_shipment():
    shipment = Shipment(Config())
    private = Device(DeviceSource.PRIVATE, SPEAKER, 0.0, False, None)
    private.packing_end_time = 5
    with pytest.raises(ValueError):
        shipment.add_packed_device(private, 5)
    not_packed = Device(DeviceSource.STORE, SPEAKER, 0.0, False, None)
    with pytest.raises(ValueError):
        shipment.add_packed_device(not_packed, 5)
