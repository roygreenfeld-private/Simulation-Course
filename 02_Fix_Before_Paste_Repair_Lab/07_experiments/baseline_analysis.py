"""T11, step 1: analysis tools for the current state (no package), built on top of the simulation.

This file only READS finished days. It does not change the simulation (src/) and it does not
sample anything itself. numpy/scipy are used here for the t quantile only, like in T10.

What it adds to 06_verification/validation_runs.py:
  1. a t-based confidence interval with Bonferroni (course videos 46 and 48), instead of z = 1.96;
  2. a breakdown of the day by customer group (regular / urgent / store) and by repair route;
  3. a money breakdown (revenue, cost parts, penalties by type) that must add up to Statistics;
  4. a per-day table that can be saved to CSV.

Run from this folder:  python3 baseline_analysis.py [days] [first_seed]
"""
import csv
import math
import os
import statistics
import sys

from scipy import stats as scipy_stats

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.join(HERE, "results")      # outputs of the runs (CSV, figures)
sys.path.insert(0, os.path.join(HERE, "..", "05_implementation", "src"))
sys.path.insert(0, os.path.join(HERE, "..", "06_verification"))
from config import Config, PACKING_STATION_NAME, REPAIR_STATION_NAMES
from enums import DeviceSource, FinalStatus, RepairRoute
from run_statistics import Statistics
from simulation import Simulation
from event_registry import all_event_classes
from validation_runs import run_day, offered_load_table   # one independent day; rho table

DEFAULT_DAYS = 20          # n0 of the course (video 50-52); T14 decides if more are needed
FIRST_SEED = 5000          # T11 range; validation used 1000..1199, tests use small seeds
ALPHA = 0.05               # overall significance level (course default, as in PD-10)
GAMMA = 0.05               # relative precision (assumption A-38, approved by the student)

GROUPS = ("regular", "urgent", "store")


# ---------------------------------------------------------------- one day -> one row

def group_of(device):
    """Customer group of a device. 'Urgent' exists only for private devices (A-15)."""
    if device.source == DeviceSource.STORE:
        return "store"
    return "urgent" if device.is_urgent else "regular"


def money_breakdown(simulation):
    """Split the money of the day into its parts, using the same rules as Statistics.

    The parts are recomputed from the devices (not read from Statistics, which only keeps
    totals), and measures_of_day checks that they add up to Statistics' totals.
    """
    config = simulation.config
    stats = simulation.statistics
    parts = {"fixed cost": config.fixed_cost_per_day, "repair labor": 0, "spare parts": 0,
             "packing": 0, "penalty abandoned": 0, "penalty failed": 0,
             "penalty late": 0, "penalty not completed": 0}
    for device in simulation.all_devices:
        parts["repair labor"] += config.repair_cost_per_minute * device.billable_repair_minutes
        if device.repair_route is not None and (
                set(REPAIR_STATION_NAMES) & device.started_service_station_names):
            parts["spare parts"] += config.spare_parts_cost_by_route[device.repair_route]
        if PACKING_STATION_NAME in device.started_service_station_names:
            parts["packing"] += config.packing_cost
        penalty = stats.penalty_of(device)
        status = device.final_status
        key = {FinalStatus.ABANDONED_AT_INTAKE: "penalty abandoned",
               FinalStatus.FAILED: "penalty failed",
               FinalStatus.DELIVERED_LATE: "penalty late",
               FinalStatus.NOT_COMPLETED: "penalty not completed"}.get(status)
        if key:
            parts[key] += penalty
    return parts


def measures_of_day(simulation):
    """All measures of one closed day, as a flat dict name -> number."""
    stats = simulation.statistics
    devices = simulation.all_devices
    row = {}

    for name, value in stats.utilization_by_station.items():
        row[f"utilization {name}"] = value
    for name, value in stats.average_queue_length_by_station.items():
        row[f"mean queue {name}"] = value

    row["devices"] = len(devices)
    for group in GROUPS:
        members = [d for d in devices if group_of(d) == group]
        row[f"n {group}"] = len(members)
        for status in FinalStatus:
            row[f"{group} {status.name}"] = sum(d.final_status == status for d in members)

    for route in RepairRoute:
        on_route = [d for d in devices if d.repair_route == route]
        row[f"diagnosed {route.name}"] = len(on_route)
        row[f"blocked minutes {route.name}"] = sum(d.blocked_minutes for d in on_route)
        row[f"repair minutes {route.name}"] = sum(d.billable_repair_minutes for d in on_route)
    row["blocked minutes"] = stats.total_blocked_minutes
    row["blocked minutes, devices not diagnosed"] = sum(
        d.blocked_minutes for d in devices if d.repair_route is None)   # must be 0

    parts = money_breakdown(simulation)
    costs = parts["fixed cost"] + parts["repair labor"] + parts["spare parts"] + parts["packing"]
    penalties = sum(v for k, v in parts.items() if k.startswith("penalty"))
    if abs(costs - stats.total_costs) > 1e-6 or abs(penalties - stats.total_penalties) > 1e-6:
        raise AssertionError("money breakdown does not add up to Statistics "
                             f"({costs} vs {stats.total_costs}, {penalties} vs {stats.total_penalties})")
    row["revenue"] = stats.total_revenue
    for key, value in parts.items():
        row[key] = value
    row["net daily profit"] = stats.net_daily_profit()
    row["on-time delivery rate"] = stats.on_time_delivery_rate()
    return row


