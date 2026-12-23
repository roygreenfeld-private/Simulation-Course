"""Tests of the T13 composition rule (step 2): build_package_config and the package rules.

Expected values are written by hand from the PDF (p.6-7) and from the T11 table of packages
(C+F+G costs 550), not computed with the code under test.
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


def build(letters, base=None):
    return packages.build_package_config(base or Config(), letters)


# ---------------------------------------------------------------- F + G (the special case)

def test_f_and_g_together_give_015_and_010_not_the_sum():
    config = build("FG")
    assert config.first_failure_probability_by_route == {SHORT: 0.15, COMPLEX: 0.10}
    assert config.short_repair_duration_factor == 0.8      # "other effects add up"
    assert config.package_cost_per_day == 330


def test_f_and_g_do_not_depend_on_the_order_of_the_letters():
    for letters in ("FG", "GF", ["G", "F"], ("F", "G"), {"G", "F"}):
        config = build(letters)
        assert config.first_failure_probability_by_route == {SHORT: 0.15, COMPLEX: 0.10}


def test_f_with_another_improvement_keeps_the_fast_mode_values():
    config = build("CF")
    assert config.first_failure_probability_by_route == {SHORT: 0.25, COMPLEX: 0.20}
    assert config.short_repair_duration_factor == 0.8
    assert config.package_cost_per_day == 370


def test_g_with_another_improvement_keeps_the_training_values():
    config = build("DG")
    assert config.first_failure_probability_by_route == {SHORT: 0.05, COMPLEX: 0.10}
    assert config.short_repair_duration_factor == 1.0
    assert config.package_cost_per_day == 280


def test_f_g_inside_a_bigger_package_still_gets_the_combination_values():
    config = build("CFG")                  # the example of the T11 analysis: 550 shekels
    assert config.first_failure_probability_by_route == {SHORT: 0.15, COMPLEX: 0.10}
    assert config.workers_per_station[QUALITY_CHECK_STATION_NAME] == 2
    assert config.package_cost_per_day == 550


def test_second_failure_probability_is_not_changed_by_any_package():
    assert build("FG").second_failure_probability == 0.05    # "stays 0.05 in all packages"


# ---------------------------------------------------------------- effects add up

def test_a_b_d_e_apply_together_without_interfering():
    config = build("ABDE")                 # 240 + 300 + 100 + 180 = 820
    workers = config.workers_per_station
    assert workers[SHORT_REPAIR_STATION_NAME] == 3
    assert workers[COMPLEX_REPAIR_STATION_NAME] == 3
    assert workers[QUALITY_CHECK_STATION_NAME] == 1          # untouched
    assert config.quality_queue_limit == 12
    assert len(config.shipment_departure_times) == 16
    assert config.package_cost_per_day == 820


# ---------------------------------------------------------------- rules of one package

def test_cost_exactly_900_is_allowed():
    config = build("ABEG")                 # 240 + 300 + 180 + 180
    assert config.package_cost_per_day == 900


def test_cost_above_900_is_refused():
    with pytest.raises(ValueError, match="900"):
        build("ABCE")                      # 240 + 300 + 220 + 180 = 940
    with pytest.raises(ValueError, match="900"):
        build("ABCDE")                     # 1040


def test_a_package_needs_at_least_two_improvements():
    for letters in ("", "A", ["F"], []):
        with pytest.raises(ValueError, match="at least 2"):
            build(letters)


def test_unknown_letter_is_refused():
    with pytest.raises(ValueError, match="unknown"):
        build("AZ")
    with pytest.raises(ValueError, match="unknown"):
        build("af")                        # lower case is not accepted


def test_repeated_letter_is_refused():
    with pytest.raises(ValueError, match="repeats"):
        build("AAB")


def test_improvement_h_is_refused_until_it_is_implemented():
    with pytest.raises(NotImplementedError, match="H"):
        build("CH")


def test_the_error_names_the_first_real_problem():
    # H alone: only one improvement, so the count is reported before "not implemented"
    with pytest.raises(ValueError, match="at least 2"):
        build("H")


# ---------------------------------------------------------------- protections

def test_the_base_config_is_not_modified():
    base = Config()
    build("ACFG", base)
    fresh = Config()
    assert base.workers_per_station == fresh.workers_per_station
    assert base.first_failure_probability_by_route == fresh.first_failure_probability_by_route
    assert base.short_repair_duration_factor == fresh.short_repair_duration_factor
    assert base.shipment_departure_times == fresh.shipment_departure_times
    assert base.package_cost_per_day == 0


def test_the_result_does_not_share_mutable_data_with_the_table_or_the_base():
    config = build("EF")
    config.shipment_departure_times.append(999)
    config.first_failure_probability_by_route[SHORT] = 0.99
    assert packages.IMPROVEMENTS["E"]["changes"]["shipment_departure_times"][-1] == 480
    assert packages.IMPROVEMENTS["F"]["changes"]["first_failure_probability_by_route"][SHORT] == 0.25
    assert build("EF").first_failure_probability_by_route[SHORT] == 0.25


def test_package_cost_is_set_not_added_to_the_base_cost():
    base = Config().create_modified_copy(package_cost_per_day=999)
    assert build("AB", base).package_cost_per_day == 540


def test_a_package_can_be_built_from_another_modified_base():
    base = Config().create_modified_copy(quality_queue_limit=3)
    config = build("AB", base)
    assert config.quality_queue_limit == 3                    # not touched by A or B
    assert config.workers_per_station[SHORT_REPAIR_STATION_NAME] == 3


# ---------------------------------------------------------------- the list of packages

def test_a_valid_list_is_accepted_and_sorted():
    checked = packages.check_package_list(["GFC", "AB"])
    assert checked == [("C", "F", "G"), ("A", "B")]


def test_list_needs_two_packages():
    with pytest.raises(ValueError, match="two"):
        packages.check_package_list(["CF"])


def test_list_needs_at_least_one_package_with_f():
    with pytest.raises(ValueError, match="F"):
        packages.check_package_list(["AB", "CG"])


def test_list_refuses_the_same_package_twice():
    with pytest.raises(ValueError, match="twice"):
        packages.check_package_list(["CF", "FC"])


def test_list_refuses_an_invalid_package_inside_it():
    with pytest.raises(ValueError):
        packages.check_package_list(["CF", "A"])
