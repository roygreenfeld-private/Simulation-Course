"""Unit tests for SamplingAlgorithms (T6, part 2).

Fixed lists of U values (FakeRandom) pin each inverse transform at its edges
(PD-09: u = 0, u close to 1, segment boundaries). Seeded runs check reproducibility.
Run: python3 test_sampling_algorithms.py   (or with pytest)
"""
import inspect
import math
import os
import random
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

import pytest

import sampling_algorithms
from config import Config, STATION_NAMES
from enums import DeviceType, RepairRoute
from sampling_algorithms import SamplingAlgorithms

JUST_BELOW_ONE = math.nextafter(1.0, 0.0)    # the largest value random.random() can return


# ---------- helpers ----------

class FakeRandom:
    """Returns the given U values in order and counts how many were used."""

    def __init__(self, values):
        self.values = list(values)
        self.used = 0

    def random(self):
        if self.used >= len(self.values):
            raise AssertionError("the sampler asked for more random numbers than expected")
        value = self.values[self.used]
        self.used += 1
        return value


def make_sampler(values, config=None):
    random_source = FakeRandom(values)
    return SamplingAlgorithms(config or Config(), random_source), random_source


def make_device(failed_inspections_count=0):
    return SimpleNamespace(failed_inspections_count=failed_inspections_count)


def seeded_sampler(seed, config=None):
    return SamplingAlgorithms(config or Config(), random.Random(seed))


# ================= general layer =================

def test_exponential_edges():
    sampler, _ = make_sampler([0.0, 0.5, JUST_BELOW_ONE])
    assert sampler.sample_exponential(4) == 0.0                       # u = 0 -> 0
    assert sampler.sample_exponential(4) == pytest.approx(4 * math.log(2))
    largest = sampler.sample_exponential(4)                           # u close to 1: finite
    assert math.isfinite(largest) and largest > 100


def test_uniform_edges():
    sampler, _ = make_sampler([0.0, 0.5, JUST_BELOW_ONE])
    assert sampler.sample_uniform(10, 25) == 10
    assert sampler.sample_uniform(10, 25) == 17.5
    # for u within 1e-16 of 1, floating-point rounding can return exactly the upper bound
    assert sampler.sample_uniform(10, 25) <= 25


def test_discrete_bucket_boundaries():
    values, probabilities = ["a", "b", "c"], [0.2, 0.3, 0.5]
    sampler, _ = make_sampler([0.0, 0.1999, 0.2, 0.4999, 0.5, JUST_BELOW_ONE])
    assert [sampler.sample_discrete(values, probabilities) for _ in range(6)] == [
        "a", "a", "b", "b", "c", "c",     # a value exactly on a boundary belongs to the next bucket
    ]


def test_discrete_rounding_gap_returns_last_value():
    # cumulative sum is 0.9999999, so U in the gap would otherwise fall through
    sampler, _ = make_sampler([0.99999995])
    assert sampler.sample_discrete(["a", "b"], [0.5, 0.4999999]) == "b"


@pytest.mark.parametrize("values, probabilities", [([], []), (["a", "b"], [1.0])])
def test_discrete_rejects_bad_input_before_using_a_random_number(values, probabilities):
    sampler, random_source = make_sampler([0.5])
    with pytest.raises(ValueError):
        sampler.sample_discrete(values, probabilities)
    assert random_source.used == 0


def test_event_happens_boundary():
    sampler, _ = make_sampler([0.0, 0.2999, 0.3, JUST_BELOW_ONE])
    assert [sampler.sample_event_happens(0.3) for _ in range(4)] == [True, True, False, False]


def test_event_with_probability_zero_and_one():
    sampler, _ = make_sampler([0.0, JUST_BELOW_ONE, 0.0, JUST_BELOW_ONE])
    assert [sampler.sample_event_happens(0.0) for _ in range(2)] == [False, False]
    assert [sampler.sample_event_happens(1.0) for _ in range(2)] == [True, True]


def test_normal_positive_u1_zero_returns_the_mean():
    sampler, _ = make_sampler([0.0, 0.3])
    assert sampler.sample_normal_positive(2.5, 0.5) == pytest.approx(2.5)


