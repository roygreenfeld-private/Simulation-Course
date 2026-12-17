"""The registry of event classes (T4 decision 34) and the same-minute priorities (decision 28)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from event import ServiceEndEvent
from event_registry import EXPECTED_EVENT_CLASS_NAMES, all_event_classes
from events_stations_5_7 import event_classes_for_stations_5_7


def test_the_registry_has_exactly_the_13_expected_keys():
    assert len(EXPECTED_EVENT_CLASS_NAMES) == 13
    assert set(all_event_classes()) == set(EXPECTED_EVENT_CLASS_NAMES)


def test_every_station_name_maps_to_a_service_end_event():
    classes = all_event_classes()
    for name in ("intake", "diagnosis", "short_repair", "complex_repair",
                 "quality_check", "packing", "pickup"):
        assert issubclass(classes[name], ServiceEndEvent), name


@pytest.mark.parametrize("name, priority", [
    ("quality_check", 0), ("packing", 0), ("pickup", 0), ("technician_break_end", 0),
    ("private_arrival", 1), ("pickup_arrival", 1),
    ("store_box_arrival", 2),
    ("pickup_patience_expiry", 3),
    ("shipment_departure", 4),
])
def test_same_minute_priorities_follow_decision_28(name, priority):
    assert all_event_classes()[name].same_time_priority == priority


def test_stations_5_7_do_not_overwrite_stations_1_4(monkeypatch):
    import event_registry
    monkeypatch.setattr(event_registry, "event_classes_for_stations_5_7",
                        lambda: {"intake": object})
    with pytest.raises(ValueError):
        event_registry.all_event_classes()


def test_a_missing_class_is_reported_before_the_day_starts(monkeypatch):
    import event_registry
    partial = event_classes_for_stations_5_7()
    del partial["pickup_arrival"]
    monkeypatch.setattr(event_registry, "event_classes_for_stations_5_7", lambda: partial)
    with pytest.raises(ValueError, match="pickup_arrival"):
        event_registry.all_event_classes()
