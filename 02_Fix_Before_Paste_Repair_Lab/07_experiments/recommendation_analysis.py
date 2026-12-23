"""T16: what is behind the results of T15. Why the profits differ, and who is hurt.

Descriptive analysis only: the official comparison is the 9 Welch intervals of T15
(comparison_run.py). Nothing here adds new intervals or changes the simulation.

The same final days of stage B are run again (same seeds), because the saved results and the
Statistics objects keep daily totals only, and the split by customer group, device type and
repair route needs the devices themselves. Every day is checked against the saved day.

Run from this folder:  python3 recommendation_analysis.py
Writes results/recommendation_profit_parts.csv, results/recommendation_segments.csv and prints
the report saved as results/recommendation_output.txt.
"""
import csv
import math
import os

import baseline_analysis as ba              # one day -> one row, and the money breakdown (T11)
import comparison_run as cr
import experiment as ex
import stage_b_run as sb
from config import REPAIR_STATION_NAMES
from enums import DeviceType, FinalStatus, RepairRoute

PARTS_PATH = os.path.join(sb.RESULTS, "recommendation_profit_parts.csv")
SEGMENTS_PATH = os.path.join(sb.RESULTS, "recommendation_segments.csv")

REVENUE = "revenue"
REPAIRS_STARTED = "repairs started"         # devices whose first repair started (parts are paid)
REPAIR_MINUTES = "repair minutes"           # billed minutes, including repeated repairs
PACKAGE_COST = "package cost"
COST_PARTS = ("fixed cost", "repair labor", "spare parts", "packing", "penalty abandoned",
              "penalty failed", "penalty late", "penalty not completed", PACKAGE_COST)
PROFIT_PARTS = (REVENUE,) + COST_PARTS

# family of segments -> (name of the segment -> which devices belong to it)
SEGMENTS = {
    "all": {"all": lambda d: True},
    "group": {name: (lambda d, g=name: ba.group_of(d) == g) for name in ba.GROUPS},
    "device type": {t.name.lower(): (lambda d, t=t: d.device_type == t) for t in DeviceType},
    # only devices that were diagnosed have a route
    "route": {r.name.lower(): (lambda d, r=r: d.repair_route == r) for r in RepairRoute},
    "group and route": {
        f"{g} {r.name.lower()}": (lambda d, g=g, r=r: ba.group_of(d) == g and d.repair_route == r)
        for g in ba.GROUPS for r in RepairRoute},
}


def segment_counts(devices, config):
    """{(family, segment): {"devices": n, "<STATUS>": n, "revenue": sum}} of one day."""
    counts = {}
    for family, segments in SEGMENTS.items():
        for segment, belongs in segments.items():
            row = {"devices": 0, REVENUE: 0, REPAIRS_STARTED: 0, REPAIR_MINUTES: 0,
                   **{s.name: 0 for s in FinalStatus}}
            for device in devices:
                if not belongs(device):
                    continue
                row["devices"] += 1
                row[device.final_status.name] += 1
                row[REPAIR_MINUTES] += device.billable_repair_minutes
                if device.started_service_station_names & set(REPAIR_STATION_NAMES):
                    row[REPAIRS_STARTED] += 1
                if device.final_status in (FinalStatus.DELIVERED, FinalStatus.DELIVERED_LATE):
                    row[REVENUE] += device.revenue(config)
            counts[(family, segment)] = row
    return counts


def check_day(row, stored, seed, package_cost):
    """RuntimeError unless this run of the day gives the measures saved in stage B."""
    values = {ex.PROFIT: row["net daily profit"] - package_cost,
              ex.ON_TIME: row[ex.ON_TIME], ex.BLOCKED: row[ex.BLOCKED]}
    same = stored["seed"] == seed and all(
        math.isclose(values[m], stored[m], rel_tol=1e-9, abs_tol=1e-9) for m in ex.METRIC_NAMES)
    if not same:
        raise RuntimeError(f"day of seed {seed} differs from the saved day {stored}")


def analyse_alternative(experiment, saved_days):
    """Run the saved days of one alternative and average the money, stations and segments."""
    config = experiment.config
    package_cost = config.package_cost_per_day
    sums, segment_sums = {}, {}
    for i, stored in enumerate(saved_days):
        seed = experiment.base_random_seed + i
        simulation = ba.run_day(seed, config)
        row = ba.measures_of_day(simulation)
        check_day(row, stored, seed, package_cost)
        row[PACKAGE_COST] = package_cost
        row["profit"] = row["net daily profit"] - package_cost
        for name, value in row.items():
            sums[name] = sums.get(name, 0) + value
        for key, counts in segment_counts(simulation.all_devices, config).items():
            total = segment_sums.setdefault(key, {})
            for name, value in counts.items():
                total[name] = total.get(name, 0) + value
    days = len(saved_days)
    means = {name: value / days for name, value in sums.items()}
    segments = {key: {name: value / days for name, value in total.items()}
                for key, total in segment_sums.items()}
    return {"name": experiment.experiment_name, "days": days, "means": means,
            "segments": segments}


