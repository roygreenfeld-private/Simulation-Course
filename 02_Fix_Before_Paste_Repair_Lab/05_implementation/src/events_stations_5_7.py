"""Events of stations 5-7: quality check, packing, pickup, and the shipment departure (T8).

Every class is one node of the event graph (T5_1). The code follows
T8_event_pseudocode.md and, for QualityCheckEndEvent and ShipmentDepartureEvent,
the handling diagrams T5_3 and T5_4 shape by shape.

Same-minute priorities (T4 decision 28, PDF p.5):
    0 service ends (quality, packing, pickup service), 1 return or arrival at pickup,
    3 pickup patience expiry, 4 shipment departure.
So a packing that ends exactly at a departure time is loaded (0 before 4), and a
customer who can start service exactly when the patience ends stays (0 before 3).
"""

from config import REPAIR_STATION_NAMES
from enums import DeviceSource, FinalStatus
from event import Event, ServiceEndEvent

QUALITY_STATION_NAME = "quality_check"


def classify_as_delivered(simulation, device):
    """Final status of a device that reaches its owner NOW: delivered, or delivered late.

    The device is classified exactly once (PDF p.6). A second call is a bug, so it raises.
    Late means strictly after the commitment (A-12, Device.is_late).
    """
    if device.final_status is not None:
        raise RuntimeError(f"{device!r} was already classified as {device.final_status.name}")
    if device.is_late(simulation.current_time, simulation.config):
        device.final_status = FinalStatus.DELIVERED_LATE
    else:
        device.final_status = FinalStatus.DELIVERED


# ======================================================================
# Station 5: quality check (diagram T5_3)
# ======================================================================

class QualityCheckEndEvent(ServiceEndEvent):
    """The inspector finished a device. Three outcomes, then the blocked technicians.

    hand_over_device (T5_3, upper part): the device passes, or fails once (back to the
    END of the queue of its own repair route), or fails twice (recycled, no resource).
    after_service_end (T5_3, lower part): the inspector has just started the next
    inspection, so a place may be free in the queue. Blocked technicians are then
    released one at a time, in the order of the end of their repair.
    """

    # Read by Simulation.check_invariants: the rule "a blocked technician exists only
    # while the quality queue is full" holds only if this release logic is in use.
    releases_blocked_technicians = True

    def hand_over_device(self, simulation, device):
        inspection_number = self._inspection_number_of(device)
        failed = simulation.sampling_algorithms.sample_inspection_failure(
            inspection_number, device.repair_route)
        if not failed:
            simulation.stations_by_name["packing"].admit_device(device, simulation)
            return True
        # The counter goes up BEFORE the device joins the repair queue: a free technician
        # starts it inside admit_device, and the 0.6 factor depends on this counter.
        device.failed_inspections_count += 1
        if device.failed_inspections_count == 1:
            simulation.get_repair_station_for(device).admit_device(device, simulation)
        else:
            device.final_status = FinalStatus.FAILED     # second failure: recycled at once
        return True

    @staticmethod
    def _inspection_number_of(device):
        """1 for the first inspection, 2 for the one after the repeat repair."""
        if device.failed_inspections_count not in (0, 1):
            raise ValueError(f"{device!r} cannot be inspected again: "
                             f"{device.failed_inspections_count} failed inspections")
        return device.failed_inspections_count + 1

    def after_service_end(self, simulation):
        quality_station = simulation.stations_by_name[QUALITY_STATION_NAME]
        while not quality_station.waiting_queue.is_full():
            blocked = self._blocked_technician_to_release(simulation)
            if blocked is None:
                break
            technician, repair_station = blocked
            device = technician.current_device
            device.blocked_minutes += simulation.current_time - device.repair_end_time
            quality_station.admit_device(device, simulation)          # may start at once
            repair_station.release_worker(technician, simulation)     # break or next repair

    @staticmethod
    def _blocked_technician_to_release(simulation):
        """The blocked technician whose repair ended first, over BOTH repair stations.

        Ties in the end of the repair go to the lower serial number of the DEVICE
        (PDF p.4). Returns (technician, station) or None if nobody is blocked.
        """
        best = None
        for station_name in REPAIR_STATION_NAMES:
            station = simulation.stations_by_name[station_name]
            for technician in station.workers:
                if technician.is_blocked():
                    device = technician.current_device
                    key = (device.repair_end_time, device.serial_number)
                    if best is None or key < best[0]:
                        best = (key, technician, station)
        if best is None:
            return None
        return best[1], best[2]


