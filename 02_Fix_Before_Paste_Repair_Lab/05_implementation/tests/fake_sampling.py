"""FakeSampling for the T7 test scenarios (test code, not part of the submission).

It is a SamplingAlgorithms whose random choices are replaced by fixed values, so the
expected result of a scenario can be computed by hand. Because it inherits from the
real class, the station layer (service_duration_sampler_for, the 0.6 repeat factor and
the 0.8 fast-mode factor) is the REAL code, and only the base values are fixed:

    I intake, D diagnosis, R short repair base, C complex repair base, Q quality check.

Scenario inputs of T7_test_scenarios.md and T8_test_scenarios.md that are given by order
of calls, because the real samplers do not receive the device:
    urgent_calls          {k: True}    the k-th call of sample_event_happens is True
    routes                {k: route}   the k-th call of sample_repair_route returns route
    device_types_by_serial {k: type}   the k-th call of sample_device_type returns type
                                       (every device draws its type exactly once, so k = serial)
    inspection_failures   [True, ...]  the n-th inspection of the run fails if the n-th entry is
                                       True (no entry left = the inspection passes)
Durations that depend on the device: intake_by_serial, packing_by_serial, quality_by_serial.
inspection_calls records every (inspection_number, route) asked, for assertions.
"""
from enums import DeviceType, RepairRoute
from sampling_algorithms import SamplingAlgorithms


class FakeSampling(SamplingAlgorithms):
    FROZEN = 1000.0  # a station that must never finish before minute 480

    def __init__(self, config, arrival_times=(), box_size=3, intake=1.0, diagnosis=1.0,
                 short_repair=10.0, complex_repair=20.0, quality=FROZEN, packing=FROZEN,
                 pickup_arrival_delay=FROZEN, pickup_service=FROZEN,
                 intake_by_serial=None, urgent_calls=None, routes=None,
                 inspection_failures=(), device_types_by_serial=None,
                 packing_by_serial=None, quality_by_serial=None):
        super().__init__(config, random_source=None)  # no random number is ever drawn
        self.arrival_times = list(arrival_times)
        self.box_size = box_size
        self.intake = intake
        self.diagnosis = diagnosis
        self.short_repair = short_repair
        self.complex_repair = complex_repair
        self.quality = quality
        self.packing = packing
        self.pickup_arrival_delay = pickup_arrival_delay
        self.pickup_service = pickup_service
        self.intake_by_serial = dict(intake_by_serial or {})
        self.urgent_calls = dict(urgent_calls or {})
        self.routes = dict(routes or {})
        self.inspection_failures = list(inspection_failures)
        self.device_types_by_serial = dict(device_types_by_serial or {})
        self.packing_by_serial = dict(packing_by_serial or {})
        self.quality_by_serial = dict(quality_by_serial or {})
        self.event_happens_calls = 0
        self.route_calls = 0
        self.device_type_calls = 0
        self.inspection_calls = []   # (inspection_number, route) in the order asked

    # ---- system layer ----
    def sample_next_private_arrival_time(self, current_time):
        return self.arrival_times.pop(0) if self.arrival_times else None

    def sample_device_type(self):
        self.device_type_calls += 1
        return self.device_types_by_serial.get(self.device_type_calls, DeviceType.SPEAKER)

    def sample_event_happens(self, probability):
        self.event_happens_calls += 1
        return self.urgent_calls.get(self.event_happens_calls, False)

    def sample_store_box_size(self):
        return self.box_size

    def sample_repair_route(self, device_type):
        self.route_calls += 1
        return self.routes.get(self.route_calls, RepairRoute.SHORT)

    def sample_inspection_failure(self, inspection_number, route):
        if inspection_number not in (1, 2):
            raise ValueError(f"inspection_number must be 1 or 2, got {inspection_number}")
        self.inspection_calls.append((inspection_number, route))
        index = len(self.inspection_calls) - 1
        return self.inspection_failures[index] if index < len(self.inspection_failures) else False

    # ---- base durations (the station layer multiplies them) ----
    def sample_diagnosis_duration(self):
        return self.diagnosis

    def sample_short_repair_duration(self):
        return self.short_repair

    def sample_complex_repair_duration(self):
        return self.complex_repair

    def sample_quality_inspection_duration(self):
        return self.quality

    def sample_packing_duration(self):
        return self.packing

    def sample_pickup_arrival_delay(self):
        return self.pickup_arrival_delay

    def sample_pickup_service_duration(self):
        return self.pickup_service

    # ---- intake can depend on the device ----
    def sample_service_duration_at_intake(self, device):
        return self.intake_by_serial.get(device.serial_number, self.intake)

    # ---- quality and packing can depend on the device ----
    def sample_service_duration_at_quality_check(self, device):
        return self.quality_by_serial.get(device.serial_number, self.quality)

    def sample_service_duration_at_packing(self, device):
        return self.packing_by_serial.get(device.serial_number, self.packing)
