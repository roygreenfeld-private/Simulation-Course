"""T10, step 5 (A-37): validation of the current state against values computed from the PDF.

There is no output data from the real lab, so the "reality" we compare with is what the
PDF itself implies. Part (a) of TEST_PLAN.md section 6: the inputs of the model must
come back out of it on average (arrivals, urgent share, device types, repair routes,
box size), and the offered load of each station predicts where the queues will build.

Every day is an independent replication with its own seed (PD-02). The analytic values
are written in ANALYTIC below with their derivation, and were computed by hand before
the run. Run from this folder: python3 validation_runs.py [number_of_days]
"""
import math
import os
import statistics
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "05_implementation", "src"))
from config import Config
from enums import DeviceSource, DeviceType, FinalStatus, RepairRoute
from event_registry import all_event_classes
from run_statistics import Statistics
from simulation import Simulation

DEFAULT_DAYS = 200
FIRST_SEED = 1000      # seeds 1000.. are not used by any test

# ---------- analytic values from the PDF (computed by hand, TEST_PLAN.md section 6) ----------
PRIVATE_PER_DAY = 120 / 4 + 180 / 3 + 120 / 5          # 30 + 60 + 24 = 114 (memoryless restart)
MEAN_BOX_SIZE = 3 * 0.15 + 4 * 0.35 + 5 * 0.35 + 6 * 0.15   # 4.5
STORE_PER_DAY = 7 * MEAN_BOX_SIZE                      # 31.5
COMPLEX_SHARE = 0.5 * 0.25 + 0.25 * 0.50 + 0.25 * 0.40  # 0.35
ANALYTIC = {
    "private devices per day": PRIVATE_PER_DAY,
    "store devices per day": STORE_PER_DAY,
    "urgent share of private devices": 0.295,
    "speaker share": 0.50,
    "projector share": 0.25,
    "camera share": 0.25,
    "complex share of diagnosed devices": COMPLEX_SHARE,
    "mean box size": MEAN_BOX_SIZE,
}


def offered_load_table():
    """Offered load rho = arrival rate x mean work per device / servers, before any queue.

    The arrival rate is the daily mean over the 420 arrival minutes; the peak is
    [120, 300): private 1/3 per minute plus 3 boxes x 4.5 devices in 180 minutes.
    Work per repaired device includes the repeat repair: (1 + P(first failure) x 0.6).
    Inspections per device: 1 + P(first failure). Breaks are not included (they make
    the repair load about 10/ (6 x repair time) larger).
    Rho uses the ARRIVAL rate for every station. A station after a bottleneck (rho > 1)
    receives only what the bottleneck lets through, so its real load (packing) is lower.
    """
    mean_rate = (PRIVATE_PER_DAY + STORE_PER_DAY) / 420
    peak_rate = 1 / 3 + 3 * MEAN_BOX_SIZE / 180
    short_repair = 311 / 27                               # E[f_R], hand-computed
    complex_repair = 21.624
    quality = 1.75 + 1.25 + 11 / 6                        # E[f_Q], hand-computed
    rows = {
        "intake": (2.0, 2),
        "diagnosis": (1 / 0.2293, 2),
        "short_repair": ((1 - COMPLEX_SHARE) * short_repair * (1 + 0.12 * 0.6), 2),
        "complex_repair": (COMPLEX_SHARE * complex_repair * (1 + 0.20 * 0.6), 2),
        "quality_check": (quality * (1 + (1 - COMPLEX_SHARE) * 0.12 + COMPLEX_SHARE * 0.20), 1),
        "packing": (2.5, 1),
    }
    return {name: (work * mean_rate / servers, work * peak_rate / servers)
            for name, (work, servers) in rows.items()}


def run_day(seed, config):
    simulation = Simulation(config, seed=seed, event_classes=all_event_classes())
    simulation.prepare_day()
    simulation.statistics = Statistics(config)
    simulation.run_until_day_end()
    return simulation


def measures_of_day(simulation):
    devices = simulation.all_devices
    private = [d for d in devices if d.source == DeviceSource.PRIVATE]
    store = [d for d in devices if d.source == DeviceSource.STORE]
    diagnosed = [d for d in devices if d.repair_route is not None]
    boxes = len(set(d.arrival_time for d in store))
    stats = simulation.statistics
    row = {
        "private devices per day": len(private),
        "store devices per day": len(store),
        "urgent share of private devices": sum(d.is_urgent for d in private) / len(private),
        "speaker share": sum(d.device_type == DeviceType.SPEAKER for d in devices) / len(devices),
        "projector share": sum(d.device_type == DeviceType.PROJECTOR for d in devices) / len(devices),
        "camera share": sum(d.device_type == DeviceType.CAMERA for d in devices) / len(devices),
        "complex share of diagnosed devices":
            sum(d.repair_route == RepairRoute.COMPLEX for d in diagnosed) / len(diagnosed),
        "mean box size": len(store) / boxes,
    }
    for name, value in stats.utilization_by_station.items():
        row[f"utilization {name}"] = value
    for name, value in stats.average_queue_length_by_station.items():
        row[f"mean queue {name}"] = value
    for status in FinalStatus:
        row[f"share {status.name}"] = stats.status_counts[status] / len(devices)
    row["blocked minutes"] = stats.total_blocked_minutes
    row["net daily profit"] = stats.net_daily_profit()
    row["on-time delivery rate"] = stats.on_time_delivery_rate()
    return row


def summarize(rows):
    summary = {}
    for key in rows[0]:
        values = [row[key] for row in rows]
        mean = statistics.fmean(values)
        half_width = 1.96 * statistics.stdev(values) / math.sqrt(len(values))
        summary[key] = (mean, half_width)
    return summary


def main():
    days = int(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DAYS
    config = Config()
    rows = [measures_of_day(run_day(FIRST_SEED + i, config)) for i in range(days)]
    summary = summarize(rows)

    print(f"Current state, {days} independent days (seeds {FIRST_SEED}..{FIRST_SEED + days - 1})")
    print("\n(a) inputs that must come back out: analytic vs simulation mean +- 95% half width")
    for key, analytic in ANALYTIC.items():
        mean, half = summary[key]
        inside = abs(mean - analytic) <= half
        print(f"  {key:38s} {analytic:8.4f}   {mean:8.4f} +- {half:.4f}   "
              f"{'inside' if inside else 'OUTSIDE'}")

    print("\n(b) offered load rho (mean / peak) vs simulated utilization and mean queue")
    for name, (mean_rho, peak_rho) in offered_load_table().items():
        utilization = summary[f"utilization {name}"][0]
        queue = summary[f"mean queue {name}"][0]
        print(f"  {name:15s} rho {mean_rho:5.2f} / {peak_rho:5.2f}   "
              f"utilization {utilization:5.3f}   mean queue {queue:6.2f}")
    print("  note: rho uses the arrival rate; stations after a bottleneck get less (packing)")

    print("\n(c) outputs of the day (no analytic value; for T11)")
    for key in ("blocked minutes", "net daily profit", "on-time delivery rate"):
        mean, half = summary[key]
        print(f"  {key:25s} {mean:10.3f} +- {half:.3f}")
    for status in FinalStatus:
        mean, half = summary[f"share {status.name}"]
        print(f"  share {status.name:20s} {mean:7.3f} +- {half:.3f}")


if __name__ == "__main__":
    main()