# ======================================================================
# Station 6: packing
# ======================================================================

class PackingEndEvent(ServiceEndEvent):
    """Packing ended (PDF p.5). A private customer is told to come; a store device
    waits for the next vehicle."""

    def hand_over_device(self, simulation, device):
        now = simulation.current_time
        device.packing_end_time = now
        if device.source == DeviceSource.PRIVATE:
            delay = simulation.sampling_algorithms.sample_pickup_arrival_delay()   # U(10, 25)
            arrival_class = simulation.get_event_class("pickup_arrival")
            simulation.schedule_event(arrival_class(now + delay, device))
        else:
            self._shipment_of(simulation).add_packed_device(device, now)
        return True

    @staticmethod
    def _shipment_of(simulation):
        if simulation.shipment is None:
            raise RuntimeError("the simulation has no shipment: call prepare_day first")
        return simulation.shipment


# ======================================================================
# Station 7: pickup by private customers
# ======================================================================

class PickupArrivalEvent(Event):
    """The customer arrives to pick up the device: the first time (after the message)
    or a return after leaving (T4 decision 15). Every arrival is a NEW visit."""

    same_time_priority = 1

    def __init__(self, event_time, device):
        super().__init__(event_time)
        self.device = device

    def process_event(self, simulation):
        device = self.device
        if device.final_status is not None:
            raise RuntimeError(f"{device!r} is already {device.final_status.name} "
                               f"but its customer arrives to pick it up")
        now = simulation.current_time
        visit_token = device.customer.start_new_pickup_visit()   # old expiries lose their meaning
        expiry_class = simulation.get_event_class("pickup_patience_expiry")
        simulation.schedule_event(expiry_class(
            now + simulation.config.pickup_patience_minutes, device, visit_token))
        simulation.stations_by_name["pickup"].admit_device(device, simulation)   # a free clerk starts at once


class PickupServiceEndEvent(ServiceEndEvent):
    """The clerk handed the device to its owner: the delivery is complete (PDF p.5)."""

    def hand_over_device(self, simulation, device):
        classify_as_delivered(simulation, device)
        return True


class PickupPatienceExpiryEvent(Event):
    """15 minutes after an arrival at pickup. If the service has not started, the customer
    leaves and returns after 30 minutes (no penalty). Otherwise the event is stale."""

    same_time_priority = 3

    def __init__(self, event_time, device, visit_token):
        super().__init__(event_time)
        self.device = device
        self.visit_token = visit_token

    def process_event(self, simulation):
        if not self.device.customer.is_current_visit(self.visit_token):
            return                                   # an older visit: must not touch the new one
        pickup_queue = simulation.stations_by_name["pickup"].waiting_queue
        if not pickup_queue.remove_device(self.device, simulation.current_time):
            return                                   # the service already started: stale
        arrival_class = simulation.get_event_class("pickup_arrival")
        simulation.schedule_event(arrival_class(
            simulation.current_time + simulation.config.pickup_return_delay_minutes, self.device))


# ======================================================================
# The vehicle to the stores (diagram T5_4)
# ======================================================================

class ShipmentDepartureEvent(Event):
    """The vehicle leaves (PDF p.5). It leaves even if empty. Delivery to the store
    is complete at this moment, and the vehicle does not use the pickup clerk."""

    same_time_priority = 4

    def process_event(self, simulation):
        if simulation.shipment is None:
            raise RuntimeError("the simulation has no shipment: call prepare_day first")
        loaded_devices = simulation.shipment.load_next_shipment(simulation.current_time)
        for device in loaded_devices:
            classify_as_delivered(simulation, device)


def event_classes_for_stations_5_7():
    """The entries of Simulation.event_classes that T8 provides."""
    return {
        "quality_check": QualityCheckEndEvent,
        "packing": PackingEndEvent,
        "pickup": PickupServiceEndEvent,
        "pickup_arrival": PickupArrivalEvent,
        "pickup_patience_expiry": PickupPatienceExpiryEvent,
        "shipment_departure": ShipmentDepartureEvent,
    }
