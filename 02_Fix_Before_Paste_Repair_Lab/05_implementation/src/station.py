class Station:
    """One work station: workers + a shared FIFO waiting queue (decisions 16, 17, 31).

    All stations behave the same way, so there is one class and no subclass per
    station. What differs between stations is data, received in the constructor:
    the name, the workers, the queue (with or without a limit), the class of the
    service-end event, and the function that samples the service duration.
    """

    def __init__(self, station_name, workers, waiting_queue,
                 service_end_event_class, sample_service_duration):
        self.station_name = station_name                  # e.g. "intake", "short_repair"
        self.workers = list(workers)                      # own copy of the caller's list
        self.waiting_queue = waiting_queue                # WaitingQueue (limit 6 at quality check)
        self.service_end_event_class = service_end_event_class   # e.g. IntakeEndEvent
        self.sample_service_duration = sample_service_duration   # function: device -> minutes

    def find_lowest_numbered_free_worker(self):
        """The free worker with the lowest number, or None if no worker is free.

        PDF p.5: "if several workers are free at the same station, choose the worker
        with the lowest number". is_free() is polymorphic: a Technician on a break
        or blocked is not free, with no type check here.
        """
        free_workers = [worker for worker in self.workers if worker.is_free()]
        if not free_workers:
            return None
        return min(free_workers, key=lambda worker: worker.worker_number)

    # The three methods below need Simulation and the event classes (T6).
    # Their planned bodies are in T7_event_pseudocode.md, section 1.

    def admit_device(self, device, simulation):
        """Add the device to the end of the queue, then try to start service (decision 31.6)."""
        raise NotImplementedError("admit_device waits for T6 (Simulation)")

    def start_next_service(self, simulation):
        """While now < 480, the queue is not empty and a worker is free: start a service
        and schedule its service-end event (decision 17)."""
        raise NotImplementedError("start_next_service waits for T6 (Simulation, events)")

    def release_worker(self, worker, simulation):
        """finish_serving, then take_break_if_needed, then start_next_service (decision 31.5)."""
        raise NotImplementedError("release_worker waits for T6 (Simulation, events)")
