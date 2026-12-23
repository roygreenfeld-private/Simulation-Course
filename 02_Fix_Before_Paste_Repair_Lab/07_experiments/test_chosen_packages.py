"""Tests of the two packages that the group chose (packages.CHOSEN_PACKAGES).

What is NOT repeated here (already covered): the F+G override and the order of letters
(test_build_package.py), the rules of one package and of the list, and each improvement alone
(test_packages.py). These tests check the chosen packages as a whole, with expected values
written by hand from the PDF (p.6-7).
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

SHORT, COMPLEX = RepairRoute.SHORT, RepairRoute.COMPLEX


def build(letters):
    return packages.build_package_config(Config(), letters)


def test_the_chosen_packages_are_abc_and_acfg():
    assert packages.CHOSEN_PACKAGES == ("ABC", "ACFG")


def test_the_chosen_list_passes_the_rules_of_the_pdf():
    # two different packages, each valid, and one of them includes F (fast mode)
    assert packages.check_package_list(packages.CHOSEN_PACKAGES) == [("A", "B", "C"),
                                                                     ("A", "C", "F", "G")]


def test_no_chosen_package_includes_the_unchosen_improvements():
    used = set("".join(packages.CHOSEN_PACKAGES))
    assert used.isdisjoint({"D", "E", "H"})


def test_costs_of_the_chosen_packages():
    assert packages.package_cost("ABC") == 240 + 300 + 220 == 760
    assert packages.package_cost("ACFG") == 240 + 220 + 150 + 180 == 790
    assert build("ABC").package_cost_per_day == 760
    assert build("ACFG").package_cost_per_day == 790


def test_both_chosen_packages_are_within_the_daily_limit():
    for letters in packages.CHOSEN_PACKAGES:
        assert packages.package_cost(letters) <= packages.MAX_DAILY_COST


# ---------------------------------------------------------------- ABC: staff only

def test_abc_has_three_technicians_in_each_repair_station_and_two_inspectors():
    workers = build("ABC").workers_per_station
    assert workers[SHORT_REPAIR_STATION_NAME] == 3
    assert workers[COMPLEX_REPAIR_STATION_NAME] == 3
    assert workers[QUALITY_CHECK_STATION_NAME] == 2


def test_abc_leaves_the_other_stations_as_in_the_current_state():
    base, config = Config(), build("ABC")
    changed = {SHORT_REPAIR_STATION_NAME, COMPLEX_REPAIR_STATION_NAME, QUALITY_CHECK_STATION_NAME}
    for station, count in base.workers_per_station.items():
        if station not in changed:
            assert config.workers_per_station[station] == count


def test_abc_does_not_change_failures_durations_queue_or_shipments():
    base, config = Config(), build("ABC")
    assert config.first_failure_probability_by_route == {SHORT: 0.12, COMPLEX: 0.20}
    assert config.first_failure_probability_by_route == base.first_failure_probability_by_route
    assert config.second_failure_probability == 0.05
    assert config.short_repair_duration_factor == 1.0
    assert config.quality_queue_limit == 6
    assert config.shipment_departure_times == base.shipment_departure_times


# ---------------------------------------------------------------- ACFG: staff and process

def test_acfg_staff_one_more_short_technician_and_a_second_inspector_only():
    workers = build("ACFG").workers_per_station
    assert workers[SHORT_REPAIR_STATION_NAME] == 3
    assert workers[QUALITY_CHECK_STATION_NAME] == 2
    assert workers[COMPLEX_REPAIR_STATION_NAME] == 2        # no complex technician (B is not in)


def test_acfg_uses_the_combined_failure_probabilities_and_fast_mode():
    config = build("ACFG")
    assert config.first_failure_probability_by_route == {SHORT: 0.15, COMPLEX: 0.10}
    assert config.second_failure_probability == 0.05
    assert config.short_repair_duration_factor == 0.8


def test_acfg_does_not_change_the_queue_limit_or_the_shipments():
    base, config = Config(), build("ACFG")
    assert config.quality_queue_limit == 6
    assert config.shipment_departure_times == base.shipment_departure_times


# ---------------------------------------------------------------- the base is never touched

def test_building_the_chosen_packages_leaves_the_current_state_unchanged():
    base = Config()
    for letters in packages.CHOSEN_PACKAGES:
        packages.build_package_config(base, letters)
    assert base.package_cost_per_day == 0
    assert base.workers_per_station == Config().workers_per_station
    assert base.first_failure_probability_by_route == {SHORT: 0.12, COMPLEX: 0.20}
    assert base.short_repair_duration_factor == 1.0