def run_many_days(days, first_seed, config=None):
    """Independent replications: day i uses seed first_seed + i (PD-02)."""
    config = config or Config()
    rows = []
    for i in range(days):
        simulation, logs = run_day_with_queue_log(first_seed + i, config)
        row = measures_of_day(simulation)
        row.update(profile_columns(logs))
        rows.append(row)
    return rows


# ---------------------------------------------------------------- queue length during the day

PROFILE_TIMES = tuple(range(0, 481, 30))     # grid of the profile, minutes


def _wrap_queue(queue, log):
    """Make this ONE queue object record (time, length) after every change of its length.

    The wrapped methods call the original ones first, so the behaviour of the simulation
    (and the order of its random numbers) is unchanged. The last argument of the three
    methods is always the current time. The class WaitingQueue itself is not touched.
    """
    for method_name in ("add_device", "take_next_device", "remove_device"):
        original = getattr(queue, method_name)

        def wrapped(*args, _original=original, **kwargs):
            result = _original(*args, **kwargs)
            log.append((args[-1], len(queue.waiting_devices)))
            return result
        setattr(queue, method_name, wrapped)


def run_day_with_queue_log(seed, config):
    """Same day as validation_runs.run_day, but also returns the log of every queue.

    Returns (simulation, logs) where logs[name] is a list of (time, length) changes.
    """
    simulation = Simulation(config, seed=seed, event_classes=all_event_classes())
    simulation.prepare_day()                       # the stations are built here
    simulation.statistics = Statistics(config)
    queues = {name: station.waiting_queue for name, station in simulation.stations_by_name.items()}
    queues["shipment"] = simulation.shipment.waiting_queue
    logs = {name: [(0.0, 0)] for name in queues}
    for name, queue in queues.items():
        _wrap_queue(queue, logs[name])
    simulation.run_until_day_end()
    return simulation, logs


def length_at(log, time):
    """Queue length at `time`: the length after the last change at or before it (step function)."""
    length = 0
    for change_time, change_length in log:
        if change_time > time:
            break
        length = change_length
    return length


def profile_columns(logs):
    """Flat columns 'queue <name> @<t>' of the queue length on the grid PROFILE_TIMES."""
    return {f"queue {name} @{t}": length_at(log, t)
            for name, log in logs.items() for t in PROFILE_TIMES}


# ---------------------------------------------------------------- analytic load of a package

COMPLEX_SHARE = 0.35                    # 0.5*0.25 + 0.25*0.50 + 0.25*0.40 (T10)
MEAN_SHORT_REPAIR = 311 / 27            # E[f_R], hand-computed in T3
MEAN_COMPLEX_REPAIR = 21.624            # mean of the fitted normal (PD-07)
MEAN_QUALITY_CHECK = 1.75 + 1.25 + 11 / 6    # E[f_Q], hand-computed in T3
ARRIVALS_PER_DAY = 114 + 31.5
REPAIRS_BEFORE_BREAK, BREAK_MINUTES = 6, 10
REPEAT_REPAIR_FACTOR = 0.6


