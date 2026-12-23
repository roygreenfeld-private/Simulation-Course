"""Tests of the T13 improvements table (step 1).

Expected values come from the PDF (p.6-7), not from the code under test.
"""
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "05_implementation", "src"))

import packages
from config import (COMPLEX_REPAIR_STATION_NAME, Config, QUALITY_CHECK_STATION_NAME,
                    SHORT_REPAIR_STATION_NAME)
from enums import RepairRoute

PDF_COSTS = {"A": 240, "B": 300, "C": 220, "D": 100, "E": 180, "F": 150, "G": 180, "H": 60}


def apply_changes(config, changes):
    """Apply one improvement the way step 2 will: dict = partial update, otherwise replace."""
    updates = {}
    for name, value in changes.items():
        if isinstance(value, dict):
            merged = dict(getattr(config, name))
            merged.update(value)
            updates[name] = merged
        else:
            updates[name] = value
    return config.create_modified_copy(**updates)


def test_there_are_exactly_the_eight_improvements_of_the_pdf():
    assert set(packages.IMPROVEMENTS) == set("ABCDEFGH")


def test_costs_match_the_pdf():
    assert {k: v["cost"] for k, v in packages.IMPROVEMENTS.items()} == PDF_COSTS


def test_only_h_is_not_implemented():
    flags = {k: v["implemented"] for k, v in packages.IMPROVEMENTS.items()}
    assert flags == {**{k: True for k in "ABCDEFG"}, "H": False}


def test_package_rules_of_the_pdf():
    assert packages.MAX_DAILY_COST == 900
    assert packages.MIN_IMPROVEMENTS == 2


@pytest.mark.parametrize("letter", sorted(PDF_COSTS))
def test_every_changed_parameter_exists_in_config(letter):
    config = Config()
    for name in packages.IMPROVEMENTS[letter]["changes"]:
        assert hasattr(config, name), f"{letter}: Config has no parameter {name}"


@pytest.mark.parametrize("letter", sorted(set(PDF_COSTS) - {"H"}))
def test_implemented_improvements_give_a_valid_config(letter):
    # create_modified_copy runs Config.validate, which raises on an inconsistent value
    apply_changes(Config(), packages.IMPROVEMENTS[letter]["changes"])


# ---- the resulting values, one improvement at a time (hand-written from the PDF)

def test_a_b_c_add_one_worker_each_and_leave_the_others():
    base = Config().workers_per_station
    for letter, station in (("A", SHORT_REPAIR_STATION_NAME), ("B", COMPLEX_REPAIR_STATION_NAME),
                            ("C", QUALITY_CHECK_STATION_NAME)):
        workers = apply_changes(Config(), packages.IMPROVEMENTS[letter]["changes"]
                                ).workers_per_station
        assert workers[station] == base[station] + 1
        assert {s: n for s, n in workers.items() if s != station} == \
               {s: n for s, n in base.items() if s != station}


def test_d_doubles_the_quality_queue_limit():
    assert apply_changes(Config(), packages.IMPROVEMENTS["D"]["changes"]).quality_queue_limit == 12


def test_e_has_a_vehicle_every_30_minutes_from_30_to_480():
    times = apply_changes(Config(), packages.IMPROVEMENTS["E"]["changes"]).shipment_departure_times
    assert times[0] == 30 and times[-1] == 480 and len(times) == 16
    assert all(b - a == 30 for a, b in zip(times, times[1:]))


def test_f_alone_changes_only_the_short_route():
    config = apply_changes(Config(), packages.IMPROVEMENTS["F"]["changes"])
    assert config.short_repair_duration_factor == 0.8
    assert config.first_failure_probability_by_route == {RepairRoute.SHORT: 0.25,
                                                         RepairRoute.COMPLEX: 0.20}


def test_g_alone_sets_both_routes():
    config = apply_changes(Config(), packages.IMPROVEMENTS["G"]["changes"])
    assert config.first_failure_probability_by_route == {RepairRoute.SHORT: 0.05,
                                                         RepairRoute.COMPLEX: 0.10}
    assert config.short_repair_duration_factor == 1.0     # training does not change durations


# ---- protections

def test_the_base_config_is_not_modified_by_applying_an_improvement():
    base = Config()
    apply_changes(base, packages.IMPROVEMENTS["A"]["changes"])
    apply_changes(base, packages.IMPROVEMENTS["F"]["changes"])
    fresh = Config()
    assert base.workers_per_station == fresh.workers_per_station
    assert base.first_failure_probability_by_route == fresh.first_failure_probability_by_route
    assert base.short_repair_duration_factor == fresh.short_repair_duration_factor


def test_h_is_defined_and_changes_the_priority_flag():
    assert packages.IMPROVEMENTS["H"]["changes"] == {"prioritize_urgent_in_repair_queues": True}
