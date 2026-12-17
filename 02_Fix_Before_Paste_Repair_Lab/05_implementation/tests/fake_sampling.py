"""FakeSampling for the T7 test scenarios (test code, not part of the submission).

It is a SamplingAlgorithms whose random choices are replaced by fixed values, so the
expected result of a scenario can be computed by hand. Because it inherits from the
real class, the station layer (service_duration_sampler_for, the 0.6 repeat factor and
the 0.8 fast-mode factor) is the REAL code, and only the base values are fixed:

    I intake, D diagnosis, R short repair base, C complex repair base, Q quality check.

Two scenario inputs of T7_test_scenarios.md are given by order of calls, because the
real samplers do not receive the device:
    urgent_calls  {k: True}  the k-th call (1-based) of sample_event_happens is True
    routes        {k: route} the k-th call (1-based) of sample_repair_route returns route
Intake duration can also depend on the device (intake_by_serial).
"""
from enums import DeviceType, RepairRoute
from sampling_algorithms import SamplingAlgorithms


class FakeSampling(SamplingAlgorithms):
    FROZEN = 1000.0  # a station that must never finish before minute 480

    def __init__(self, config, arrival_times=(), box_size=3, intake=1.0, diagnosis=1.0,
                 short_repair=10.0, complex_repair=20.0, quality=FROZEN, packing=FROZEN,
                 pickup_arrival_delay=FROZEN, pickup_service=FROZEN,
                 intake_by_serial=None, urgent_calls=None, routes=None):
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
        self.event_happens_calls = 0
        self.route_calls = 0

    # ---- system layer ----
    def sample_next_private_arrival_time(self, current_time):
        return self.arrival_times.pop(0) if self.arrival_times else None

    def sample_device_type(self):
        return DeviceType.SPEAKER

    def sample_event_happens(self, probability):
        self.event_happens_calls += 1
        return self.urgent_calls.get(self.event_happens_calls, False)

    def sample_store_box_size(self):
        return self.box_size

    def sample_repair_route(self, device_type):
        self.route_calls += 1
        return self.routes.get(self.route_calls, RepairRoute.SHORT)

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
