"""Unit tests for the Event base class (T6, part 1).

Each test states the problem it guards against and the expected result.
Dummy subclasses stand in for the real events of T7/T8; their priorities
follow decision 28 in the T4 log.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

import heapq
import random

import pytest

from event import Event  # adjust to the import path used in the repo


# ---------- dummy event types (one per priority level, decision 28) ----------

class DummyServiceEnd(Event):
    same_time_priority = 0

class DummyPrivateArrival(Event):
    same_time_priority = 1

class DummyStoreBoxArrival(Event):
    same_time_priority = 2

class DummyPatienceExpiry(Event):
    same_time_priority = 3

class DummyShipment(Event):
    same_time_priority = 4

class EventWithoutPriority(Event):
    """A subclass that forgot to set same_time_priority."""

class RecordingEvent(Event):
    """A correctly implemented subclass: records its time when processed."""
    same_time_priority = 0

    def process_event(self, simulation):
        simulation.append(self.event_time)


# ---------- helpers ----------

def push_with_creation_order(events):
    """Give each event its creation order (as the simulation will) and push it."""
    future_event_list = []
    for order, event in enumerate(events):
        event.creation_order = order
        heapq.heappush(future_event_list, event)
    return future_event_list


def pop_all(future_event_list):
    return [heapq.heappop(future_event_list) for _ in range(len(future_event_list))]


def describe(events):
    return [(type(event).__name__, event.creation_order) for event in events]


# ---------- 1. same minute: time, then priority, then creation order ----------

def test_same_minute_events_leave_in_required_order():
    future_event_list = push_with_creation_order([
        DummyShipment(60), DummyPrivateArrival(60), DummyServiceEnd(60),
        DummyServiceEnd(59.5), DummyPrivateArrival(60),
    ])
    assert describe(pop_all(future_event_list)) == [
        ("DummyServiceEnd", 3),      # 59.5: earliest time
        ("DummyServiceEnd", 2),      # 60, priority 0
        ("DummyPrivateArrival", 1),  # 60, priority 1, registered first
        ("DummyPrivateArrival", 4),  # 60, priority 1, registered later
        ("DummyShipment", 0),        # 60, priority 4, although registered first
    ]


# ---------- 2. base class has no handling logic ----------

def test_base_event_cannot_be_processed():
    with pytest.raises(NotImplementedError):
        Event(5).process_event(simulation=None)


# ---------- 3. the full PDF ladder in one minute ----------

def test_full_priority_ladder_in_one_minute():
    future_event_list = push_with_creation_order([
        DummyShipment(100), DummyPatienceExpiry(100), DummyStoreBoxArrival(100),
        DummyPrivateArrival(100), DummyServiceEnd(100),
    ])
    assert [type(e).__name__ for e in pop_all(future_event_list)] == [
        "DummyServiceEnd", "DummyPrivateArrival", "DummyStoreBoxArrival",
        "DummyPatienceExpiry", "DummyShipment",
    ]


# ---------- 4. time is compared before priority ----------

def test_earlier_time_wins_over_lower_priority():
    future_event_list = push_with_creation_order([
        DummyServiceEnd(60), DummyShipment(59.9),
    ])
    assert [type(e).__name__ for e in pop_all(future_event_list)] == [
        "DummyShipment", "DummyServiceEnd",
    ]


# ---------- 5. PDF rule: private customer before store box ----------

def test_private_arrival_before_store_box_in_same_minute():
    future_event_list = push_with_creation_order([
        DummyStoreBoxArrival(90), DummyPrivateArrival(90),
    ])
    assert [type(e).__name__ for e in pop_all(future_event_list)] == [
        "DummyPrivateArrival", "DummyStoreBoxArrival",
    ]


# ---------- 6. no rounding of continuous times ----------

def test_very_close_times_are_not_treated_as_equal():
    future_event_list = push_with_creation_order([
        DummyServiceEnd(60.0000001), DummyShipment(60),
    ])
    assert [type(e).__name__ for e in pop_all(future_event_list)] == [
        "DummyShipment", "DummyServiceEnd",
    ]


# ---------- 7. creation order 0 is a valid value ----------

def test_creation_order_zero_sorts_first():
    later = DummyPrivateArrival(60)
    later.creation_order = 1
    first = DummyPrivateArrival(60)
    first.creation_order = 0
    future_event_list = []
    heapq.heappush(future_event_list, later)
    heapq.heappush(future_event_list, first)
    assert heapq.heappop(future_event_list) is first


# ---------- 8. event that bypassed the simulation (no creation order) ----------

def test_event_without_creation_order_fails_on_full_tie():
    scheduled = DummyPrivateArrival(60)
    scheduled.creation_order = 0
    unscheduled = DummyPrivateArrival(60)
    with pytest.raises(TypeError):
        _ = unscheduled < scheduled


def test_missing_creation_order_goes_unnoticed_when_times_differ():
    # Documents a limitation: tuple comparison stops at the first difference,
    # so the missing value is never compared. The simulation must therefore
    # validate events when they are scheduled (part 3).
    scheduled = DummyPrivateArrival(60)
    scheduled.creation_order = 0
    unscheduled = DummyPrivateArrival(59)
    assert unscheduled < scheduled


# ---------- 9. subclass that forgot its priority ----------

def test_subclass_without_priority_fails_on_time_tie():
    without_priority = EventWithoutPriority(60)
    without_priority.creation_order = 0
    arrival = DummyPrivateArrival(60)
    arrival.creation_order = 1
    with pytest.raises(TypeError):
        _ = without_priority < arrival


# ---------- 10. large random mix ----------

def test_large_random_mix_matches_manual_sort():
    random_source = random.Random(2027)
    event_classes = [DummyServiceEnd, DummyPrivateArrival, DummyStoreBoxArrival,
                     DummyPatienceExpiry, DummyShipment]
    events = []
    for _ in range(1000):
        event_class = event_classes[int(random_source.random() * len(event_classes))]
        event_time = int(random_source.random() * 481)  # whole minutes -> many ties
        events.append(event_class(event_time))

    future_event_list = push_with_creation_order(events)
    expected = sorted(
        events,
        key=lambda e: (e.event_time, e.same_time_priority, e.creation_order),
    )
    assert pop_all(future_event_list) == expected


# ---------- 11. a correctly implemented subclass works ----------

def test_implemented_subclass_is_processed():
    processed_times = []  # stands in for the simulation object
    RecordingEvent(12.5).process_event(processed_times)
    assert processed_times == [12.5]


# ---------- 12. readable trace line ----------

def test_repr_shows_type_time_priority_and_order():
    event = DummyShipment(60)
    event.creation_order = 7
    assert repr(event) == "DummyShipment(time=60.00, priority=4, order=7)"
