"""Closed value sets used across the simulation (T4, decision 32.5).

An Enum member is either valid or raises an error immediately,
unlike a string, where a typo passes silently.
The string values only make trace output readable.
"""

from enum import Enum


class DeviceSource(Enum):
    PRIVATE = "private"
    STORE = "store"


class DeviceType(Enum):
    # Order matches the inverse-transform order in T3 (speaker, projector, camera).
    SPEAKER = "speaker"
    PROJECTOR = "projector"
    CAMERA = "camera"


class RepairRoute(Enum):
    SHORT = "short"
    COMPLEX = "complex"


class FinalStatus(Enum):
    # The 50 ILS penalty for NOT_COMPLETED depends on whether intake started
    # (Device.started_service_station_names), so there is a single value.
    DELIVERED = "delivered"
    DELIVERED_LATE = "delivered_late"
    ABANDONED_AT_INTAKE = "abandoned_at_intake"
    FAILED = "failed"
    NOT_COMPLETED = "not_completed"