def test_normal_positive_discards_a_non_positive_value_and_resamples():
    # first pair: z = -1.1774, x = -0.1774 -> discarded. second pair: z = +1.1774
    sampler, random_source = make_sampler([0.5, 0.5, 0.5, 0.0])
    z = math.sqrt(-2 * math.log(0.5))
    assert sampler.sample_normal_positive(1.0, 1.0) == pytest.approx(1.0 + z)
    assert random_source.used == 4          # two numbers per attempt, cos only


def test_normal_positive_never_returns_a_non_positive_value():
    sampler = seeded_sampler(1)
    # mean 0.5, std 1: about 30% of raw draws are negative
    assert all(sampler.sample_normal_positive(0.5, 1.0) > 0 for _ in range(5000))


# ================= system layer: private arrivals =================

def arrival_sampler(sampled_values, config=None):
    """A sampler whose sample_exponential returns fixed values and records the means asked."""
    sampler, _ = make_sampler([], config)
    requested_means = []
    values = iter(sampled_values)

    def fake_exponential(mean):
        requested_means.append(mean)
        return next(values)

    sampler.sample_exponential = fake_exponential
    return sampler, requested_means


def test_arrival_inside_the_current_segment():
    sampler, means = arrival_sampler([10])
    assert sampler.sample_next_private_arrival_time(0) == 10
    assert means == [4]


def test_arrival_in_each_segment_uses_that_segment_mean():
    for current_time, expected_mean in [(0, 4), (119.9, 4), (120, 3), (150, 3), (299.9, 3), (300, 5), (419, 5)]:
        sampler, means = arrival_sampler([0.01])
        sampler.sample_next_private_arrival_time(current_time)
        assert means[0] == expected_mean, current_time


def test_candidate_beyond_boundary_is_cancelled_and_restarted_from_the_boundary():
    sampler, means = arrival_sampler([10, 6])       # 115 + 10 = 125 >= 120 -> cancel
    assert sampler.sample_next_private_arrival_time(115) == 126    # restart: 120 + 6
    assert means == [4, 3]


def test_candidate_exactly_on_the_boundary_is_cancelled():
    sampler, means = arrival_sampler([4, 3])        # 116 + 4 = 120, exactly the boundary
    assert sampler.sample_next_private_arrival_time(116) == 123    # restart: 120 + 3
    assert means == [4, 3]


def test_candidate_just_before_the_boundary_is_kept():
    sampler, means = arrival_sampler([3.999])
    assert sampler.sample_next_private_arrival_time(116) == pytest.approx(119.999)
    assert means == [4]


def test_two_boundaries_crossed_in_one_call():
    sampler, means = arrival_sampler([50, 200, 1])
    assert sampler.sample_next_private_arrival_time(119) == 301    # 300 + 1
    assert means == [4, 3, 5]


def test_candidate_beyond_420_is_not_an_arrival():
    sampler, means = arrival_sampler([5])           # 419 + 5 = 424 -> cancelled
    assert sampler.sample_next_private_arrival_time(419) is None
    assert means == [5]


def test_candidate_exactly_420_is_not_an_arrival():
    sampler, _ = arrival_sampler([1])
    assert sampler.sample_next_private_arrival_time(419) is None


def test_current_time_at_or_after_420_uses_no_random_number():
    sampler, random_source = make_sampler([])
    assert sampler.sample_next_private_arrival_time(420) is None
    assert sampler.sample_next_private_arrival_time(500) is None
    assert random_source.used == 0


def test_arrival_segments_come_from_config():
    config = Config().create_modified_copy(private_arrival_segments=[(0, 420, 10)])
    sampler, means = arrival_sampler([7], config)
    assert sampler.sample_next_private_arrival_time(200) == 207
    assert means == [10]


def test_first_arrival_from_time_zero_is_positive_and_before_420():
    sampler = seeded_sampler(7)
    arrivals = [sampler.sample_next_private_arrival_time(0) for _ in range(200)]
    assert all(arrival is None or 0 < arrival < 420 for arrival in arrivals)


# ================= system layer: discrete choices =================

