"""All numeric parameters of the repair lab in one place (T4, decisions 25, 32, 33).

Values are the current state from Project2027A.pdf (page numbers in comments)
and the fitted distributions from T2. An improvement package is a modified
copy of this object (create_modified_copy); the simulation logic never changes.
"""

import copy
import math

from enums import DeviceType, RepairRoute

# One constant per station: a typo in a string is found only at run time, a typo in a name at once.
INTAKE_STATION_NAME = "intake"
DIAGNOSIS_STATION_NAME = "diagnosis"
SHORT_REPAIR_STATION_NAME = "short_repair"
COMPLEX_REPAIR_STATION_NAME = "complex_repair"
QUALITY_CHECK_STATION_NAME = "quality_check"
PACKING_STATION_NAME = "packing"
PICKUP_STATION_NAME = "pickup"

STATION_NAMES = (INTAKE_STATION_NAME, DIAGNOSIS_STATION_NAME, SHORT_REPAIR_STATION_NAME,
                 COMPLEX_REPAIR_STATION_NAME, QUALITY_CHECK_STATION_NAME,
                 PACKING_STATION_NAME, PICKUP_STATION_NAME)
REPAIR_STATION_NAMES = (SHORT_REPAIR_STATION_NAME, COMPLEX_REPAIR_STATION_NAME)   # the two stations with technicians