def package_loads(short_servers=2, complex_servers=2, quality_servers=1, short_speed=1.0,
                  first_failure_short=0.12, first_failure_complex=0.20):
    """Offered load rho (mean over the 420 arrival minutes) of the three stations that the
    improvement packages change, from the PDF's numbers only (no simulation).

    rho = arrival rate x mean work per device / servers, as in validation_runs.offered_load_table.
    Work of a repaired device includes the repeat repair: (1 + P(first failure) x 0.6).
    The fast mode multiplies every short repair (also the repeat one) by short_speed.
    Inspections per device: 1 + P(first failure), averaged over the two routes.
    'with breaks' divides rho by the share of time a technician can really repair:
    6 repairs of mean length d, then a 10 minute break (d = work per device / repairs per device).
    Returns {station: (rho, rho_with_breaks or None)}.
    """
    rate = ARRIVALS_PER_DAY / 420
    short_work = (1 - COMPLEX_SHARE) * MEAN_SHORT_REPAIR * short_speed * (1 + REPEAT_REPAIR_FACTOR * first_failure_short)
    complex_work = COMPLEX_SHARE * MEAN_COMPLEX_REPAIR * (1 + REPEAT_REPAIR_FACTOR * first_failure_complex)
    inspections = 1 + (1 - COMPLEX_SHARE) * first_failure_short + COMPLEX_SHARE * first_failure_complex

    def with_breaks(rho, work, share, first_failure):
        mean_repair = work / (share * (1 + first_failure))        # minutes per repair, repeat included
        repairing_share = (REPAIRS_BEFORE_BREAK * mean_repair
                           / (REPAIRS_BEFORE_BREAK * mean_repair + BREAK_MINUTES))
        return rho / repairing_share

    short_rho = rate * short_work / short_servers
    complex_rho = rate * complex_work / complex_servers
    return {"short_repair": (short_rho, with_breaks(short_rho, short_work, 1 - COMPLEX_SHARE, first_failure_short)),
            "complex_repair": (complex_rho, with_breaks(complex_rho, complex_work, COMPLEX_SHARE, first_failure_complex)),
            "quality_check": (rate * MEAN_QUALITY_CHECK * inspections / quality_servers, None)}


# the improvements of the PDF that change a load (d, e, h change waiting or timing, not the load)
PACKAGE_LOAD_PARAMETERS = {
    "current state": {},
    "a  short technician +1": {"short_servers": 3},
    "b  complex technician +1": {"complex_servers": 3},
    "c  inspector +1": {"quality_servers": 2},
    "f  fast mode": {"short_speed": 0.8, "first_failure_short": 0.25},
    "g  training": {"first_failure_short": 0.05, "first_failure_complex": 0.10},
    "f+g": {"short_speed": 0.8, "first_failure_short": 0.15, "first_failure_complex": 0.10},
    "a+b+c": {"short_servers": 3, "complex_servers": 3, "quality_servers": 2},
    "c+f+g": {"quality_servers": 2, "short_speed": 0.8, "first_failure_short": 0.15,
              "first_failure_complex": 0.10},
}


def print_package_loads():
    print(f"\n{'improvements':26s}{'short rho':>11s}{'(breaks)':>10s}{'complex rho':>13s}{'(breaks)':>10s}{'quality rho':>13s}")
    for name, parameters in PACKAGE_LOAD_PARAMETERS.items():
        loads = package_loads(**parameters)
        print(f"{name:26s}{loads['short_repair'][0]:11.2f}{loads['short_repair'][1]:10.2f}"
              f"{loads['complex_repair'][0]:13.2f}{loads['complex_repair'][1]:10.2f}"
              f"{loads['quality_check'][0]:13.2f}")


def correlation_table(rows, measures):
    """Pearson correlation between measures over the days (are two candidate measures redundant?)."""
    return {(a, b): statistics.correlation([r[a] for r in rows], [r[b] for r in rows])
            for i, a in enumerate(measures) for b in measures[i + 1:]}


# ---------------------------------------------------------------- confidence intervals

def t_critical(confidence_level_alpha, sample_size):
    """t_{n-1, 1 - alpha/2}: the table value of the course, taken from scipy instead."""
    return scipy_stats.t.ppf(1 - confidence_level_alpha / 2, sample_size - 1)


def interval(values, number_of_measures=1, alpha=ALPHA):
    """Mean and half-width delta of the CI of one measure, Bonferroni-corrected (video 48).

    Each of the K measures gets its own alpha_i = alpha / K, so that all K intervals
    hold together with confidence at least 1 - alpha. Returns (mean, delta).
    """
    n = len(values)
    if n < 2:
        raise ValueError("a confidence interval needs at least 2 runs")
    mean = statistics.fmean(values)
    half_width = t_critical(alpha / number_of_measures, n) * statistics.stdev(values) / math.sqrt(n)
    return mean, half_width


def summarize(rows, number_of_measures=1, alpha=ALPHA):
    """{measure: (mean, delta)} for every column of the per-day rows."""
    return {key: interval([row[key] for row in rows], number_of_measures, alpha)
            for key in rows[0]}


def relative_precision_holds(mean, delta, gamma=GAMMA):
    """The course test (videos 49-52): delta / |mean| <= gamma / (1 + gamma)."""
    return delta / abs(mean) <= gamma / (1 + gamma)


