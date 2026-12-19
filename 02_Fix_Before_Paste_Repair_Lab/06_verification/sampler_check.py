"""T10, step 4 (PD-33): statistical verification of the three non-trivial samplers.

The edge checks of T3 (PD-09) test u = 0, u -> 1 and the segment boundaries. They cannot
catch a wrong formula INSIDE a segment (a wrong inverse of the middle part of f_R still
returns 4 and 16 at the edges). Here each sampler of the simulation is run N times and
compared with the density written directly from the PDF (not from our CDF):

  1. probability of each segment: sample share vs the area of the density on the segment
  2. mean: sample mean vs the theoretical mean (within 3 standard errors)
  3. a histogram drawn over the density (figure for the report)

numpy and matplotlib are used here only for the analysis and the figure, never inside
the simulation. Run from this folder: python3 sampler_check.py
"""
import math
import os
import random
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "05_implementation", "src"))
from config import Config
from sampling_algorithms import SamplingAlgorithms

SAMPLE_SIZE = 10_000
SEED = 2027
STANDARD_ERRORS_ALLOWED = 3.0


# ---------- the densities, written from the PDF (p.3, p.4, p.5) ----------

def density_short_repair(x):
    """f_R of the PDF, p.3."""
    if 4 <= x < 8:
        return (x - 4) ** 2 / 192
    if 8 <= x < 12:
        return 1 / 12
    if 12 <= x <= 16:
        return 5 * (16 - x) / 72
    return 0.0


def density_quality_check(t):
    """f_Q of the PDF, p.4."""
    if 2 <= t < 4:
        return 3 * (t - 2) ** 2 / 16
    if 4 <= t < 6:
        return 1 / 8
    if 6 <= t <= 10:
        return (10 - t) / 32
    return 0.0


def density_packing(x, mean=2.5, std=0.5):
    """Normal(2.5, 0.5) conditioned on x > 0 (PDF p.5): the normal density divided by P(X > 0)."""
    if x <= 0:
        return 0.0
    normal = math.exp(-0.5 * ((x - mean) / std) ** 2) / (std * math.sqrt(2 * math.pi))
    probability_positive = 0.5 * (1 + math.erf(mean / (std * math.sqrt(2))))
    return normal / probability_positive


# ---------- numeric helpers (analysis only) ----------

def integrate(function, low, high, points=20_001):
    """Trapezoid rule on a fine grid: area and first moment of the density on [low, high]."""
    xs = np.linspace(low, high, points)
    ys = np.array([function(x) for x in xs])
    return float(np.trapezoid(ys, xs)), float(np.trapezoid(xs * ys, xs))


def check_sampler(name, sampler, density, segments, support):
    samples = np.array([sampler() for _ in range(SAMPLE_SIZE)])
    total_area, theoretical_mean = integrate(density, *support)
    standard_error = samples.std(ddof=1) / math.sqrt(SAMPLE_SIZE)
    mean_gap_in_se = abs(samples.mean() - theoretical_mean) / standard_error
    rows = []
    for low, high in segments:
        area, _ = integrate(density, low, high)
        share = float(np.mean((samples >= low) & (samples < high)))
        rows.append((low, high, area, share))
    in_support = bool(np.all((samples >= support[0]) & (samples <= support[1])))
    return {
        "name": name, "samples": samples, "total_area": total_area,
        "theoretical_mean": theoretical_mean, "sample_mean": float(samples.mean()),
        "mean_gap_in_se": mean_gap_in_se, "segments": rows, "in_support": in_support,
        "density": density, "support": support,
    }


def print_result(result):
    print(f"\n=== {result['name']} ===")
    print(f"area of the density = {result['total_area']:.5f} (must be 1)")
    print(f"all samples inside {result['support']}: {result['in_support']}")
    print(f"mean: theoretical {result['theoretical_mean']:.4f}, sample {result['sample_mean']:.4f}, "
          f"gap = {result['mean_gap_in_se']:.2f} standard errors "
          f"({'OK' if result['mean_gap_in_se'] <= STANDARD_ERRORS_ALLOWED else 'CHECK'})")
    print("segment         P(theory)  share(sample)")
    for low, high, area, share in result["segments"]:
        print(f"[{low:5.2f},{high:5.2f})   {area:8.4f}   {share:8.4f}")


def plot_results(results, path):
    figure, axes = plt.subplots(1, len(results), figsize=(5 * len(results), 3.8))
    for axis, result in zip(axes, results):
        low, high = result["support"]
        axis.hist(result["samples"], bins=40, range=(low, high), density=True,
                  color="#9db4d8", edgecolor="white", label=f"{SAMPLE_SIZE:,} samples")
        xs = np.linspace(low, high, 400)
        axis.plot(xs, [result["density"](x) for x in xs], color="#b3471f", linewidth=2,
                  label="density from the PDF")
        axis.set_title(result["name"])
        axis.set_xlabel("minutes")
        axis.legend(fontsize=8)
    figure.tight_layout()
    figure.savefig(path, dpi=130)


def main():
    sampling = SamplingAlgorithms(Config(), random.Random(SEED))
    results = [
        check_sampler("Short repair f_R", sampling.sample_short_repair_duration,
                      density_short_repair, [(4, 8), (8, 12), (12, 16.000001)], (4, 16)),
        check_sampler("Quality check f_Q", sampling.sample_quality_inspection_duration,
                      density_quality_check, [(2, 4), (4, 6), (6, 10.000001)], (2, 10)),
        check_sampler("Packing N(2.5, 0.5) | x > 0", sampling.sample_packing_duration,
                      density_packing, [(0, 2.0), (2.0, 2.5), (2.5, 3.0), (3.0, 5.5)], (0, 5.5)),
    ]
    for result in results:
        print_result(result)
    figure_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sampler_check.png")
    plot_results(results, figure_path)
    print(f"\nfigure: {figure_path}")


if __name__ == "__main__":
    main()
