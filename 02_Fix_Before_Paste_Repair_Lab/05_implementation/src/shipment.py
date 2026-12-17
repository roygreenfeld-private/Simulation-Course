from enums import DeviceSource
from waiting_queue import WaitingQueue


class Shipment:
    """Packed store devices waiting for the next vehicle (T4 decision 24, PDF p.5).

    Not a station: no worker and no service time. The vehicle leaves at fixed
    times (Config.shipment_departure_times) and takes devices by units of space,
    not by number of devices. Loading takes zero time.

    Has-a WaitingQueue (no limit) instead of its own list, so the rules of adding,
    removing and the queue-length area are written once (decision 19).
    The attribute is named waiting_queue, like in Station, so that the code does not
    read shipment.waiting_devices.waiting_devices (a small rename of decision 24).

    The class only knows WHO is loaded. The final status (delivered or late) and
    the revenue are set by ShipmentDepartureEvent, which knows the time.
    """

    def __init__(self, config):
        self.waiting_queue = WaitingQueue()                   # no limit on waiting devices
        self.capacity_units = config.shipment_capacity_units  # 8
        self.units_by_device_type = dict(config.shipment_units_by_type)  # speaker 1, projector 2, camera 1

    def add_packed_device(self, device, current_time):
        """A store device finished packing: it waits for the next vehicle."""
        if device.source != DeviceSource.STORE:
            raise ValueError(f"{device!r} is a private device; only store devices are shipped")
        if device.packing_end_time is None:
            raise ValueError(f"{device!r} has no packing_end_time yet")
        self.waiting_queue.add_device(device, current_time)

    def load_next_shipment(self, current_time):
        """Load the vehicle and return the loaded devices (may be an empty list).

        PDF p.5: load by the order in which packing ended; a device that does not
        fit is SKIPPED and keeps its place for the next departure, and the search
        continues with the following devices. The order is (packing_end_time,
        serial number): with one packer ties cannot happen, but the PDF states the
        rule, so it is enforced here and not left to the order of insertion.
        """
        remaining_units = self.capacity_units
        loaded_devices = []
        candidates = sorted(self.waiting_queue.waiting_devices,
                            key=lambda device: (device.packing_end_time, device.serial_number))
        for device in candidates:
            if remaining_units == 0:
                break                                          # nothing more can fit
            units = self.units_by_device_type[device.device_type]
            if units <= remaining_units:
                self.waiting_queue.remove_device(device, current_time)   # area updated inside
                loaded_devices.append(device)
                remaining_units -= units
            # else: skipped, it stays in the waiting queue at its place
        return loaded_devices
