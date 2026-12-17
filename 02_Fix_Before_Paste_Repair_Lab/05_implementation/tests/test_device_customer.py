import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

import pytest

from config import Config
from customer import Customer
from device import Device
from enums import DeviceSource, DeviceType


@pytest.fixture
def config():
    return Config()


def make_device(source=DeviceSource.PRIVATE, urgent=False, arrival=100.0, customer=None):
    return Device(source, DeviceType.SPEAKER, arrival, urgent, customer)


# ---------------- Device: initial state ----------------

def test_initial_values_match_t7_handoff():
    d = make_device(customer=Customer(20))
    assert d.serial_number is None
    assert d.repair_route is None
    assert d.failed_inspections_count == 0
    assert d.repair_end_time is None
    assert d.packing_end_time is None
    assert d.billable_repair_minutes == 0
    assert d.blocked_minutes == 0
    assert d.started_service_station_names == set()
    assert d.final_status is None


def test_store_device_has_no_customer_and_is_not_urgent():
    d = make_device(source=DeviceSource.STORE)
    assert d.customer is None
    assert d.is_urgent is False


def test_station_names_set_is_not_shared_between_devices():
    a, b = make_device(), make_device()
    a.started_service_station_names.add("intake")
    assert b.started_service_station_names == set()


# ---------------- Device: deadline, lateness, revenue ----------------

@pytest.mark.parametrize("source, urgent, commitment, revenue", [
    (DeviceSource.PRIVATE, False, 180, 160),
    (DeviceSource.PRIVATE, True, 100, 230),
    (DeviceSource.STORE, False, 240, 140),
])
def test_deadline_and_revenue_by_kind(config, source, urgent, commitment, revenue):
    d = make_device(source=source, urgent=urgent, arrival=50.0)
    assert d.delivery_deadline(config) == 50.0 + commitment
    assert d.revenue(config) == revenue


def test_delivery_exactly_at_deadline_is_not_late(config):
    d = make_device(arrival=0.0)
    assert d.is_late(180.0, config) is False


def test_delivery_after_deadline_is_late(config):
    d = make_device(arrival=0.0)
    assert d.is_late(180.0001, config) is True


def test_urgent_has_the_shorter_deadline(config):
    urgent = make_device(urgent=True, arrival=0.0)
    assert urgent.is_late(150.0, config) is True
    assert make_device(arrival=0.0).is_late(150.0, config) is False


def test_late_device_still_earns_full_revenue(config):
    d = make_device(arrival=0.0)
    assert d.is_late(500.0, config) is True
    assert d.revenue(config) == 160


def test_deadline_follows_a_modified_config(config):
    changed = config.create_modified_copy(delivery_commitment_regular=120)
    d = make_device(arrival=10.0)
    assert d.delivery_deadline(changed) == 130.0
    assert d.delivery_deadline(config) == 190.0


def test_deadline_uses_arrival_time_not_start_of_day(config):
    assert make_device(arrival=300.5).delivery_deadline(config) == 480.5


# ---------------- Customer ----------------

def test_customer_initial_state():
    c = Customer(14)
    assert c.intake_patience_minutes == 14
    assert c.current_visit_token == 0


def test_first_visit_token_is_one():
    assert Customer(20).start_new_pickup_visit() == 1


def test_tokens_increase_by_one_each_visit():
    c = Customer(20)
    assert [c.start_new_pickup_visit() for _ in range(3)] == [1, 2, 3]


def test_current_token_is_current():
    c = Customer(20)
    token = c.start_new_pickup_visit()
    assert c.is_current_visit(token) is True


def test_old_token_is_stale_after_a_new_visit():
    c = Customer(20)
    first = c.start_new_pickup_visit()
    c.start_new_pickup_visit()
    assert c.is_current_visit(first) is False


def test_no_visit_started_means_no_token_is_valid_visit_zero_only():
    c = Customer(20)
    assert c.is_current_visit(1) is False


def test_two_customers_have_independent_tokens():
    a, b = Customer(20), Customer(20)
    a.start_new_pickup_visit()
    a.start_new_pickup_visit()
    assert b.current_visit_token == 0
    assert b.start_new_pickup_visit() == 1
