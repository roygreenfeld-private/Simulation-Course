class Event:
    """Base class for every event type in the repair-lab simulation.

    Each subclass is one node of the event graph (T5) and implements
    process_event according to its handling diagram.
    Note: named process_event (not handle as in the sample project), decision 9.
    """

    same_time_priority = None  # overridden by every subclass (decision 28)

    def __init__(self, event_time):
        self.event_time = event_time
        self.creation_order = None  # assigned by Simulation.schedule_event

    def process_event(self, simulation):
        """Update state, update statistics and schedule future events."""
        raise NotImplementedError(
            f"{type(self).__name__} must implement process_event"
        )

    def _sort_key(self):
        return (self.event_time, self.same_time_priority, self.creation_order)

    def __lt__(self, other):
        return self._sort_key() < other._sort_key()

    def describe_subject(self):
        """Text naming the station, worker and device of this event ('' if none).

        Used only by __repr__ (the trace). Events that carry a station, a worker
        (or technician) or a device attribute are described without any change
        in the subclass; the device of a service end is the one on the worker.
        """
        station = getattr(self, "station", None)
        worker = getattr(self, "worker", None)
        if worker is None:
            worker = getattr(self, "technician", None)
        device = getattr(self, "device", None)
        if device is None and worker is not None:
            device = worker.current_device
        parts = []
        if station is not None:
            parts.append(f"station={station.station_name}")
        if worker is not None:
            parts.append(f"worker={worker.worker_number}")
        if device is not None:
            parts.append(f"device={device.serial_number}")
        return ", ".join(parts)

    def __repr__(self):
        text = (f"{type(self).__name__}(time={self.event_time:.2f}, "
                f"priority={self.same_time_priority}, order={self.creation_order}")
        subject = self.describe_subject()
        if subject:
            text += ", " + subject
        return text + ")"


class ServiceEndEvent(Event):
    """Shared template for the six service-end events (decision 29).

    Fixed steps: take the device from the worker, hand it over (subclass),
    release the worker if the device left, then run an optional hook.
    The device is read from worker.current_device (single source of truth).
    """

    same_time_priority = 0  # service ends are handled first (decision 28)

    def __init__(self, event_time, station, worker):
        super().__init__(event_time)
        self.station = station
        self.worker = worker

    def process_event(self, simulation):
        device = self.worker.current_device
        if device is None:
            raise RuntimeError(
                f"{type(self).__name__}: worker {self.worker} holds no device"
            )
        device_left_worker = self.hand_over_device(simulation, device)
        if not isinstance(device_left_worker, bool):
            raise TypeError(
                f"{type(self).__name__}.hand_over_device must return True or False"
            )
        if device_left_worker:
            self.station.release_worker(self.worker, simulation)
        self.after_service_end(simulation)

    def hand_over_device(self, simulation, device):
        """Move the device on. Return True if it left the worker, False if blocked."""
        raise NotImplementedError(
            f"{type(self).__name__} must implement hand_over_device"
        )

    def after_service_end(self, simulation):
        """Hook for extra steps after the release (used by QualityCheckEndEvent)."""
        pass
