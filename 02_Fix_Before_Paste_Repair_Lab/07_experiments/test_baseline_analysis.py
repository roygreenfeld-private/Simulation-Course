"""Tests of the T11 analysis tools. Expected values are hand-computed or from the course tables."""
import math

import pytest

import baseline_analysis as ba
from enums import FinalStatus


def test_t_critical_matches_the_table_value():
    # t_{19, 0.975} = 2.093 (standard t table)
    assert ba.t_critical(0.05, 20) == pytest.approx(2.093, abs=0.001)


def test_bonferroni_widens_the_interval_by_the_t_ratio():
    values = [10.0, 12.0, 9.0, 11.0, 13.0, 10.5, 11.5, 9.5, 12.5, 10.0]
    _, single = ba.interval(values, number_of_measures=1)
    _, three = ba.interval(values, number_of_measures=3)
    assert three / single == pytest.approx(ba.t_critical(0.05 / 3, 10) / ba.t_critical(0.05, 10))
    assert three > single


def test_interval_by_hand():
    # values 1..5: mean 3, s = sqrt(2.5), n = 5, t_{4,0.975} = 2.776
    mean, delta = ba.interval([1, 2, 3, 4, 5])
    assert mean == 3
    assert delta == pytest.approx(2.776 * math.sqrt(2.5) / math.sqrt(5), abs=0.002)


def test_interval_needs_two_runs():
    with pytest.raises(ValueError):
        ba.interval([1.0])


def test_every_device_is_counted_once_per_day_and_money_adds_up():
    rows = ba.run_many_days(3, 90000)    # money_breakdown raises if it does not add up
    for row in rows:
        by_group = sum(row[f"n {g}"] for g in ba.GROUPS)
        by_status = sum(row[f"{g} {s.name}"] for g in ba.GROUPS for s in FinalStatus)
        assert by_group == by_status == row["devices"]
        assert row["blocked minutes, devices not diagnosed"] == 0
        assert row["blocked minutes SHORT"] + row["blocked minutes COMPLEX"] == row["blocked minutes"]


def test_same_seed_gives_the_same_row():
    assert ba.run_many_days(1, 90001) == ba.run_many_days(1, 90001)


def test_queue_log_does_not_change_the_day():
    plain = ba.measures_of_day(ba.run_day(90002, ba.Config()))
    simulation, logs = ba.run_day_with_queue_log(90002, ba.Config())
    assert ba.measures_of_day(simulation) == plain


def test_queue_log_area_matches_the_statistics_average():
    # the integral of the logged step function / 480 must equal Statistics' average length
    simulation, logs = ba.run_day_with_queue_log(90003, ba.Config())
    averages = simulation.statistics.average_queue_length_by_station
    for name, log in logs.items():
        points = log + [(480.0, log[-1][1])]
        area = sum(length * (t2 - t1) for (t1, length), (t2, _) in zip(points, points[1:]))
        assert area / 480 == pytest.approx(averages[name], abs=1e-9), name


def test_length_at_is_a_step_function():
    log = [(0.0, 0), (10.0, 1), (10.0, 2), (25.0, 1)]
    assert [ba.length_at(log, t) for t in (0, 9.99, 10, 24.9, 25, 480)] == [0, 0, 2, 2, 1, 1]


def test_quality_queue_never_exceeds_its_limit():
    _, logs = ba.run_day_with_queue_log(90004, ba.Config())
    assert max(length for _, length in logs["quality_check"]) <= 6


def test_relative_precision_and_required_runs_by_hand():
    # gamma' = 0.05/1.05 = 0.047619; delta/mean = 0.1  ->  N = 20 * (0.1/0.047619)^2 = 88.2 -> 89
    assert not ba.relative_precision_holds(100, 10)
    assert ba.relative_precision_holds(100, 4)
    assert ba.required_runs(20, 100, 10) == 89


def test_package_loads_current_state_matches_the_t10_table():
    loads = ba.package_loads()
    table = ba.offered_load_table()
    for station in ("short_repair", "complex_repair", "quality_check"):
        assert loads[station][0] == pytest.approx(table[station][0], rel=1e-3)   # T10 used 0.2293 etc.


def test_package_loads_by_hand():
    base = ba.package_loads()
    # extra server divides the load: 2 -> 3 servers is x 2/3, 1 -> 2 inspectors is x 1/2
    assert ba.package_loads(short_servers=3)["short_repair"][0] == pytest.approx(base["short_repair"][0] * 2 / 3)
    assert ba.package_loads(quality_servers=2)["quality_check"][0] == pytest.approx(base["quality_check"][0] / 2)
    # fast mode, short repair: 0.8 x (1 + 0.6 x 0.25) / (1 + 0.6 x 0.12) = 0.92 / 1.072
    fast = ba.package_loads(short_speed=0.8, first_failure_short=0.25)
    assert fast["short_repair"][0] == pytest.approx(base["short_repair"][0] * 0.92 / 1.072)
    # ... and it adds inspections: (1 + 0.65 x 0.25 + 0.35 x 0.2) / (1 + 0.65 x 0.12 + 0.35 x 0.2) = 1.2325 / 1.148
    assert fast["quality_check"][0] == pytest.approx(base["quality_check"][0] * 1.2325 / 1.148)


def test_break_adjustment_of_the_short_repair_by_hand():
    # mean repair = 11.5185 x 1.072 / 1.12 = 11.025 min; 6 repairs = 66.15 min; share = 66.15 / 76.15 = 0.8687
    rho, with_breaks = ba.package_loads()["short_repair"]
    assert with_breaks / rho == pytest.approx(76.15 / 66.15, abs=0.002)


def test_correlation_table_perfect_and_opposite():
    rows = [{"a": 1, "b": 2, "c": 9}, {"a": 2, "b": 4, "c": 6}, {"a": 3, "b": 6, "c": 3}]
    table = ba.correlation_table(rows, ["a", "b", "c"])
    assert table[("a", "b")] == pytest.approx(1.0)
    assert table[("a", "c")] == pytest.approx(-1.0)