def required_runs(n0, mean, delta, gamma=GAMMA):
    """Approximate number of runs for relative precision gamma (videos 50-52, from the
    lecture transcript, which is unverified: N ~ n0 * (delta/|mean| / gamma')^2, rounded up).

    delta and mean come from the n0 pilot runs. gamma' = gamma / (1 + gamma).
    """
    gamma_prime = gamma / (1 + gamma)
    return math.ceil(n0 * ((delta / abs(mean)) / gamma_prime) ** 2)


def save_rows(rows, path):
    """Per-day table to CSV, so the figures can be rebuilt without rerunning."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


# ---------------------------------------------------------------- printing

def print_report(rows, number_of_measures):
    summary = summarize(rows, number_of_measures)
    n = len(rows)
    print(f"Current state, {n} independent days. CI: t, alpha = {ALPHA}, K = {number_of_measures} "
          f"(alpha_i = {ALPHA / number_of_measures:.4f}), t = {t_critical(ALPHA / number_of_measures, n):.3f}")

    print("\nStations: offered load rho (mean/peak), utilization, mean queue")
    for name, (mean_rho, peak_rho) in offered_load_table().items():
        print(f"  {name:15s} rho {mean_rho:5.2f}/{peak_rho:5.2f}   "
              f"util {summary[f'utilization {name}'][0]:5.3f}   "
              f"queue {summary[f'mean queue {name}'][0]:6.2f}")
    print(f"  {'shipment':15s} {'':22s}   queue {summary['mean queue shipment'][0]:6.2f}")

    print("\nOutcome per customer group (mean devices per day)")
    header = "".join(f"{s.name[:11]:>13s}" for s in FinalStatus)
    print(f"  {'group':9s}{'devices':>9s}{header}")
    for group in GROUPS:
        cells = "".join(f"{summary[f'{group} {s.name}'][0]:13.2f}" for s in FinalStatus)
        print(f"  {group:9s}{summary[f'n {group}'][0]:9.2f}{cells}")

    print("\nBlocking and repair per route (mean per day)")
    for route in RepairRoute:
        print(f"  {route.name:8s} diagnosed {summary[f'diagnosed {route.name}'][0]:6.1f}   "
              f"repair min {summary[f'repair minutes {route.name}'][0]:8.1f}   "
              f"blocked min {summary[f'blocked minutes {route.name}'][0]:8.1f}")

    print("\nMoney of the day (mean +- delta, ILS)")
    for key in ("revenue", "fixed cost", "repair labor", "spare parts", "packing",
                "penalty abandoned", "penalty failed", "penalty late", "penalty not completed",
                "net daily profit"):
        mean, delta = summary[key]
        print(f"  {key:24s} {mean:10.1f} +- {delta:.1f}")
    mean, delta = summary["on-time delivery rate"]
    print(f"  {'on-time delivery rate':24s} {mean:10.3f} +- {delta:.3f}")
    mean, delta = summary["blocked minutes"]
    print(f"  {'blocked minutes (total)':24s} {mean:10.1f} +- {delta:.1f}")


CANDIDATE_MEASURES = ("net daily profit", "on-time delivery rate", "blocked minutes")


def print_precision_check(rows, measures=CANDIDATE_MEASURES, gamma=GAMMA):
    """Step 2: does the pilot already meet the relative precision for each candidate measure?"""
    n0 = len(rows)
    k = len(measures)
    print(f"\nPrecision check: n0 = {n0}, gamma = {gamma} (gamma' = {gamma / (1 + gamma):.4f}), "
          f"K = {k} (alpha_i = {ALPHA / k:.4f})")
    print(f"  {'measure':24s}{'mean':>10s}{'delta':>10s}{'delta/|mean|':>14s}{'holds':>7s}{'N needed':>10s}")
    for name in measures:
        mean, delta = interval([row[name] for row in rows], k)
        holds = relative_precision_holds(mean, delta, gamma)
        needed = "-" if holds else str(required_runs(n0, mean, delta, gamma))
        print(f"  {name:24s}{mean:10.3f}{delta:10.3f}{delta / abs(mean):14.3f}"
              f"{'yes' if holds else 'NO':>7s}{needed:>10s}")


def main():
    days = int(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DAYS
    first_seed = int(sys.argv[2]) if len(sys.argv) > 2 else FIRST_SEED
    rows = run_many_days(days, first_seed)
    print_report(rows, number_of_measures=3)   # K = 3 candidate measures (proposal, step 4)
    print_precision_check(rows)
    print_package_loads()
    print("\nCorrelation between candidate measures over the days")
    for (a, b), value in correlation_table(rows, list(CANDIDATE_MEASURES)).items():
        print(f"  {a:24s}{b:24s}{value:6.2f}")
    save_rows(rows, os.path.join(RESULTS, f"baseline_days_{first_seed}_{days}.csv"))


if __name__ == "__main__":
    main()
