"""T9, step 6 of close_day: revenue, costs and penalties (PDF p.6), hand-computed (PD-20).

Prices (Config): revenue regular 160, urgent 230, store 140; fixed 4500; repair 2 per minute;
parts 15 short / 45 complex; packing 4; penalties: abandoned 20, failed 60, not completed 50,
late 20.
Run: python3 -m pytest test_statistics_step6.py
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from config import Config
from device import Device
from enums import DeviceSource, DeviceType, FinalStatus, RepairRoute
from event_registry import all_event_classes
from run_statistics import Statistics
from simulation import Simulation

SHORT, COMPLEX = RepairRoute.SHORT, RepairRoute.COMPLEX
ALL_STATIONS = {"intake", "diagnosis", "quality_check", "packing", "pickup"}


@pytest.fixture
def sim():
    simulation = Simulation(Config(), seed=1, event_classes=all_event_classes())
    simulation.prepare_day()
    simulation.statistics = Statistics(simulation.config)
    return simulation


def make(sim, status, source=DeviceSource.PRIVATE, urgent=False, route=None,
         billable=0, started=()):
    device = Device(source, DeviceType.SPEAKER, 0.0, urgent, None)
    sim.register_new_device(device)
    device.repair_route = route
    device.billable_repair_minutes = billable
    device.started_service_station_names = set(started)
    if status is not None:
        device.classify(status)
    return device


def money(sim, device):
    stats = sim.statistics
    return stats.revenue_of(device), stats.device_costs(device), stats.penalty_of(device)


# Regular, short route, 10 repair minutes, packed: revenue 160; costs 2*10 + 15 + 4 = 39; no penalty.
def test_delivered_on_time(sim):
    d = make(sim, FinalStatus.DELIVERED, route=SHORT, billable=10,
             started=ALL_STATIONS | {"short_repair"})
    assert money(sim, d) == (160, 39, 0)


# Urgent, complex route, 30 repair minutes: revenue 230 (also late); costs 60 + 45 + 4 = 109; penalty 20.
def test_delivered_late_keeps_the_revenue_and_pays_only_the_late_penalty(sim):
    d = make(sim, FinalStatus.DELIVERED_LATE, urgent=True, route=COMPLEX, billable=30,
             started=ALL_STATIONS | {"complex_repair"})
    assert money(sim, d) == (230, 109, 20)


# Store device delivered: revenue 140; costs 2*8 + 15 + 4 = 35.
def test_store_device_revenue(sim):
    d = make(sim, FinalStatus.DELIVERED, DeviceSource.STORE, route=SHORT, billable=8,
             started=ALL_STATIONS | {"short_repair"})
    assert money(sim, d) == (140, 35, 0)


# Failed for good after two repairs (10 + 6 = 16 minutes), never packed:
# no revenue; costs 2*16 + 15 (parts ONCE) = 47; penalty 60 only, no not-completed penalty.
def test_failed_for_good(sim):
    d = make(sim, FinalStatus.FAILED, route=SHORT, billable=16,
             started={"intake", "diagnosis", "short_repair", "quality_check"})
    assert money(sim, d) == (0, 47, 60)


# Abandoned at intake: nothing started. No costs; penalty 20.
def test_abandoned_at_intake(sim):
    d = make(sim, FinalStatus.ABANDONED_AT_INTAKE)
    assert money(sim, d) == (0, 0, 20)


# Not completed, intake already started (still in diagnosis): penalty 50, no costs yet.
def test_not_completed_after_intake_started_pays_the_penalty(sim):
    d = make(sim, FinalStatus.NOT_COMPLETED, started={"intake", "diagnosis"})
    assert money(sim, d) == (0, 0, 50)


# Store device still waiting for intake at 480: intake never started, so no penalty.
def test_not_completed_before_intake_is_free(sim):
    d = make(sim, FinalStatus.NOT_COMPLETED, DeviceSource.STORE)
    assert money(sim, d) == (0, 0, 0)


# Packing started and not finished: packing cost is charged (4) with the repair
# (billable 12 -> 24, parts 45 complex) and the penalty 50: costs 24 + 45 + 4 = 73.
def test_not_completed_while_packing_is_charged_for_the_packing(sim):
    d = make(sim, FinalStatus.NOT_COMPLETED, route=COMPLEX, billable=12,
             started={"intake", "diagnosis", "complex_repair", "quality_check", "packing"})
    assert money(sim, d) == (0, 73, 50)


# Day totals. Devices: delivered (160, 39, 0), late (230, 109, 20), failed (0, 47, 60),
# abandoned (0, 0, 20). Revenue 390; costs 4500 + 39 + 109 + 47 = 4695; penalties 100.
def test_day_totals_with_the_fixed_cost_once(sim):
    make(sim, FinalStatus.DELIVERED, route=SHORT, billable=10, started=ALL_STATIONS | {"short_repair"})
    make(sim, FinalStatus.DELIVERED_LATE, urgent=True, route=COMPLEX, billable=30,
         started=ALL_STATIONS | {"complex_repair"})
    make(sim, FinalStatus.FAILED, route=SHORT, billable=16,
         started={"intake", "diagnosis", "short_repair", "quality_check"})
    make(sim, FinalStatus.ABANDONED_AT_INTAKE)
    sim.statistics.compute_money(sim)
    assert sim.statistics.total_revenue == 390
    assert sim.statistics.total_costs == 4695
    assert sim.statistics.total_penalties == 100


def test_a_day_without_devices_still_pays_the_fixed_cost(sim):
    sim.statistics.compute_money(sim)
    assert (sim.statistics.total_revenue, sim.statistics.total_costs,
            sim.statistics.total_penalties) == (0, 4500, 0)


def test_money_needs_a_final_status(sim):
    d = make(sim, None)
    with pytest.raises(RuntimeError, match="no final status"):
        sim.statistics.compute_money(sim)


# Package cost is NOT part of Statistics (T4 decision 26): it is subtracted by Experiment.
def test_package_cost_is_not_in_the_costs(sim):
    sim.statistics.config = sim.config.create_modified_copy(package_cost_per_day=500)
    sim.statistics.compute_money(sim)
    assert sim.statistics.total_costs == 4500