def test_device_type_boundaries_and_enum_type():
    sampler, _ = make_sampler([0.0, 0.4999, 0.5, 0.7499, 0.75, JUST_BELOW_ONE])
    assert [sampler.sample_device_type() for _ in range(6)] == [
        DeviceType.SPEAKER, DeviceType.SPEAKER,
        DeviceType.PROJECTOR, DeviceType.PROJECTOR,
        DeviceType.CAMERA, DeviceType.CAMERA,
    ]


def test_device_type_probabilities_come_from_config():
    config = Config().create_modified_copy(device_type_probabilities={
        DeviceType.SPEAKER: 0.1, DeviceType.PROJECTOR: 0.1, DeviceType.CAMERA: 0.8})
    sampler, _ = make_sampler([0.5], config)
    assert sampler.sample_device_type() == DeviceType.CAMERA


def test_store_box_size_boundaries_and_type():
    sampler, _ = make_sampler([0.0, 0.1499, 0.15, 0.4999, 0.5, 0.8499, 0.85, JUST_BELOW_ONE])
    sizes = [sampler.sample_store_box_size() for _ in range(8)]
    assert sizes == [3, 3, 4, 4, 5, 5, 6, 6]
    assert all(type(size) is int for size in sizes)


@pytest.mark.parametrize("device_type, boundary", [
    (DeviceType.SPEAKER, 0.25), (DeviceType.PROJECTOR, 0.50), (DeviceType.CAMERA, 0.40)])
def test_repair_route_boundary_per_device_type(device_type, boundary):
    sampler, _ = make_sampler([boundary - 0.0001, boundary, JUST_BELOW_ONE, 0.0])
    assert sampler.sample_repair_route(device_type) is RepairRoute.COMPLEX   # u < p
    assert sampler.sample_repair_route(device_type) is RepairRoute.SHORT     # u = p
    assert sampler.sample_repair_route(device_type) is RepairRoute.SHORT
    assert sampler.sample_repair_route(device_type) is RepairRoute.COMPLEX   # u = 0


@pytest.mark.parametrize("inspection, route, boundary", [
    (1, RepairRoute.SHORT, 0.12), (1, RepairRoute.COMPLEX, 0.20),
    (2, RepairRoute.SHORT, 0.05), (2, RepairRoute.COMPLEX, 0.05)])
def test_inspection_failure_boundaries(inspection, route, boundary):
    sampler, _ = make_sampler([boundary - 0.0001, boundary])
    assert sampler.sample_inspection_failure(inspection, route) is True
    assert sampler.sample_inspection_failure(inspection, route) is False


def test_inspection_failure_uses_the_package_probabilities():
    # package F: first-inspection failure of the short route rises to 0.25
    config = Config().create_modified_copy(first_failure_probability_by_route={
        RepairRoute.SHORT: 0.25, RepairRoute.COMPLEX: 0.20})
    sampler, _ = make_sampler([0.20, 0.20], config)
    assert sampler.sample_inspection_failure(1, RepairRoute.SHORT) is True
    assert sampler.sample_inspection_failure(1, RepairRoute.COMPLEX) is False


def test_inspection_number_other_than_1_or_2_is_rejected_without_sampling():
    sampler, random_source = make_sampler([0.5])
    with pytest.raises(ValueError):
        sampler.sample_inspection_failure(3, RepairRoute.SHORT)
    assert random_source.used == 0


# ================= base durations =================

def test_intake_duration_edges():
    sampler, _ = make_sampler([0.0, 0.5, JUST_BELOW_ONE])
    assert [sampler.sample_intake_duration() for _ in range(2)] == [1.0, 2.0]
    assert 2.99 < sampler.sample_intake_duration() <= 3


def test_pickup_durations_edges():
    sampler, _ = make_sampler([0.0, JUST_BELOW_ONE, 0.0, 0.5])
    assert sampler.sample_pickup_arrival_delay() == 10
    assert 24.99 < sampler.sample_pickup_arrival_delay() <= 25
    assert sampler.sample_pickup_service_duration() == 1
    assert sampler.sample_pickup_service_duration() == 1.75


