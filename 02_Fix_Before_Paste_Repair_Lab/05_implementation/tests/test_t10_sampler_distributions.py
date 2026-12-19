"""T10 (PD-33): the samplers of f_R, f_Q and packing follow the density of the PDF.

Edge checks (PD-09) cannot catch a wrong formula inside a segment, so here the share of
samples in each segment of the density is compared with the area of that segment, and
the sample mean with the theoretical mean. The areas and means were computed by hand
from the densities of the PDF (not from our CDFs):

  f_R (p.3):  areas 1/9, 1/3, 5/9            mean 7/9 + 10/3 + 200/27 = 311/27 = 11.5185
  f_Q (p.4):  areas 1/2, 1/4, 1/4            mean 1.75 + 1.25 + 11/6  = 4.8333
  packing:    N(2.5, 0.5) | x > 0; P(x <= 0) = Phi(-5) ~ 3e-7, so the mean is 2.5 and
              the areas around the mean are those of the normal: 0.1587, 0.3413

A fixed seed makes the test deterministic. The tolerance is 4 standard errors
(binomial for a share, s / sqrt(n) for the mean): a correct sampler fails it with
probability below 1e-4, while a wrong middle segment moves a share by far more.
The figure for the report: 06_verification/sampler_check.py.
Run: python3 -m pytest test_t10_sampler_distributions.py
"""
import math
import os
import random
import statistics
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from config import Config
from sampling_algorithms import SamplingAlgorithms

SAMPLE_SIZE = 20_000
TOLERANCE_IN_STANDARD_ERRORS = 4.0

CASES = {
    "short_repair": ("sample_short_repair_duration", 311 / 27,
                     [(4, 8, 1 / 9), (8, 12, 1 / 3), (12, 16.000001, 5 / 9)]),
    "quality_check": ("sample_quality_inspection_duration", 1.75 + 1.25 + 11 / 6,
                      [(2, 4, 1 / 2), (4, 6, 1 / 4), (6, 10.000001, 1 / 4)]),
    "packing": ("sample_packing_duration", 2.5,
                [(0, 2.0, 0.158655), (2.0, 2.5, 0.341345), (2.5, 3.0, 0.341345),
                 (3.0, math.inf, 0.158655)]),
}


def draw(method_name, seed=59):
    sampling = SamplingAlgorithms(Config(), random.Random(seed))
    sampler = getattr(sampling, method_name)
    return [sampler() for _ in range(SAMPLE_SIZE)]


@pytest.mark.parametrize("name", CASES)
def test_share_of_each_segment_matches_the_area_of_the_density(name):
    method_name, _, segments = CASES[name]
    samples = draw(method_name)
    for low, high, area in segments:
        share = sum(low <= x < high for x in samples) / SAMPLE_SIZE
        standard_error = math.sqrt(area * (1 - area) / SAMPLE_SIZE)
        assert abs(share - area) <= TOLERANCE_IN_STANDARD_ERRORS * standard_error, (low, high)


@pytest.mark.parametrize("name", CASES)
def test_sample_mean_matches_the_theoretical_mean(name):
    method_name, theoretical_mean, _ = CASES[name]
    samples = draw(method_name)
    standard_error = statistics.stdev(samples) / math.sqrt(SAMPLE_SIZE)
    assert abs(statistics.fmean(samples) - theoretical_mean) <= (
        TOLERANCE_IN_STANDARD_ERRORS * standard_error)
