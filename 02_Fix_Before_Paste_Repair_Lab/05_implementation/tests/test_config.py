"""Unit tests for Config (T6, part 2)."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

import pytest

from config import Config, STATION_NAMES  # adjust import path
from enums import DeviceType, RepairRoute


# ---------- 1. current-state values match the PDF ----------

def test_current_state_values_match_the_pdf():
    config = Config()
    assert config.urgent_probability == pytest.approx(0.295)       # group 59
    assert config.day_end_minutes == 480
    assert config.last_arrival_minute == 420
    assert config.store_box_times == [30, 90, 150, 210, 270, 330, 390]
    assert config.shipment_departure_times == [60, 120, 180, 240, 300, 360, 420, 480]
    assert config.quality_queue_limit == 6
    assert config.workers_per_station["quality_check"] == 1
    assert config.workers_per_station["short_repair"] == 2
    assert config.first_failure_probability_by_route[RepairRoute.SHORT] == 0.12
    assert config.complex_repair_probability_by_type[DeviceType.PROJECTOR] == 0.50
    assert config.shipment_units_by_type[DeviceType.PROJECTOR] == 2
    assert config.package_cost_per_day == 0


def test_device_type_order_matches_t3():
    assert list(Config().device_type_probabilities) == [
        DeviceType.SPEAKER, DeviceType.PROJECTOR, DeviceType.CAMERA,
    ]


# ---------- 2. modified copy: only the requested change ----------

def test_modified_copy_changes_only_requested_parameters():
    current = Config()
    package_d = current.create_modified_copy(quality_queue_limit=12, package_cost_per_day=100)
    assert package_d.quality_queue_limit == 12
    assert package_d.package_cost_per_day == 100
    assert package_d.workers_per_station == current.workers_per_station
    assert current.quality_queue_limit == 6          # original untouched


def test_copy_does_not_share_lists_or_dicts_with_original():
    current = Config()
    package = current.create_modified_copy(package_cost_per_day=240)
    package.workers_per_station["short_repair"] = 3
    package.shipment_departure_times.append(999)
    assert current.workers_per_station["short_repair"] == 2
    assert 999 not in current.shipment_departure_times


# ---------- 3. typo in a parameter name ----------

def test_unknown_parameter_name_raises():
    with pytest.raises(AttributeError):
        Config().create_modified_copy(quality_que_limit=12)


# ---------- 4. the packages from the PDF can be expressed ----------

def test_package_e_departures_every_30_minutes():
    package_e = Config().create_modified_copy(shipment_departure_times=list(range(30, 481, 30)))
    assert package_e.shipment_departure_times[0] == 30
    assert package_e.shipment_departure_times[-1] == 480
    assert len(package_e.shipment_departure_times) == 16


def test_packages_f_and_g_together_use_the_pdf_values():
    package = Config().create_modified_copy(
        short_repair_duration_factor=0.8,
        first_failure_probability_by_route={RepairRoute.SHORT: 0.15, RepairRoute.COMPLEX: 0.10},
    )
    assert package.first_failure_probability_by_route[RepairRoute.SHORT] == 0.15
    assert package.second_failure_probability == 0.05   # unchanged in every package


def test_package_a_adds_a_short_repair_technician():
    workers = dict(Config().workers_per_station, short_repair=3)
    package_a = Config().create_modified_copy(workers_per_station=workers)
    assert package_a.workers_per_station["short_repair"] == 3


# ---------- 5. invalid values are rejected ----------

@pytest.mark.parametrize("changes", [
    {"urgent_probability": 1.2},
    {"second_failure_probability": -0.1},
    {"device_type_probabilities": {DeviceType.SPEAKER: 0.5, DeviceType.PROJECTOR: 0.3,
                                   DeviceType.CAMERA: 0.3}},           # sums to 1.1
    {"complex_repair_probability_by_type": {DeviceType.SPEAKER: 0.25,
                                            DeviceType.PROJECTOR: 0.50}},  # camera missing
    {"first_failure_probability_by_route": {RepairRoute.SHORT: 0.12}},  # complex missing
    {"shipment_departure_times": [60, 180, 120]},                      # not increasing
    {"shipment_departure_times": [60, 60, 120]},                       # duplicate
    {"shipment_departure_times": [60, 540]},                           # after closing
    {"store_box_times": [30, 450]},                                    # after last arrival
    {"private_arrival_segments": [(0, 120, 4), (130, 420, 3)]},        # gap
    {"private_arrival_segments": [(0, 120, 4), (120, 400, 3)]},        # ends before 420
    {"private_arrival_segments": [(0, 420, 0)]},                       # zero mean
    {"quality_queue_limit": 0},
    {"short_repair_duration_factor": 0},
    {"shipment_capacity_units": 1},                                    # projector needs 2
    # a distribution that sums to 1 but holds a negative entry
    {"device_type_probabilities": {DeviceType.SPEAKER: 1.5, DeviceType.PROJECTOR: -0.25,
                                   DeviceType.CAMERA: -0.25}},
    {"store_box_size_probabilities": {3: 1.2, 4: -0.2, 5: 0.0, 6: 0.0}},
    {"store_box_size_probabilities": {0: 0.5, 4: 0.5}},                # box of zero devices
    {"store_box_size_probabilities": {3.5: 0.5, 4: 0.5}},              # fractional box size
    # reversed or empty ranges would produce negative or constant durations
    {"intake_duration_range": (3, 1)},
    {"pickup_arrival_delay_range": (10, 10)},
    {"pickup_service_duration_range": (-1, 2.5)},
    # parameters that must be positive
    {"diagnosis_rate": -0.2},
    {"packing_std": 0},
    {"complex_repair_std": -1},
    {"intake_patience_urgent": 0},
    {"repairs_before_break": 0},                                       # break before any repair
    # parameters that must not be negative
    {"break_duration_minutes": -1},
    {"package_cost_per_day": -100},
    {"penalty_late": -20},
])
def test_invalid_parameters_are_rejected(changes):
    with pytest.raises(ValueError):
        Config().create_modified_copy(**changes)


def test_workers_must_cover_every_station_with_at_least_one():
    without_pickup = {name: 1 for name in STATION_NAMES if name != "pickup"}
    with pytest.raises(ValueError):
        Config().create_modified_copy(workers_per_station=without_pickup)
    zero_packers = dict(Config().workers_per_station, packing=0)
    with pytest.raises(ValueError):
        Config().create_modified_copy(workers_per_station=zero_packers)


# ---------- 6. a failed copy leaves the original valid ----------

def test_failed_modification_does_not_change_original():
    current = Config()
    with pytest.raises(ValueError):
        current.create_modified_copy(quality_queue_limit=0)
    assert current.quality_queue_limit == 6
    current.validate()  # still valid
