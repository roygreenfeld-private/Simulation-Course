"""The complete mapping name -> event class for Simulation.event_classes (T4 decision 34).

The engine does not import the event modules (decision 34.3); whoever builds a Simulation
passes this dictionary. One function, so no experiment can forget a key: a missing key
would crash in the middle of a day, at the first event that needs it.
"""

from config import (COMPLEX_REPAIR_STATION_NAME, DIAGNOSIS_STATION_NAME, INTAKE_STATION_NAME,
                    PACKING_STATION_NAME, PICKUP_STATION_NAME, QUALITY_CHECK_STATION_NAME,
                    SHORT_REPAIR_STATION_NAME)
from events_stations_1_4 import event_classes_for_stations_1_4
from events_stations_5_7 import event_classes_for_stations_5_7

# The 14 keys of the engine: 7 station names, 3 initial events, 4 events created by other events.
# 14 keys but 13 event classes: "short_repair" and "complex_repair" share RepairEndEvent.
EXPECTED_EVENT_CLASS_NAMES = (
    INTAKE_STATION_NAME, DIAGNOSIS_STATION_NAME, SHORT_REPAIR_STATION_NAME,
    COMPLEX_REPAIR_STATION_NAME, QUALITY_CHECK_STATION_NAME, PACKING_STATION_NAME,
    PICKUP_STATION_NAME,
    "private_arrival", "store_box_arrival", "shipment_departure",
    "technician_break_end", "intake_patience_expiry",
    "pickup_arrival", "pickup_patience_expiry",
)


def all_event_classes():
    """Event classes of the lab: 14 keys, 13 distinct event classes (T4 decision 28)."""
    classes = event_classes_for_stations_1_4()
    for name, event_class in event_classes_for_stations_5_7().items():
        if name in classes:
            raise ValueError(f"event class '{name}' is registered twice")
        classes[name] = event_class
    missing = set(EXPECTED_EVENT_CLASS_NAMES) - set(classes)
    extra = set(classes) - set(EXPECTED_EVENT_CLASS_NAMES)
    if missing or extra:
        raise ValueError(f"event classes: missing {sorted(missing)}, unexpected {sorted(extra)}")
    return classes
