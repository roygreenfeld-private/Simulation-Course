import heapq
import math
import random

from config import (COMPLEX_REPAIR_STATION_NAME, QUALITY_CHECK_STATION_NAME,
                    REPAIR_STATION_NAMES, SHORT_REPAIR_STATION_NAME, STATION_NAMES)
from enums import DeviceSource, FinalStatus, RepairRoute
from event import Event
from sampling_algorithms import SamplingAlgorithms
from shipment import Shipment
from station import Station
from waiting_queue import WaitingQueue
from worker import Technician, Worker

INITIAL_EVENT_NAMES = ("private_arrival", "store_box_arrival", "shipment_departure")


class Simulation:
    """
    One replication of the lab: a single terminating day, minutes 0..480.

    The engine owns the clock and the future event list (FEL), a min-heap
    ordered by (event_time, same_time_priority, creation_order). It does not
    know what the events do: it pops the next one and calls process_event
    (polymorphism, T4 decisions 28-29).

    Besides the clock, the FEL and the main loop, it builds the lab for one day:
    prepare_day = build_stations + build_shipment + schedule_initial_events.

    event_classes maps names to event classes, so the engine does not import
    the T7/T8 modules: the seven station names -> the service-end class of
    that station, "private_arrival", "store_box_arrival" and
    "shipment_departure" -> the three initial event classes,
    "technician_break_end" -> the class scheduled when a technician starts a break,
    and "pickup_arrival" and "pickup_patience_expiry" -> the two pickup events that
    other events create (T8). event_registry.all_event_classes() builds all 14 keys.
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
        self.shipment = None  # built by build_shipment (T8)
        self.statistics = None  # T9

        self.day_was_run = False

        # debugging aids (part 5): both are off in normal experiments
        self.trace = trace
        self.trace_lines = []
        self.check_each_event = check_each_event
        # The rule "a blocked technician exists only while the quality queue is full" holds
        # only with the real QualityCheckEndEvent. Tests of earlier stations that use a stub
        # quality event set this to False.
        self.check_blocked_technician_rule = True

    # ---------------- preparing the day (part 4) ----------------

    def prepare_day(self):
        """Build the seven stations and the shipment, and schedule the events known at 00:00."""
        self.build_stations()
        self.build_shipment()
        self.schedule_initial_events()

    def build_shipment(self):
        """Create the waiting room and loading rule of the vehicle to the stores (T4 decision 24).

        The shipment is not a station (no worker, no service time), so it is built
        here and not in build_stations.
        """
        if self.shipment is not None:
            raise RuntimeError("the shipment was already built")
        self.shipment = Shipment(self.config)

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
        if station_name == QUALITY_CHECK_STATION_NAME:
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
        """Single call after the loop (H-13, A-10): no end-of-day event.

        A day without statistics is an error (OQ-17): the run would end with devices
        that have no final status, and every number would look valid but be wrong.
        Whoever builds the Simulation sets sim.statistics = Statistics(config).
        """
        if self.statistics is None:
            raise RuntimeError("close_day needs sim.statistics (Statistics(config)); none was set")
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
        the rule is: in at most one place. After the closing (after_close=True) a device
        that was classified NOT_COMPLETED at minute 480 may stay where it was: the closing
        classifies it but does not move it.
        """
        problems = []
        problems += self._event_list_problems()
        problems += self._device_registry_problems()
        problems += self._station_problems(after_close)
        problems += self._quality_blocking_problems()
        problems += self._idle_worker_problems()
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

    def _station_problems(self, after_close=False):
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
                self._register_place(device, place, registered, places, problems)
        problems += self._shipment_problems(registered, places)
        for device in self.all_devices:
            stays_after_close = after_close and device.final_status == FinalStatus.NOT_COMPLETED
            if (device.final_status is not None and id(device) in places
                    and not stays_after_close):
                problems.append(f"classified device {device!r} ({device.final_status.name}) "
                                f"is still in {places[id(device)]}")
        return problems

    @staticmethod
    def _register_place(device, place, registered, places, problems):
        if id(device) not in registered:
            problems.append(f"{device!r} at {place} is not in all_devices")
        if id(device) in places:
            problems.append(f"{device!r} is in two places: {places[id(device)]} and {place}")
        places[id(device)] = place

    def _shipment_problems(self, registered, places):
        """Only packed store devices that were not classified may wait for the vehicle."""
        problems = []
        if self.shipment is None:
            return problems
        for device in self.shipment.waiting_queue.waiting_devices:
            self._register_place(device, "the shipment queue", registered, places, problems)
            if device.source != DeviceSource.STORE:
                problems.append(f"{device!r} waits for a shipment but is not a store device")
            if device.packing_end_time is None:
                problems.append(f"{device!r} waits for a shipment but was not packed")
        return problems

    def _quality_blocking_problems(self):
        """A technician can be blocked only while the quality queue is full.

        Blocking starts only when the queue is full, and the queue shrinks only when the
        inspector starts the next inspection, which releases the blocked technicians
        (QualityCheckEndEvent) until it is full again. So after every event, a blocked
        technician and a queue that is not full never occur together.
        """
        quality_station = self.stations_by_name.get(QUALITY_CHECK_STATION_NAME)
        if quality_station is None or quality_station.waiting_queue.is_full():
            return []
        if not self.check_blocked_technician_rule:
            return []
        problems = []
        for station_name in REPAIR_STATION_NAMES:
            station = self.stations_by_name.get(station_name)
            for technician in (station.workers if station else []):
                if technician.is_blocked():
                    problems.append(f"{station_name} technician {technician.worker_number} is "
                                    f"blocked while the quality queue is not full")
        return problems

    def _idle_worker_problems(self):
        """Before minute 480 a station with a waiting device never has a free worker.

        Every event that frees a worker or adds a device calls start_next_service, so a
        free worker next to a non-empty queue means that a call was forgotten.
        """
        problems = []
        if not self.can_start_work_now():
            return problems
        for station in self.stations_by_name.values():
            if (not station.waiting_queue.is_empty()
                    and station.find_lowest_numbered_free_worker() is not None):
                problems.append(f"{station.station_name} has a free worker and a waiting device")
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
            return self.stations_by_name[SHORT_REPAIR_STATION_NAME]
        if device.repair_route == RepairRoute.COMPLEX:
            return self.stations_by_name[COMPLEX_REPAIR_STATION_NAME]
        raise ValueError(f"{device!r} has no repair route yet")