def profit_difference(later, earlier):
    """{part: its contribution to (profit of later - profit of earlier)}. The contribution of a
    cost is minus its difference, so the parts add up to the difference in profit."""
    parts = {}
    for part in PROFIT_PARTS:
        change = later["means"][part] - earlier["means"][part]
        parts[part] = (change if part == REVENUE else -change) + 0.0     # no "-0.0"
    total = later["means"]["profit"] - earlier["means"]["profit"]
    if not math.isclose(sum(parts.values()), total, abs_tol=1e-6):
        raise AssertionError(f"parts add up to {sum(parts.values())}, profit differs by {total}")
    parts["total"] = total
    return parts


def shares(counts):
    """Share of the devices of a segment in each outcome (pooled over all days)."""
    n = counts["devices"]
    return {"on time": counts["DELIVERED"] / n,
            "late": counts["DELIVERED_LATE"] / n,
            "not completed": counts["NOT_COMPLETED"] / n,
            "failed": counts["FAILED"] / n,
            "abandoned": counts["ABANDONED_AT_INTAKE"] / n}


def pairs(results):
    return [(results[1], results[0]), (results[2], results[0]), (results[2], results[1])]


def save_tables(results):
    with open(PARTS_PATH, "w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(("alternative a", "alternative b", "part", "contribution to a - b"))
        for later, earlier in pairs(results):
            for part, value in profit_difference(later, earlier).items():
                writer.writerow((later["name"], earlier["name"], part, value))
    with open(SEGMENTS_PATH, "w", newline="") as handle:
        writer = csv.writer(handle)
        names = list(shares({"devices": 1, **{s.name: 0 for s in FinalStatus}}))
        writer.writerow(("alternative", "family", "segment", "devices per day",
                         "revenue per day", "repairs started per day", "repair minutes per day",
                         *names))
        for result in results:
            for (family, segment), counts in result["segments"].items():
                writer.writerow((result["name"], family, segment, counts["devices"],
                                 counts[REVENUE], counts[REPAIRS_STARTED],
                                 counts[REPAIR_MINUTES], *shares(counts).values()))


def print_report(results):
    titles = [r["name"] for r in results]
    print(f"{results[0]['days']} days per alternative, identical to the saved days of stage B")
    print("alternatives: " + " | ".join(titles))

    print("\nMoney, mean per day")
    for part in PROFIT_PARTS + ("profit",):
        print(f"  {part:24s}" + "".join(f"{r['means'][part]:12.1f}" for r in results))

    print("\nContribution of every part to the difference in profit")
    for later, earlier in pairs(results):
        print(f"  {later['name']} - {earlier['name']}")
        for part, value in profit_difference(later, earlier).items():
            print(f"    {part:24s}{value:+10.1f}")

    print("\nSegments: devices per day, revenue per day, share of the segment per outcome")
    for key in results[0]["segments"]:
        print(f"  {key[0]}: {key[1]}")
        for result in results:
            counts = result["segments"][key]
            cells = "  ".join(f"{n} {v:6.1%}" for n, v in shares(counts).items())
            print(f"    {result['name']:28s}{counts['devices']:7.1f}{counts[REVENUE]:9.0f}  {cells}")

    print("\nRepair work per route: repairs started / billed minutes, mean per day")
    for route in RepairRoute:
        cells = "".join(
            f"   {r['segments'][('route', route.name.lower())][REPAIRS_STARTED]:7.1f} / "
            f"{r['segments'][('route', route.name.lower())][REPAIR_MINUTES]:7.1f}" for r in results)
        print(f"  {route.name.lower():16s}{cells}")

    print("\nStations: utilization / mean queue length")
    for name in [k for k in results[0]["means"] if k.startswith("utilization ")]:
        station = name.removeprefix("utilization ")
        cells = "".join(f"   {r['means'][name]:6.3f} / {r['means'][f'mean queue {station}']:6.2f}"
                        for r in results)
        print(f"  {station:16s}{cells}")


def main():
    saved = [cr.read_saved_days(cr.saved_days_path(j)) for j, _ in sb.alternatives()]
    results = [analyse_alternative(ex.make_experiment(letters, j, "final"), saved[j])
               for j, letters in sb.alternatives()]
    print_report(results)
    save_tables(results)
    return results


if __name__ == "__main__":
    main()
