"""All random sampling of the simulation, from U(0,1) only (T3 adapted to T4, decisions 25, 31, 32).

Two layers:
  1. General layer: exponential, uniform, discrete, Bernoulli, normal (Box-Muller).
  2. System layer: arrivals, device type, route, failures and durations. Every parameter is
     read from Config, so an improvement package changes numbers and never this code.
On top of them, one service-duration sampler per station takes the device and applies the
multipliers (0.6 for a repeat repair, 0.8 for fast mode).

The mathematics of T3 is unchanged: inverse transform for exponential, uniform, discrete,
f_R and f_Q; Box-Muller (cos only, PD-08) for the normal variable.
"""

import math

from config import (COMPLEX_REPAIR_STATION_NAME, DIAGNOSIS_STATION_NAME, INTAKE_STATION_NAME,
                    PACKING_STATION_NAME, PICKUP_STATION_NAME, QUALITY_CHECK_STATION_NAME,
                    SHORT_REPAIR_STATION_NAME)
from enums import RepairRoute


class SamplingAlgorithms:

    def __init__(self, config, random_source):
        self.config = config
        self.random_source = random_source   # random.Random(seed): one source per replication

        # station name -> sampler (device -> minutes), used when the stations are built
        self._service_samplers = {
            INTAKE_STATION_NAME: self.sample_service_duration_at_intake,
            DIAGNOSIS_STATION_NAME: self.sample_service_duration_at_diagnosis,
            SHORT_REPAIR_STATION_NAME: self.sample_service_duration_at_short_repair,
            COMPLEX_REPAIR_STATION_NAME: self.sample_service_duration_at_complex_repair,
            QUALITY_CHECK_STATION_NAME: self.sample_service_duration_at_quality_check,
            PACKING_STATION_NAME: self.sample_service_duration_at_packing,
            PICKUP_STATION_NAME: self.sample_service_duration_at_pickup,
        }

    # ==================================================================
    # 1. General layer
    # ==================================================================

    def sample_uniform_zero_one(self):
        """The only place that touches the random source. U is in [0, 1)."""
        return self.random_source.random()

    def sample_exponential(self, mean):
        """Inverse transform: X = -mean * ln(1 - U)."""
        u = self.sample_uniform_zero_one()
        return -mean * math.log(1.0 - u)             # 1 - U is in (0, 1], so the log is defined

    def sample_uniform(self, low, high):
        """Inverse transform for U(low, high): X = low + (high - low) * U."""
        u = self.sample_uniform_zero_one()
        return low + (high - low) * u

    def sample_discrete(self, values, probabilities):
        """Inverse transform on the cumulative probabilities (one U per sample).

        Returns the first value whose cumulative probability exceeds U. If rounding makes
        the cumulative sum end slightly below 1, a U in the gap returns the last value.
        Config.validate guarantees that the probabilities sum to 1.
        """
        if not values or len(values) != len(probabilities):
            raise ValueError("values and probabilities must be non-empty and of equal length")
        u = self.sample_uniform_zero_one()
        cumulative = 0.0
        for value, probability in zip(values, probabilities):
            cumulative += probability
            if u < cumulative:
                return value
        return values[-1]

    def sample_event_happens(self, probability):
        """Bernoulli by inverse transform: True with the given probability."""
        u = self.sample_uniform_zero_one()
        return u < probability                       # bucket [0, p)

    def sample_normal_positive(self, mean, standard_deviation):
        """Box-Muller, resampled until positive (PDF p.5: no clipping to zero).

        Only the cos value of each (u1, u2) pair is used (decision PD-08).
        """
        while True:
            u1 = self.sample_uniform_zero_one()
            u2 = self.sample_uniform_zero_one()
            z = math.sqrt(-2 * math.log(1 - u1)) * math.cos(2 * math.pi * u2)
            x = standard_deviation * z + mean
            if x > 0:
                return x                             # otherwise discard and sample a new pair

    # ==================================================================
    # 2. System layer
    # ==================================================================

    def sample_next_private_arrival_time(self, current_time):
        """Next private arrival after current_time, or None if there are no more arrivals.

        A candidate that falls on a segment boundary or beyond it is cancelled, and a new
        sample starts from the boundary with the mean of the next segment (PDF p.2).
        """
        search_start_time = current_time
        for _, segment_end_time, mean_inter_arrival_time in self.config.private_arrival_segments:
            if search_start_time >= segment_end_time:
                continue                             # this segment is already behind us
            candidate_arrival_time = search_start_time + self.sample_exponential(
                mean_inter_arrival_time)
            if candidate_arrival_time < segment_end_time:
                return candidate_arrival_time
            search_start_time = segment_end_time
        return None                                  # reached the last arrival minute (420)

    def sample_store_box_size(self):
        sizes = self.config.store_box_size_probabilities
        return self.sample_discrete(list(sizes), list(sizes.values()))

    def sample_device_type(self):
        types = self.config.device_type_probabilities
        return self.sample_discrete(list(types), list(types.values()))

    def sample_repair_route(self, device_type):
        """Bernoulli whose parameter depends on the device type."""
        complex_probability = self.config.complex_repair_probability_by_type[device_type]
        if self.sample_event_happens(complex_probability):
            return RepairRoute.COMPLEX
        return RepairRoute.SHORT

    def sample_inspection_failure(self, inspection_number, route):
        """True if the device fails the inspection. Inspection 1 depends on the route."""
        if inspection_number == 1:
            failure_probability = self.config.first_failure_probability_by_route[route]
        elif inspection_number == 2:
            failure_probability = self.config.second_failure_probability
        else:
            raise ValueError(f"inspection_number must be 1 or 2, got {inspection_number}")
        return self.sample_event_happens(failure_probability)

    # ---------- base durations (no device, no multipliers) ----------

    def sample_intake_duration(self):
        return self.sample_uniform(*self.config.intake_duration_range)

    def sample_diagnosis_duration(self):
        mean = 1 / self.config.diagnosis_rate        # the fitted lambda is the single source
        return self.sample_exponential(mean)

    def sample_short_repair_duration(self):
        """Piecewise inverse transform for f_R on [4, 16] (one U per sample)."""
        u = self.sample_uniform_zero_one()
        if u < 1 / 9:                                # segment 1: x in [4, 8)
            return 4 + 4 * (9 * u) ** (1 / 3)
        elif u < 4 / 9:                              # segment 2: x in [8, 12)
            return 12 * u + 20 / 3
        else:                                        # segment 3: x in [12, 16]
            return 16 - 12 * math.sqrt((1 - u) / 5)

    def sample_complex_repair_duration(self):
        return self.sample_normal_positive(self.config.complex_repair_mean,
                                           self.config.complex_repair_std)

    def sample_quality_inspection_duration(self):
        """Piecewise inverse transform for f_Q on [2, 10] (one U per sample)."""
        u = self.sample_uniform_zero_one()
        if u < 0.5:                                  # segment 1: t in [2, 4)
            return 2 + 2 * (2 * u) ** (1 / 3)
        elif u < 0.75:                               # segment 2: t in [4, 6)
            return 8 * u
        else:                                        # segment 3: t in [6, 10]
            return 10 - 8 * math.sqrt(1 - u)

    def sample_packing_duration(self):
        return self.sample_normal_positive(self.config.packing_mean, self.config.packing_std)

    def sample_pickup_arrival_delay(self):
        return self.sample_uniform(*self.config.pickup_arrival_delay_range)

    def sample_pickup_service_duration(self):
        return self.sample_uniform(*self.config.pickup_service_duration_range)

    # ==================================================================
    # 3. Service durations per station: take the device, apply the multipliers
    # ==================================================================

    def service_duration_sampler_for(self, station_name):
        """The sampler (device -> minutes) that a station receives when it is built."""
        if station_name not in self._service_samplers:
            raise ValueError(f"unknown station name '{station_name}'")
        return self._service_samplers[station_name]

    def sample_service_duration_at_intake(self, device):
        return self.sample_intake_duration()

    def sample_service_duration_at_diagnosis(self, device):
        return self.sample_diagnosis_duration()

    def sample_service_duration_at_short_repair(self, device):
        # check first, so that a bad device does not consume a random number
        repeat_factor = self._repeat_repair_factor(device)
        return (self.sample_short_repair_duration() * repeat_factor
                * self.config.short_repair_duration_factor)     # fast mode applies to repeats too

    def sample_service_duration_at_complex_repair(self, device):
        repeat_factor = self._repeat_repair_factor(device)
        return self.sample_complex_repair_duration() * repeat_factor

    def sample_service_duration_at_quality_check(self, device):
        return self.sample_quality_inspection_duration()

    def sample_service_duration_at_packing(self, device):
        return self.sample_packing_duration()

    def sample_service_duration_at_pickup(self, device):
        return self.sample_pickup_service_duration()

    def _repeat_repair_factor(self, device):
        """0.6 for the repeat repair (after one failed inspection), 1 for the first repair."""
        failed_count = device.failed_inspections_count
        if failed_count == 0:
            return 1.0
        if failed_count == 1:
            return self.config.repeat_repair_duration_factor
        raise ValueError(
            f"a device with {failed_count} failed inspections cannot be repaired again")