class Config:

    def __init__(self):
        # ---------- day (p.1, p.6) ----------
        self.day_end_minutes = 480
        self.last_arrival_minute = 420                  # no new arrivals from this minute

        # ---------- private customers (p.2-3) ----------
        # (segment start, segment end, mean inter-arrival time)
        self.private_arrival_segments = [(0, 120, 4), (120, 300, 3), (300, 420, 5)]
        self.urgent_probability = 0.20 + 0.005 * (59 % 20)   # group 59 -> 0.295
        self.intake_patience_regular = 20
        self.intake_patience_urgent = 14

        # ---------- delivery commitments, minutes from arrival (p.2-3) ----------
        self.delivery_commitment_regular = 180
        self.delivery_commitment_urgent = 100
        self.delivery_commitment_store = 240

        # ---------- store boxes (p.2) ----------
        self.store_box_times = [30, 90, 150, 210, 270, 330, 390]
        # order matters: the inverse transform walks the sizes in this order
        self.store_box_size_probabilities = {3: 0.15, 4: 0.35, 5: 0.35, 6: 0.15}

        # ---------- device types (p.3) ----------
        # order matters: speaker, projector, camera (same as T3)
        self.device_type_probabilities = {
            DeviceType.SPEAKER: 0.50, DeviceType.PROJECTOR: 0.25, DeviceType.CAMERA: 0.25,
        }
        self.complex_repair_probability_by_type = {
            DeviceType.SPEAKER: 0.25, DeviceType.PROJECTOR: 0.50, DeviceType.CAMERA: 0.40,
        }

        # ---------- workers (p.3-5); packages A, B, C change these ----------
        self.workers_per_station = {
            INTAKE_STATION_NAME: 2, DIAGNOSIS_STATION_NAME: 2,
            SHORT_REPAIR_STATION_NAME: 2, COMPLEX_REPAIR_STATION_NAME: 2,
            QUALITY_CHECK_STATION_NAME: 1, PACKING_STATION_NAME: 1, PICKUP_STATION_NAME: 1,
        }

        # ---------- service-time distributions ----------
        self.intake_duration_range = (1, 3)              # U(1,3), p.3
        self.diagnosis_rate = 0.2293                     # Exp, mean 4.361 (T2, PD-06)
        self.complex_repair_mean = 21.624                # Normal (T2, PD-07)
        self.complex_repair_std = 4.884
        self.packing_mean = 2.5                          # Normal > 0, p.5
        self.packing_std = 0.5
        self.pickup_arrival_delay_range = (10, 25)       # U(10,25), p.5
        self.pickup_service_duration_range = (1, 2.5)    # U(1,2.5), p.5
        self.short_repair_duration_factor = 1.0          # package F (fast mode): 0.8, p.7
        self.repeat_repair_duration_factor = 0.6         # p.4

        # ---------- technician breaks (p.4) ----------
        self.repairs_before_break = 6
        self.break_duration_minutes = 10

        # ---------- quality check (p.4) ----------
        self.quality_queue_limit = 6                     # package D: 12
        # final value per route; packages F, G and F+G set it explicitly (p.7)
        self.first_failure_probability_by_route = {
            RepairRoute.SHORT: 0.12, RepairRoute.COMPLEX: 0.20,
        }
        self.second_failure_probability = 0.05

        # ---------- pickup by private customers (p.5) ----------
        self.pickup_patience_minutes = 15
        self.pickup_return_delay_minutes = 30

        # ---------- shipments to stores (p.3, p.5) ----------
        self.shipment_departure_times = list(range(60, 481, 60))   # package E: 30..480
        self.shipment_capacity_units = 8
        self.shipment_units_by_type = {
            DeviceType.SPEAKER: 1, DeviceType.PROJECTOR: 2, DeviceType.CAMERA: 1,
        }

        # ---------- repair queue discipline (p.7) ----------
        self.prioritize_urgent_in_repair_queues = False  # package H: True

        # ---------- money, ILS (p.6-7) ----------
        self.revenue_regular = 160
        self.revenue_urgent = 230
        self.revenue_store = 140
        self.fixed_cost_per_day = 4500
        self.repair_cost_per_minute = 2
        self.spare_parts_cost_by_route = {RepairRoute.SHORT: 15, RepairRoute.COMPLEX: 45}
        self.packing_cost = 4
        self.penalty_abandoned_at_intake = 20
        self.penalty_failed = 60
        self.penalty_not_completed = 50
        self.penalty_late = 20
        self.package_cost_per_day = 0                    # current state

        self.validate()

    # ------------------------------------------------------------------
    def create_modified_copy(self, **changes):
        """Return an independent copy with the given parameters replaced (decision 33)."""
        modified = copy.deepcopy(self)  # deep: lists and dicts are not shared
        for name, value in changes.items():
            if not hasattr(modified, name):
                raise AttributeError(f"Config has no parameter named '{name}'")
            setattr(modified, name, value)
        modified.validate()
        return modified

    # ------------------------------------------------------------------
    def validate(self):
        """Raise ValueError if any parameter is inconsistent."""
        self._check_distribution(self.device_type_probabilities, "device_type_probabilities")
        self._check_distribution(self.store_box_size_probabilities, "store_box_size_probabilities")
        self._check_covers(self.device_type_probabilities, DeviceType, "device_type_probabilities")
        self._check_covers(self.complex_repair_probability_by_type, DeviceType,
                           "complex_repair_probability_by_type")
        self._check_covers(self.shipment_units_by_type, DeviceType, "shipment_units_by_type")
        self._check_covers(self.first_failure_probability_by_route, RepairRoute,
                           "first_failure_probability_by_route")
        self._check_covers(self.spare_parts_cost_by_route, RepairRoute, "spare_parts_cost_by_route")

        for name, value in [("urgent_probability", self.urgent_probability),
                            ("second_failure_probability", self.second_failure_probability)]:
            self._check_probability(value, name)
        for value in self.complex_repair_probability_by_type.values():
            self._check_probability(value, "complex_repair_probability_by_type")
        for value in self.first_failure_probability_by_route.values():
            self._check_probability(value, "first_failure_probability_by_route")

        # a distribution can sum to 1 and still hold a negative entry (1.5, -0.25, -0.25)
        for name in ("device_type_probabilities", "store_box_size_probabilities"):
            for value in getattr(self, name).values():
                self._check_probability(value, name)
        if any(size < 1 or int(size) != size for size in self.store_box_size_probabilities):
            raise ValueError("store_box_size_probabilities: box sizes must be positive integers")

        self._check_positive_parameters()
        self._check_ranges()
        self._check_workers()
        self._check_arrival_segments()
        self._check_times(self.store_box_times, "store_box_times", self.last_arrival_minute)
        self._check_times(self.shipment_departure_times, "shipment_departure_times",
                          self.day_end_minutes)

        if self.quality_queue_limit < 1:
            raise ValueError("quality_queue_limit must be at least 1")
        if self.short_repair_duration_factor <= 0 or self.repeat_repair_duration_factor <= 0:
            raise ValueError("duration factors must be positive")
        if self.shipment_capacity_units < max(self.shipment_units_by_type.values()):
            raise ValueError("shipment capacity is smaller than the largest device")

    # ---------- validation helpers ----------
    @staticmethod
    def _check_probability(value, name):
        if not 0 <= value <= 1:
            raise ValueError(f"{name}: probability {value} is outside [0, 1]")

    @staticmethod
    def _check_distribution(probabilities, name):
        if not math.isclose(sum(probabilities.values()), 1.0, abs_tol=1e-9):
            raise ValueError(f"{name}: probabilities sum to {sum(probabilities.values())}, not 1")

    @staticmethod
    def _check_covers(mapping, enum_class, name):
        if set(mapping) != set(enum_class):
            raise ValueError(f"{name}: keys must be exactly the members of {enum_class.__name__}")

    def _check_positive_parameters(self):
        must_be_positive = [
            "diagnosis_rate", "complex_repair_mean", "complex_repair_std",
            "packing_mean", "packing_std", "intake_patience_regular",
            "intake_patience_urgent", "pickup_patience_minutes",
            "pickup_return_delay_minutes", "repairs_before_break",
            "delivery_commitment_regular", "delivery_commitment_urgent",
            "delivery_commitment_store",
        ]
        for name in must_be_positive:
            if getattr(self, name) <= 0:
                raise ValueError(f"{name} must be positive")
        must_not_be_negative = [
            "break_duration_minutes", "package_cost_per_day", "fixed_cost_per_day",
            "repair_cost_per_minute", "packing_cost", "penalty_abandoned_at_intake",
            "penalty_failed", "penalty_not_completed", "penalty_late",
            "revenue_regular", "revenue_urgent", "revenue_store",
        ]
        for name in must_not_be_negative:
            if getattr(self, name) < 0:
                raise ValueError(f"{name} must not be negative")

    def _check_ranges(self):
        for name in ("intake_duration_range", "pickup_arrival_delay_range",
                     "pickup_service_duration_range"):
            low, high = getattr(self, name)
            if not 0 <= low < high:
                raise ValueError(f"{name} must satisfy 0 <= low < high, got ({low}, {high})")

    def _check_workers(self):
        if set(self.workers_per_station) != set(STATION_NAMES):
            raise ValueError(f"workers_per_station: keys must be exactly {STATION_NAMES}")
        if any(count < 1 for count in self.workers_per_station.values()):
            raise ValueError("workers_per_station: every station needs at least one worker")

    def _check_arrival_segments(self):
        expected_start = 0
        for start, end, mean in self.private_arrival_segments:
            if start != expected_start or end <= start or mean <= 0:
                raise ValueError("private_arrival_segments must be contiguous from 0, "
                                 "with positive means")
            expected_start = end
        if expected_start != self.last_arrival_minute:
            raise ValueError("private_arrival_segments must end at last_arrival_minute")

    @staticmethod
    def _check_times(times, name, latest):
        if list(times) != sorted(times) or len(set(times)) != len(times):
            raise ValueError(f"{name} must be strictly increasing")
        if times and (times[0] < 0 or times[-1] > latest):
            raise ValueError(f"{name} must lie within [0, {latest}]")
