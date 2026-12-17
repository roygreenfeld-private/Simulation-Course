import heapq
import math
import random

from config import STATION_NAMES
from enums import RepairRoute
from event import Event
from sampling_algorithms import SamplingAlgorithms
from station import Station
from waiting_queue import WaitingQueue
from worker import Technician, Worker

REPAIR_STATION_NAMES = ("short_repair", "complex_repair")
INITIAL_EVENT_NAMES = ("private_arrival", "store_box_arrival", "shipment_departure")


class Simulation:
    """
    One replication of the lab: a single terminating day, minutes 0..480.

    The engine owns the clock and the future event list (FEL), a min-heap
    ordered by (event_time, same_time_priority, creation_order). It does not
    know what the events do: it pops the next one and calls process_event
    (polymorphism, T4 decisions 28-29).

    Part 3 of T6: clock, FEL, schedule_event, main loop and the helper
    methods of the T7 contract. Part 4: prepare_day = build_stations +
    schedule_initial_events.

    event_classes maps names to event classes, so the engine does not import
    the T7/T8 modules: the seven station names -> the service-end class of
    that station, "private_arrival", "store_box_arrival" and
    "shipment_departure" -> the three initial event classes, and
    "technician_break_end" -> the class scheduled when a technician starts a break.
    """

    def __init__(self, config, seed, sampling_algorithms=None, event_classes=None,
                 trace=False, check_each_event=False):
        self.config = config
        self.seed = seed
        self.random_source = random.Random(seed)
        if sampling_algorithms is None:
            sampling_algorithms = SamplingAlgorithms(config, self.random_source)
        self.sampling_algorithms = sampling_algorithms
        self.event_classes = event_classes if event_classes is not None else {}

        self.current_time = 0.0
        self.future_event_list = []
        self.next_creation_order = 0

        self.stations_by_name = {}  # filled by build_stations (part 4)
        self.all_devices = []
        self.next_device_serial_number = 1
        self.shipment = None  # T8
        self.statistics = None  # T9

        self.day_was_run = False

        # debugging aids (part 5): both are off in normal experiments
        self.trace = trace
        self.trace_lines = []
        self.check_each_event = check_each_event

    # ---------------- preparing the day (part 4) ----------------

    def prepare_day(self):
        """Build the seven stations and schedule the events known at 00:00."""
        self.build_stations()
        self.schedule_initial_events()

    def build_stations(self):
        """Create the seven stations from the config (workers numbered from 1)."""
        if self.stations_by_name:
            raise RuntimeError("stations were already built")
        if self.config.prioritize_urgent_in_repair_queues:
            # T4 decision 20: UrgentFirstWaitingQueue is built only if package H is chosen.
            raise NotImplementedError("package H queue is not built yet (T4 decision 20)")
        for station_name in STATION_NAMES:
            self.stations_by_name[station_name] = self._build_station(station_name)

    def _build_station(self, station_name):
        return Station(
            station_name,
            self._build_workers(station_name),
            WaitingQueue(self._queue_limit(station_name)),
            self.get_event_class(station_name),
            self.sampling_algorithms.service_duration_sampler_for(station_name))

    def _build_workers(self, station_name):
        count = self.config.workers_per_station[station_name]
        if station_name in REPAIR_STATION_NAMES:
            return [Technician(number, self.config.repairs_before_break)
                    for number in range(1, count + 1)]
        return [Worker(number) for number in range(1, count + 1)]

    def _queue_limit(self, station_name):
        # Only the quality queue has a limit (PDF p.4); None means no limit.
        if station_name == "quality_check":
            return self.config.quality_queue_limit
        return None

    def schedule_initial_events(self):
        """First private arrival, the 7 store boxes and the shipment departures."""
        first_arrival_time = self.sampling_algorithms.sample_next_private_arrival_time(0)
        if first_arrival_time is not None:
            self.schedule_event(self.get_event_class("private_arrival")(first_arrival_time))
        for box_time in self.config.store_box_times:
            self.schedule_event(self.get_event_class("store_box_arrival")(box_time))
        for departure_time in self.config.shipment_departure_times:
            self.schedule_event(self.get_event_class("shipment_departure")(departure_time))

    def get_event_class(self, name):
        """The event class registered under this name (see event_classes)."""
        if name not in self.event_classes:
            raise ValueError(f"event_classes has no entry for '{name}'")
        return self.event_classes[name]

    # ---------------- future event list ----------------

    def schedule_event(self, event):
        """Validate the event, give it its creation order and push it."""
        self._validate_event_before_scheduling(event)
        event.creation_order = self.next_creation_order
        self.next_creation_order += 1
        heapq.heappush(self.future_event_list, event)

    def _validate_event_before_scheduling(self, event):
        # Tuple comparison stops at the first difference, so a missing
        # priority or order would only show up on a full time tie. Catch
        # every such mistake here, at the moment of scheduling.
        if not isinstance(event, Event):
            raise TypeError(f"schedule_event needs an Event, got {type(event).__name__}")
        if not math.isfinite(event.event_time):
            raise ValueError(f"event time must be finite, got {event.event_time}")
        if event.same_time_priority is None:
            raise ValueError(f"{type(event).__name__} has no same_time_priority")
        if event.event_time < self.current_time:
            raise ValueError(
                f"{type(event).__name__} at {event.event_time} is before "
                f"the clock ({self.current_time})")
        if event.creation_order is not None:
            raise ValueError(f"{event!r} was already scheduled")

    # ---------------- main loop ----------------

    def run_until_day_end(self):
        """Process events up to and including minute 480, then close the day."""
        if self.day_was_run:
            raise RuntimeError("this Simulation already ran its day; create a new one")
        self.day_was_run = True
        day_end = self.config.day_end_minutes

        while self.future_event_list:
            next_event = self.future_event_list[0]  # peek, do not pop yet
            if next_event.event_time > day_end:
                break  # stays in the list, never processed
            heapq.heappop(self.future_event_list)
            self.current_time = next_event.event_time
            if self.trace:
                self.trace_lines.append(f"t={self.current_time:9.3f}  {next_event!r}")
            next_event.process_event(self)
            if self.check_each_event:
                self.check_invariants()

        self.close_day()

    def close_day(self):
        """Single call after the loop (H-13, A-10): no end-of-day event."""
        if self.statistics is not None:
            self.statistics.close_day(self)

    # ---------------- debugging: trace and invariants ----------------

    def print_trace(self, first=None):
        """Print the recorded event trace (only filled when trace=True)."""
        for line in self.trace_lines[:first]:
            print(line)

    def check_invariants(self, after_close=False):
        """Raise AssertionError listing every structural problem found.

        Checks the state, not the logic of events, so it can run after every
        event in a debugging run. A device may legitimately be in no station
        (delivered, abandoned, waiting for a shipment or for its owner), so
        the rule is: in at most one place.
        """
        problems = []
        problems += self._event_list_problems()
        problems += self._device_registry_problems()
        problems += self._station_problems()
        if after_close:
            problems += [f"{d!r} has no final_status after the day closed"
                         for d in self.all_devices if d.final_status is None]
        if problems:
            raise AssertionError("invariants broken:\n" + "\n".join(problems))

    def _event_list_problems(self):
        problems = []
        for event in self.future_event_list:
            if event.creation_order is None:
                problems.append(f"{event!r} is in the FEL without a creation order")
            if event.event_time < self.current_time:
                problems.append(f"{event!r} is in the FEL before the clock {self.current_time}")
        fel = self.future_event_list
        for i in range(1, len(fel)):
            if fel[i] < fel[(i - 1) // 2]:
                problems.append("the FEL violates the heap order")
                break
        return problems

    def _device_registry_problems(self):
        problems = []
        serials = [d.serial_number for d in self.all_devices]
        if serials != list(range(1, len(serials) + 1)):
            problems.append(f"serial numbers are not 1..n in order: {serials}")
        return problems

    def _station_problems(self):
        problems = []
        registered = {id(d) for d in self.all_devices}
        places = {}  # id(device) -> where it was first seen
        for station in self.stations_by_name.values():
            name = station.station_name
            queue = station.waiting_queue
            limit = queue.max_waiting_devices
            if limit is not None and queue.waiting_count() > limit:
                problems.append(f"{name}: {queue.waiting_count()} waiting, limit {limit}")
            held = [(f"{name} queue", d) for d in queue.waiting_devices]
            for worker in station.workers:
                has_device = worker.current_device is not None
                if has_device != (worker.service_start_time is not None):
                    problems.append(f"{name} worker {worker.worker_number}: device and "
                                    f"service_start_time do not match")
                if has_device:
                    held.append((f"{name} worker {worker.worker_number}", worker.current_device))
                if getattr(worker, "is_on_break", False) and has_device:
                    problems.append(f"{name} worker {worker.worker_number} is on a break "
                                    f"and holds a device")
            for place, device in held:
                if id(device) not in registered:
                    problems.append(f"{device!r} at {place} is not in all_devices")
                if id(device) in places:
                    problems.append(f"{device!r} is in two places: {places[id(device)]} and {place}")
                places[id(device)] = place
        return problems

    # ---------------- contract helpers for T7 / T8 ----------------

    def can_start_work_now(self):
        """New work (service or break) may start only before minute 480."""
        return self.current_time < self.config.day_end_minutes

    def register_new_device(self, device):
        """Give the device its serial number (from 1) and keep it."""
        device.serial_number = self.next_device_serial_number
        self.next_device_serial_number += 1
        self.all_devices.append(device)

    def get_repair_station_for(self, device):
        """The repair station that matches the route chosen at diagnosis."""
        if device.repair_route == RepairRoute.SHORT:
            return self.stations_by_name["short_repair"]
        if device.repair_route == RepairRoute.COMPLEX:
            return self.stations_by_name["complex_repair"]
        raise ValueError(f"{device!r} has no repair route yet")