def test_diagnosis_mean_is_one_over_lambda_from_config():
    sampler, _ = make_sampler([0.5])
    assert sampler.sample_diagnosis_duration() == pytest.approx(
        math.log(2) / Config().diagnosis_rate)
    changed = Config().create_modified_copy(diagnosis_rate=0.5)
    sampler, _ = make_sampler([0.5], changed)
    assert sampler.sample_diagnosis_duration() == pytest.approx(math.log(2) / 0.5)


def test_short_repair_f_r_edges_and_segment_boundaries():
    sampler, _ = make_sampler([0.0, 1 / 9, 4 / 9, JUST_BELOW_ONE])
    assert sampler.sample_short_repair_duration() == pytest.approx(4)       # lower end
    assert sampler.sample_short_repair_duration() == pytest.approx(8)       # 1/9: x = 8
    assert sampler.sample_short_repair_duration() == pytest.approx(12)      # 4/9: x = 12
    assert sampler.sample_short_repair_duration() == pytest.approx(16)      # upper end


def test_short_repair_is_continuous_and_increasing_across_u():
    sampler, _ = make_sampler([i / 1000 for i in range(1000)])
    samples = [sampler.sample_short_repair_duration() for _ in range(1000)]
    assert all(4 <= x <= 16 for x in samples)
    assert all(later >= earlier for earlier, later in zip(samples, samples[1:]))


def values_around(method_name, boundary, epsilon=1e-9):
    below, _ = make_sampler([boundary - epsilon])
    above, _ = make_sampler([boundary + epsilon])
    return getattr(below, method_name)(), getattr(above, method_name)()


@pytest.mark.parametrize("boundary", [1 / 9, 4 / 9])
def test_short_repair_has_no_jump_at_the_segment_boundaries(boundary):
    below, above = values_around("sample_short_repair_duration", boundary)
    assert abs(above - below) < 1e-6      # the CDF is continuous, so the inverse is too


def test_quality_inspection_f_q_edges_and_segment_boundaries():
    sampler, _ = make_sampler([0.0, 0.5, 0.75, JUST_BELOW_ONE])
    assert sampler.sample_quality_inspection_duration() == pytest.approx(2)
    assert sampler.sample_quality_inspection_duration() == pytest.approx(4)  # u = 1/2
    assert sampler.sample_quality_inspection_duration() == pytest.approx(6)  # u = 3/4
    assert sampler.sample_quality_inspection_duration() == pytest.approx(10)


def test_quality_inspection_is_continuous_and_increasing_across_u():
    sampler, _ = make_sampler([i / 1000 for i in range(1000)])
    samples = [sampler.sample_quality_inspection_duration() for _ in range(1000)]
    assert all(2 <= x <= 10 for x in samples)
    assert all(later >= earlier for earlier, later in zip(samples, samples[1:]))


@pytest.mark.parametrize("boundary", [0.5, 0.75])
def test_quality_inspection_has_no_jump_at_the_segment_boundaries(boundary):
    below, above = values_around("sample_quality_inspection_duration", boundary)
    assert abs(above - below) < 1e-6


def test_complex_repair_and_packing_use_config_parameters():
    sampler, _ = make_sampler([0.0, 0.3, 0.0, 0.3])
    assert sampler.sample_complex_repair_duration() == pytest.approx(21.624)   # u1 = 0 -> mean
    assert sampler.sample_packing_duration() == pytest.approx(2.5)
    changed = Config().create_modified_copy(packing_mean=3.0)
    sampler, _ = make_sampler([0.0, 0.3], changed)
    assert sampler.sample_packing_duration() == pytest.approx(3.0)


# ================= service durations per station (with the device) =================

def test_first_repair_has_no_multiplier():
    base, _ = make_sampler([0.5])
    service, _ = make_sampler([0.5])
    assert service.sample_service_duration_at_short_repair(make_device(0)) == pytest.approx(
        base.sample_short_repair_duration())


def test_repeat_repair_is_sixty_percent_of_a_new_sample():
    base, _ = make_sampler([0.5])
    service, _ = make_sampler([0.5])
    assert service.sample_service_duration_at_short_repair(make_device(1)) == pytest.approx(
        0.6 * base.sample_short_repair_duration())


