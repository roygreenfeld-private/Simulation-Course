"""T10 gap tests: intake patience that ends exactly at the closing (R-1103, R-1104).

PDF p.6: "a device still waiting for intake at the closing, whose customer's patience
has not expired, is unfinished work WITHOUT the non-delivery penalty. If the patience
expires exactly at the closing, the abandonment penalty is charged."

With the PDF values (arrivals before 420, patience 20 or 14) this cannot happen to a
private customer (A-17): every intake patience ends before 440. The code handles the
case in general, so these tests stretch the patience (test-only Config) to reach 480.
Expected values were computed by hand before running (PD-20), scenario T-19 in
TEST_PLAN.md:

    one intake clerk, A (serial 1) arrives at 370, B (serial 2) at 380, diagnosis frozen
    T-19a patience 100, intake A = 110:   A [370, 480]; at 480 the clerk is released but
           nothing starts (minute 480); then B's patience (380 + 100 = 480) expires:
           A NOT_COMPLETED (50), B ABANDONED_AT_INTAKE (20)  -> penalties 70
    T-19b patience 100, intake A = 109.9, B = 5: B starts at 479.9, its expiry at 480 is
           stale: A and B NOT_COMPLETED after intake started -> penalties 100
    T-19c patience 200, intake A = 110: B still waits at 480 and its patience did not
           expire: B NOT_COMPLETED without penalty, A 50     -> penalties 50
Run: python3 -m pytest test_t10_closing_boundary.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from enums import FinalStatus
from test_t8_scenarios import run_scenario, station, device

FIXED_COST = 4500
ARRIVALS = [370.0, 380.0]


def run_closing_case(patience, intake_by_serial):
    return run_scenario(workers={"intake": 1}, arrival_times=ARRIVALS,
                        intake_by_serial=intake_by_serial, diagnosis=1000.0,
                        config_changes={"intake_patience_regular": patience})


def test_t19a_patience_ending_exactly_at_480_is_an_abandonment():
    sim = run_closing_case(patience=100, intake_by_serial={1: 110.0})
    a, b = device(sim, 1), device(sim, 2)
    assert a.final_status == FinalStatus.NOT_COMPLETED      # waits for diagnosis at 480
    assert b.final_status == FinalStatus.ABANDONED_AT_INTAKE
    assert b.started_service_station_names == set()         # 480: the free clerk starts nothing
    assert station(sim, "intake").workers[0].total_busy_minutes == 110
    assert station(sim, "intake").waiting_queue.queue_length_time_area == 100   # B: [380, 480]
    stats = sim.statistics
    assert stats.penalty_of(a) == 50 and stats.penalty_of(b) == 20
    assert stats.total_penalties == 70
    assert stats.total_revenue == 0 and stats.total_costs == FIXED_COST
    assert stats.net_daily_profit() == -4570


def test_t19b_intake_that_starts_before_480_makes_the_expiry_stale():
    sim = run_closing_case(patience=100, intake_by_serial={1: 109.9, 2: 5.0})
    a, b = device(sim, 1), device(sim, 2)
    assert "intake" in b.started_service_station_names      # started at 479.9
    assert a.final_status == FinalStatus.NOT_COMPLETED
    assert b.final_status == FinalStatus.NOT_COMPLETED      # not abandoned
    assert sim.statistics.total_penalties == 100
    assert sim.statistics.net_daily_profit() == -4600


def test_t19c_customer_still_patient_at_480_is_unfinished_without_penalty():
    sim = run_closing_case(patience=200, intake_by_serial={1: 110.0})
    a, b = device(sim, 1), device(sim, 2)
    assert b.final_status == FinalStatus.NOT_COMPLETED
    assert b.started_service_station_names == set()
    assert sim.statistics.penalty_of(b) == 0
    assert sim.statistics.penalty_of(a) == 50
    assert sim.statistics.total_penalties == 50
    assert sim.statistics.net_daily_profit() == -4550
