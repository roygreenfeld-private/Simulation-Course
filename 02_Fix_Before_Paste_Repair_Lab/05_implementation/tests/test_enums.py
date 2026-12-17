"""Unit tests for the Enums (T6, part 2)."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

import pytest

from enums import DeviceSource, DeviceType, FinalStatus, RepairRoute  # adjust import path


# ---------- 1. exactly the values fixed in T4 (decision 32.5) ----------

def test_each_enum_has_exactly_the_t4_members():
    assert [m.name for m in DeviceSource] == ["PRIVATE", "STORE"]
    assert [m.name for m in DeviceType] == ["SPEAKER", "PROJECTOR", "CAMERA"]
    assert [m.name for m in RepairRoute] == ["SHORT", "COMPLEX"]
    assert [m.name for m in FinalStatus] == [
        "DELIVERED", "DELIVERED_LATE", "ABANDONED_AT_INTAKE", "FAILED", "NOT_COMPLETED",
    ]


# ---------- 2. a typo fails immediately ----------

def test_typo_in_member_name_raises():
    with pytest.raises(AttributeError):
        _ = DeviceType.SPEAKR


# ---------- 3. an Enum member is not equal to its string ----------

def test_member_is_not_equal_to_plain_string():
    # Guards the T3 adaptation: a sampler that still returns "complex"
    # would silently never match RepairRoute.COMPLEX.
    assert RepairRoute.COMPLEX != "complex"
    assert DeviceType.SPEAKER != "speaker"


# ---------- 4. members can be dictionary keys (used by Config) ----------

def test_members_work_as_dictionary_keys():
    complex_probability_by_type = {
        DeviceType.SPEAKER: 0.25, DeviceType.PROJECTOR: 0.50, DeviceType.CAMERA: 0.40,
    }
    assert complex_probability_by_type[DeviceType.PROJECTOR] == 0.50
    assert len(complex_probability_by_type) == len(DeviceType)


# ---------- 5. no two members share a value ----------

def test_values_are_unique_within_each_enum():
    for enum_class in (DeviceSource, DeviceType, RepairRoute, FinalStatus):
        values = [m.value for m in enum_class]
        assert len(values) == len(set(values))


# ---------- 6. members of different Enums never compare equal ----------

def test_members_of_different_enums_are_different():
    assert DeviceSource.PRIVATE != RepairRoute.SHORT
