class WaitingQueue:
    """FIFO waiting line of devices at one station (decisions 19, 32).

    Besides the order of the devices, the queue accumulates the area under its
    length curve over time, so the time-average queue length can be computed:
        average length = (1 / T) * integral of L(t) dt
    The length is a step function, so the integral is a sum of rectangles:
        area += L_before * (t_now - t_last)
    The area must be updated BEFORE every change of length, because L_before
    is the height of the step that has just ended.
    """

    def __init__(self, max_waiting_devices=None):
        self.waiting_devices = []                 # devices in arrival order (index 0 = first)
        self.max_waiting_devices = max_waiting_devices   # None = no limit
        self.queue_length_time_area = 0.0         # integral of the queue length over time
        self.last_length_change_time = 0.0        # time of the last area update

    def update_length_area(self, current_time):
        """Add the rectangle of the step that ends now, and move the step start to now."""
        elapsed_time = current_time - self.last_length_change_time
        self.queue_length_time_area += len(self.waiting_devices) * elapsed_time
        self.last_length_change_time = current_time

    def add_device(self, device, current_time):
        """Put the device at the end of the line (FIFO)."""
        self.update_length_area(current_time)     # close the old step first
        self.waiting_devices.append(device)

    def take_next_device(self, current_time):
        """Remove and return the first device in line.

        The station always checks is_empty() before calling this method, so an
        empty queue here means a bug in the calling code. We raise an error so
        the bug shows at once (a deliberate choice beyond the tutorial style).
        """
        if self.is_empty():
            raise ValueError("take_next_device was called on an empty queue")
        self.update_length_area(current_time)
        return self.waiting_devices.pop(0)

    def remove_device(self, device, current_time):
        """Remove a device from any place in the line (patience expiry, shipment loading).

        Returns True if the device was waiting and is now removed, False otherwise.
        When the device is not in the line (for example, its service already started
        and this is a stale patience event), nothing changes, not even the area.
        """
        if device not in self.waiting_devices:
            return False
        self.update_length_area(current_time)
        self.waiting_devices.remove(device)
        return True

    def is_full(self):
        """True only when there is a limit and it has been reached."""
        if self.max_waiting_devices is None:
            return False
        return len(self.waiting_devices) >= self.max_waiting_devices

    def is_empty(self):
        return len(self.waiting_devices) == 0

    def waiting_count(self):
        return len(self.waiting_devices)

    def average_queue_length(self, total_time):
        """Time-average queue length over [0, total_time].

        The caller (Statistics.close_day, decision 33) must first call
        update_length_area(total_time) so that the last step is included.
        """
        return self.queue_length_time_area / total_time
