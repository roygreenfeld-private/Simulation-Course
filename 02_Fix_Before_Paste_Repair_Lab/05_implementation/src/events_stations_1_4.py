"""Events of stations 1-4: arrivals, intake, diagnosis, short and complex repair (T7).

Every class is one node of the event graph (T5_1). The code follows
T7_event_pseudocode.md section 2 and, for RepairEndEvent, the handling
diagram T5_2 shape by shape (the shape ids are in the comments).

Same-minute priorities (T4 decision 28, PDF p.5):
    0 service ends and break ends, 1 private arrivals, 2 store boxes,
    3 patience expiries (4 shipment departures belongs to T8).
"""

from config import (COMPLEX_REPAIR_STATION_NAME, DIAGNOSIS_STATION_NAME, INTAKE_STATION_NAME,
                    QUALITY_CHECK_STATION_NAME, SHORT_REPAIR_STATION_NAME)
from customer import Customer
from device import Device
from enums import DeviceSource, FinalStatus
from event import Event, ServiceEndEvent


# ======================================================================
# Arrivals and intake patience (station 1 input)
# ======================================================================

class PrivateArrivalEvent(Event):
    """A private customer arrives with one device (PDF p.2)."""

    same_time_priority = 1

    def process_event(self, simulation):
        sampling = simulation.sampling_algorithms
        config = simulation.config
        now = simulation.current_time

        # 1. FIRST schedule the next arrival (lecture rule: without it the arrivals stop)
        next_arrival_time = sampling.sample_next_private_arrival_time(now)
        if next_arrival_time is not None:                 # None from minute 420 (A-06)
            next_arrival_class = simulation.get_event_class("private_arrival")
            simulation.schedule_event(next_arrival_class(next_arrival_time))

        # 2. the device and its customer (type at arrival, route only at diagnosis end)
        device_type = sampling.sample_device_type()
        is_urgent = sampling.sample_event_happens(config.urgent_probability)
        if is_urgent:
            patience = config.intake_patience_urgent
        else:
            patience = config.intake_patience_regular
        customer = Customer(patience)
        device = Device(DeviceSource.PRIVATE, device_type, now, is_urgent, customer)
        simulation.register_new_device(device)

        # 3. patience timer, always: a stale expiry finds the device out of the queue (A-11)
        expiry_class = simulation.get_event_class("intake_patience_expiry")
        simulation.schedule_event(expiry_class(now + patience, device))

        # 4. join the intake queue; a free clerk starts at once
        simulation.stations_by_name[INTAKE_STATION_NAME].admit_device(device, simulation)


class StoreBoxArrivalEvent(Event):
    """A box of 3-6 store devices arrives (PDF p.2-3). All 7 boxes are scheduled at 00:00."""

    same_time_priority = 2   # a private customer at the same minute is registered first

    def process_event(self, simulation):
        sampling = simulation.sampling_algorithms
        now = simulation.current_time
        intake_station = simulation.stations_by_name[INTAKE_STATION_NAME]

        box_size = sampling.sample_store_box_size()
        for _ in range(box_size):
            # each device gets its serial and joins the queue before the next one is
            # created, so queue order = serial order = order in the box (PDF p.3)
            device_type = sampling.sample_device_type()
            device = Device(DeviceSource.STORE, device_type, now, False, None)
            simulation.register_new_device(device)
            intake_station.admit_device(device, simulation)
        # no patience event: store devices never leave the intake queue (PDF p.3)


class IntakePatienceExpiryEvent(Event):
    """The intake patience of a private customer ends (20 or 14 minutes, PDF p.2)."""

    same_time_priority = 3   # after service ends: a customer who can start exactly now stays

    def __init__(self, event_time, device):
        super().__init__(event_time)
        self.device = device

    def process_event(self, simulation):
        intake_queue = simulation.stations_by_name[INTAKE_STATION_NAME].waiting_queue
        if intake_queue.remove_device(self.device, simulation.current_time):
            self.device.classify(FinalStatus.ABANDONED_AT_INTAKE)
        # else: intake already started, a stale event, nothing to do (A-02, decision 30)
        # the 20 ILS penalty is charged at closing from final_status (decisions 26, 33)


# ======================================================================
# Service ends of stations 1-4 (template in ServiceEndEvent, decision 29)
# ======================================================================

class IntakeEndEvent(ServiceEndEvent):
    """Intake ended: the device moves on to diagnosis (PDF p.3)."""

    def hand_over_device(self, simulation, device):
        simulation.stations_by_name[DIAGNOSIS_STATION_NAME].admit_device(device, simulation)
        return True


class DiagnosisEndEvent(ServiceEndEvent):
    """Diagnosis ended: the repair route is drawn now (PDF p.3) and the device
    joins the queue of that repair station."""

    def hand_over_device(self, simulation, device):
        device.repair_route = simulation.sampling_algorithms.sample_repair_route(
            device.device_type)
        simulation.get_repair_station_for(device).admit_device(device, simulation)
        return True


class RepairEndEvent(ServiceEndEvent):
    """A repair ended, at the short or the complex station (one class, decision 12).

    Follows the handling diagram T5_2. If the quality queue is full the device
    stays on the desk (blocked): no release, no break, nothing scheduled.
    The blocked technician is released later by QualityCheckEndEvent (T8).
    """

    def hand_over_device(self, simulation, device):
        technician = self.worker
        now = simulation.current_time

        technician.repairs_since_last_break += 1                      # a1: a repeat repair counts
        device.repair_end_time = now                                  # a2: release order if blocked
        device.billable_repair_minutes += now - technician.service_start_time  # repair time only

        quality_station = simulation.stations_by_name[QUALITY_CHECK_STATION_NAME]
        if quality_station.waiting_queue.is_full():                   # d1 (6; 12 with package D)
            return False                                              # b1: blocked

        quality_station.admit_device(device, simulation)              # c1 + sch1
        return True
        # c2, d2 -> c3 + sch2, d3 -> c4 + sch3 / c5: in Station.release_worker


class TechnicianBreakEndEvent(Event):
    """A 10-minute technician break ended (PDF p.4). Not a service end, so it is
    not a ServiceEndEvent: no device is handed over."""

    same_time_priority = 0

    def __init__(self, event_time, station, technician):
        super().__init__(event_time)
        self.station = station
        self.technician = technician

    def process_event(self, simulation):
        self.technician.end_break()                     # the repair counter resets here
        self.station.start_next_service(simulation)     # only if now < 480


def event_classes_for_stations_1_4():
    """The entries of Simulation.event_classes that T7 provides."""
    return {
        "private_arrival": PrivateArrivalEvent,
        "store_box_arrival": StoreBoxArrivalEvent,
        INTAKE_STATION_NAME: IntakeEndEvent,
        DIAGNOSIS_STATION_NAME: DiagnosisEndEvent,
        SHORT_REPAIR_STATION_NAME: RepairEndEvent,
        COMPLEX_REPAIR_STATION_NAME: RepairEndEvent,
        "technician_break_end": TechnicianBreakEndEvent,
        "intake_patience_expiry": IntakePatienceExpiryEvent,
    }
