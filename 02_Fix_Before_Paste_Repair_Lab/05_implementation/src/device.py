from enums import DeviceSource, FinalStatus


class Device:
    """
    A device is the entity that flows through the lab (T4 decision 21).

    It holds facts about itself only. It does not know the Simulation and
    never schedules events. Private and store devices behave the same, so
    there are no subclasses: the difference is data (source, customer).

    The serial number is assigned by Simulation.register_new_device (S2),
    not by the constructor.
    """

    def __init__(self, source, device_type, arrival_time, is_urgent, customer):
        # identity
        self.serial_number = None
        self.source = source
        self.device_type = device_type
        self.arrival_time = arrival_time
        self.is_urgent = is_urgent
        self.customer = customer  # None for a store device

        # repair route and quality history
        self.repair_route = None  # set at the end of diagnosis
        self.failed_inspections_count = 0  # 0, 1 or 2

        # times and billing
        self.repair_end_time = None  # release order of blocked technicians
        self.packing_end_time = None  # shipment loading order
        self.billable_repair_minutes = 0  # up to 480, no blocking, no breaks
        self.blocked_minutes = 0
        self.started_service_station_names = set()

        # outcome
        self.final_status = None  # FinalStatus, empty until classification

    # ---- derived facts (methods, not fields, so they cannot go stale) ----

    def delivery_deadline(self, config):
        """Arrival time plus the delivery commitment of this device."""
        return self.arrival_time + self._delivery_commitment(config)

    def is_late(self, delivery_time, config):
        """True only if delivery is strictly after the deadline."""
        return delivery_time > self.delivery_deadline(config)

    def revenue(self, config):
        """Revenue of a delivered device (also when it is late)."""
        if self.source == DeviceSource.STORE:
            return config.revenue_store
        if self.is_urgent:
            return config.revenue_urgent
        return config.revenue_regular

    def _delivery_commitment(self, config):
        if self.source == DeviceSource.STORE:
            return config.delivery_commitment_store
        if self.is_urgent:
            return config.delivery_commitment_urgent
        return config.delivery_commitment_regular

    def __repr__(self):
        return (f"Device(#{self.serial_number}, {self.source.value}, "
                f"{self.device_type.value}, arrived={self.arrival_time:.2f}, "
                f"urgent={self.is_urgent})")
