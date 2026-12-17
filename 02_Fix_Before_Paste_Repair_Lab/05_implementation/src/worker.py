class Worker:
    """One employee of a station: clerk, diagnostician, inspector, packer (decisions 18, 31, 32).

    A worker holds at most one device. The worker is free when it holds none.
    total_busy_minutes accumulates the time the worker held a device, for the
    utilization of the station. Technicians extend this class (Technician).
    """

    def __init__(self, worker_number):
        self.worker_number = worker_number        # "the worker with the lowest number" (PDF p.5)
        self.current_device = None                # the device in service, None when free
        self.service_start_time = None            # when the current service started
        self.total_busy_minutes = 0.0             # sum of all service times so far

    def is_free(self):
        """A worker is free when it holds no device (Technician adds: not on a break)."""
        return self.current_device is None

    def start_serving(self, device, start_time):
        """Take a device into service.

        The station calls this only for a free worker (find_lowest_numbered_free_worker),
        so a busy worker here means a bug in the calling code: we raise an error,
        as in WaitingQueue.take_next_device.
        """
        if not self.is_free():
            raise ValueError(f"worker {self.worker_number} is not free")
        self.current_device = device
        self.service_start_time = start_time

    def finish_serving(self, finish_time):
        """The device leaves the worker: add the service time and become free.

        For a Technician the time includes any blocked time, because the device
        stays at the technician until it leaves (assumption 24).
        """
        if self.current_device is None:
            raise ValueError(f"worker {self.worker_number} has no device to finish")
        self.total_busy_minutes += finish_time - self.service_start_time
        self.current_device = None
        self.service_start_time = None

    def take_break_if_needed(self, station, simulation):
        """Only technicians take breaks (PDF p.4). A regular worker does nothing."""
        pass


class Technician(Worker):
    """A worker of the short or the complex repair station (decision 18).

    A technician is a special kind of worker (like Shuttle(Rocket) in the tutorial):
    it counts finished repairs and takes a 10-minute break after every 6 (PDF p.4).
    It can also be blocked: the repair is finished, but the device stays at the
    technician because the quality queue is full.
    """

    def __init__(self, worker_number, repairs_before_break):
        super().__init__(worker_number)
        self.repairs_before_break = repairs_before_break   # 6, from Config
        self.repairs_since_last_break = 0     # finished repairs, a repeat repair counts too
        self.is_on_break = False

    def is_free(self):
        """Free = holds no device (Worker rule) AND is not on a break."""
        return super().is_free() and not self.is_on_break

    def start_serving(self, device, start_time):
        """Start a repair. A new repair (also a repeat repair) has not ended yet,
        so repair_end_time is cleared; otherwise is_blocked() could be wrong (decision 31.4).
        """
        super().start_serving(device, start_time)
        device.repair_end_time = None

    def is_blocked(self):
        """Holds a device whose repair has already ended (the quality queue was full)."""
        return self.current_device is not None and self.current_device.repair_end_time is not None

    def needs_break(self):
        return self.repairs_since_last_break >= self.repairs_before_break

    def start_break(self):
        """A break starts only after the device left the desk (PDF p.4, R-604)."""
        if self.current_device is not None:
            raise ValueError(f"technician {self.worker_number} still holds a device")
        self.is_on_break = True

    def end_break(self):
        """The repair counter is reset at the END of the break (PDF p.4, R-603)."""
        if not self.is_on_break:
            raise ValueError(f"technician {self.worker_number} is not on a break")
        self.is_on_break = False
        self.repairs_since_last_break = 0

    def take_break_if_needed(self, station, simulation):
        """Called by Station.release_worker right after the device left the technician.

        After every repairs_before_break repairs the technician takes a break, unless
        the day is over (no new work from minute 480). The break-end event class is
        taken from the simulation, like the service-end classes of the stations.
        """
        if self.needs_break() and simulation.can_start_work_now():
            break_end_class = simulation.get_event_class("technician_break_end")
            self.start_break()
            break_end_time = simulation.current_time + simulation.config.break_duration_minutes
            simulation.schedule_event(break_end_class(break_end_time, station, self))