def test_complex_repeat_repair_is_sixty_percent():
    base, _ = make_sampler([0.0, 0.3])
    service, _ = make_sampler([0.0, 0.3])
    assert service.sample_service_duration_at_complex_repair(make_device(1)) == pytest.approx(
        0.6 * base.sample_complex_repair_duration())


def test_fast_mode_scales_the_short_repair_including_the_repeat():
    fast = Config().create_modified_copy(short_repair_duration_factor=0.8)
    base, _ = make_sampler([0.5])
    base_value = base.sample_short_repair_duration()
    first, _ = make_sampler([0.5], fast)
    repeat, _ = make_sampler([0.5], fast)
    assert first.sample_service_duration_at_short_repair(make_device(0)) == pytest.approx(
        0.8 * base_value)
    assert repeat.sample_service_duration_at_short_repair(make_device(1)) == pytest.approx(
        0.6 * 0.8 * base_value)                                          # PDF p.7


def test_fast_mode_does_not_change_the_complex_repair():
    fast = Config().create_modified_copy(short_repair_duration_factor=0.8)
    normal, _ = make_sampler([0.0, 0.3])
    changed, _ = make_sampler([0.0, 0.3], fast)
    assert changed.sample_service_duration_at_complex_repair(make_device(0)) == pytest.approx(
        normal.sample_service_duration_at_complex_repair(make_device(0)))


def test_device_with_two_failures_cannot_be_repaired_and_uses_no_random_number():
    for method in ("sample_service_duration_at_short_repair",
                   "sample_service_duration_at_complex_repair"):
        sampler, random_source = make_sampler([0.5, 0.5])
        with pytest.raises(ValueError):
            getattr(sampler, method)(make_device(2))
        assert random_source.used == 0


def test_each_service_sampler_uses_the_expected_number_of_random_numbers():
    expected = {"intake": 1, "diagnosis": 1, "short_repair": 1, "quality_check": 1,
                "pickup": 1, "packing": 2, "complex_repair": 2}    # normals: u1 and u2 per try
    for station_name, count in expected.items():
        sampler, random_source = make_sampler([0.0, 0.3] if count == 2 else [0.5])
        value = sampler.service_duration_sampler_for(station_name)(make_device(0))
        assert value > 0, station_name
        assert random_source.used == count, station_name


def test_every_station_has_a_sampler_and_unknown_names_are_rejected():
    sampler = seeded_sampler(3)
    for station_name in STATION_NAMES:
        assert sampler.service_duration_sampler_for(station_name)(make_device(0)) > 0
    with pytest.raises(ValueError):
        sampler.service_duration_sampler_for("shipping")


def test_stations_that_ignore_the_device_accept_none():
    sampler = seeded_sampler(4)
    for station_name in ("intake", "diagnosis", "quality_check", "packing", "pickup"):
        assert sampler.service_duration_sampler_for(station_name)(None) > 0


# ================= reproducibility and the single random source =================

def run_mixed_sequence(sampler):
    device = make_device(0)
    return [
        sampler.sample_next_private_arrival_time(0), sampler.sample_device_type(),
        sampler.sample_store_box_size(), sampler.sample_repair_route(DeviceType.CAMERA),
        sampler.sample_inspection_failure(1, RepairRoute.SHORT),
        sampler.sample_service_duration_at_short_repair(device),
        sampler.sample_service_duration_at_complex_repair(device),
        sampler.sample_service_duration_at_quality_check(device),
        sampler.sample_service_duration_at_packing(device),
    ]


def test_same_seed_gives_the_same_sequence_and_different_seeds_differ():
    assert run_mixed_sequence(seeded_sampler(2027)) == run_mixed_sequence(seeded_sampler(2027))
    assert run_mixed_sequence(seeded_sampler(2027)) != run_mixed_sequence(seeded_sampler(2028))


def test_sampling_does_not_use_the_global_random_module(monkeypatch):
    def forbidden():
        raise AssertionError("the global random generator must not be used")

    monkeypatch.setattr(random, "random", forbidden)
    run_mixed_sequence(seeded_sampler(1))        # must not raise


def test_the_module_does_not_use_numpy_or_scipy():
    source = inspect.getsource(sampling_algorithms)       # PD-03
    assert "numpy" not in source and "scipy" not in source
