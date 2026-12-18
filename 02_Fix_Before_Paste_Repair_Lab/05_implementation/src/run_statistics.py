"""Statistics of ONE replication (T4 decision 26): the skeleton that T9 fills in.

Written at the end of T8 as the agreed interface. Nothing here is implemented yet,
and nothing imports this module, so the 376 existing tests are not affected.

The file is called run_statistics.py and NOT statistics.py on purpose: a file named
statistics.py in src/ would hide Python's standard library module of that name.

How it is used (decided in T8, see T8_handoff_to_T9.md):
    sim = Simulation(config, seed, event_classes=all_event_classes())
    sim.statistics = Statistics(config)      # whoever builds the Simulation sets it
    sim.prepare_day()
    sim.run_until_day_end()                  # ends with sim.close_day() ->
                                             #   self.statistics.close_day(sim)
After close_day, every device has a final_status and the fields below are filled.
"""

from config import (COMPLEX_REPAIR_STATION_NAME, INTAKE_STATION_NAME,
                    PACKING_STATION_NAME, REPAIR_STATION_NAMES, SHORT_REPAIR_STATION_NAME)
from enums import FinalStatus


SHIPMENT_QUEUE_NAME = "shipment"   # key of the shipment queue (it is not a station)


class Statistics:
    """Reads the state of a finished day and computes the metrics of one run.

    It does not change the flow of the day and does not schedule events. Its only
    writes are the closing updates of close_day (area of the queues, busy minutes,
    billable and blocked minutes of whoever is still working at minute 480) and the
    final status of every unclassified device.
    """

    def __init__(self, config):
        self.config = config
        # Filled by close_day (field names: T4 decision 26)
        self.status_counts = {}                    # FinalStatus -> number of devices
        self.total_revenue = 0
        self.total_costs = 0                       # fixed + repair minutes + parts + packing
        self.total_penalties = 0                   # one penalty per device, no double charge
        self.total_blocked_minutes = 0
        self.average_queue_length_by_station = {}  # station name -> average length
        self.utilization_by_station = {}           # station name -> busy fraction
        self.day_was_closed = False                # close_day may run once per Statistics

    def close_day(self, simulation):
        """Called once, after the last event up to minute 480 was handled.

        Order of the steps and every rule: T8_handoff_to_T9.md, section 3.
        All eight steps are written. The metrics (net_daily_profit, on_time_delivery_rate)
        are read after it.
        """
        if self.day_was_closed:
            raise RuntimeError("close_day was already called; one Statistics serves one day")
        self.day_was_closed = True

        day_end = simulation.config.day_end_minutes
        self.complete_queue_areas(simulation, day_end)                     # step 1
        self.add_busy_minutes_of_working_staff(simulation, day_end)        # step 2
        self.add_open_repair_minutes(simulation, day_end)                  # step 3
        self.add_open_blocked_minutes(simulation, day_end)                 # step 4
        self.classify_unfinished_devices(simulation)                       # step 5
        self.compute_money(simulation)                                     # step 6
        self.compute_aggregates(simulation, day_end)                       # step 7
        self.check_every_device_classified_once(simulation.all_devices)    # step 8

    # ---------------- step 1: queue areas ----------------

    def complete_queue_areas(self, simulation, day_end):
        """Close the last (still open) step of every queue length curve at minute 480.

        WaitingQueue adds a rectangle to its area only when its length CHANGES, so
        after the last change the final step has not been counted. Every average
        queue length and every metric built on it needs this step first.
        """
        for waiting_queue in self.all_waiting_queues(simulation):
            waiting_queue.update_length_area(day_end)

    # ---------- step 2: workers still serving at minute 480 ----------

    def add_busy_minutes_of_working_staff(self, simulation, day_end):
        """Count the service time of everyone who still holds a device at minute 480.

        Worker.total_busy_minutes grows only in finish_serving, when the device leaves
        the worker. Someone who is still serving at 480 has not finished, so the time
        already spent would be lost and the utilization would come out too low.

        finish_serving must NOT be called here: it would release the device from the
        worker, and steps 3-4 look for that device at the worker. A blocked technician
        is counted too (T4 assumption 24): the device stays at his desk. A free worker
        or a technician on a break holds no device, so nothing is added.
        """
        for station in simulation.stations_by_name.values():
            for worker in station.workers:
                if worker.current_device is not None:
                    worker.total_busy_minutes += day_end - worker.service_start_time

    # ---------- steps 3-4: repair and blocked time that is still open at 480 ----------

    def add_open_repair_minutes(self, simulation, day_end):
        """Bill the part of a repair that was done up to minute 480 (PDF p.6).

        RepairEndEvent adds the repair minutes when the repair ENDS, so a repair that is
        still running at 480 has not been counted. A blocked technician is skipped: his
        repair already ended (and was billed) and the waiting time is not repair time.
        """
        for technician in self.all_technicians(simulation):
            if technician.current_device is not None and not technician.is_blocked():
                technician.current_device.billable_repair_minutes += (
                    day_end - technician.service_start_time)

    def add_open_blocked_minutes(self, simulation, day_end):
        """Add the blocking time up to 480 for a technician who is still blocked.

        QualityCheckEndEvent adds blocked_minutes when the device is RELEASED, and a
        device that is still stuck at 480 was never released. Blocking is reported, but
        it is not billed (it is not part of billable_repair_minutes).
        """
        for technician in self.all_technicians(simulation):
            if technician.is_blocked():
                device = technician.current_device
                device.blocked_minutes += day_end - device.repair_end_time

    # ---------- step 5: final status of every device that has none ----------

    def classify_unfinished_devices(self, simulation):
        """Every device that has no final status at minute 480 is NOT_COMPLETED (PDF p.6).

        The rule looks only at final_status, not at where the device is. Devices that
        were delivered, abandoned at intake or failed for good were classified by their
        events and are not touched. Everything else is unfinished: waiting in any queue,
        in service, blocked at a technician, waiting for the vehicle, or ready and not
        yet collected by its owner. The simulation does not continue after the closing.
        """
        for device in simulation.all_devices:
            if device.final_status is None:
                device.classify(FinalStatus.NOT_COMPLETED)

    # ---------- step 6: money, one device at a time ----------

    def compute_money(self, simulation):
        """Revenue, costs and penalties of the day (PDF p.6). Needs final statuses (step 5).

        The fixed cost is charged once per day, whatever the number of devices.
        """
        self.total_revenue = 0
        self.total_costs = self.config.fixed_cost_per_day
        self.total_penalties = 0
        for device in simulation.all_devices:
            self.total_revenue += self.revenue_of(device)
            self.total_costs += self.device_costs(device)
            self.total_penalties += self.penalty_of(device)

    def revenue_of(self, device):
        """Only a delivered device brings revenue, late or not (the lateness is a penalty)."""
        self._require_status(device)
        if device.final_status in (FinalStatus.DELIVERED, FinalStatus.DELIVERED_LATE):
            return device.revenue(self.config)
        return 0

    def device_costs(self, device):
        """Repair minutes, spare parts (once) and packing, by what the device actually started.

        Costs are charged also for a device that did not finish (the work was done), and
        for a device that failed for good. Blocking and breaks are not repair time.
        """
        costs = self.config.repair_cost_per_minute * device.billable_repair_minutes
        if self._started_repair(device):
            costs += self.config.spare_parts_cost_by_route[device.repair_route]
        if PACKING_STATION_NAME in device.started_service_station_names:
            costs += self.config.packing_cost
        return costs

    def penalty_of(self, device):
        """One end-of-day penalty per device, by its final status (no double charge)."""
        self._require_status(device)
        status = device.final_status
        if status == FinalStatus.ABANDONED_AT_INTAKE:
            return self.config.penalty_abandoned_at_intake
        if status == FinalStatus.FAILED:
            return self.config.penalty_failed
        if status == FinalStatus.DELIVERED_LATE:
            return self.config.penalty_late
        if status == FinalStatus.NOT_COMPLETED:
            # 50 only if the intake already started; a device still waiting for intake is free
            if INTAKE_STATION_NAME in device.started_service_station_names:
                return self.config.penalty_not_completed
        return 0

    # ---------- step 7: the totals of the day ----------

    def compute_aggregates(self, simulation, day_end):
        """Counts, blocked minutes, average queue lengths and utilization of the day.

        Needs steps 1-2 first: the queue areas and the busy minutes must already include
        the last open step up to minute 480.
        """
        self.status_counts = {status: 0 for status in FinalStatus}
        for device in simulation.all_devices:
            self._require_status(device)
            self.status_counts[device.final_status] += 1
        self.total_blocked_minutes = sum(d.blocked_minutes for d in simulation.all_devices)

        self.average_queue_length_by_station = {
            name: station.waiting_queue.average_queue_length(day_end)
            for name, station in simulation.stations_by_name.items()}
        self.average_queue_length_by_station[SHIPMENT_QUEUE_NAME] = (
            simulation.shipment.waiting_queue.average_queue_length(day_end))

        # Utilization = busy minutes / (480 * number of workers). Breaks stay in the
        # denominator, and a blocked technician counts as busy (assumptions A-32, A-33).
        self.utilization_by_station = {
            name: sum(w.total_busy_minutes for w in station.workers) / (day_end * len(station.workers))
            for name, station in simulation.stations_by_name.items()}

    @staticmethod
    def _started_repair(device):
        started = device.started_service_station_names
        return SHORT_REPAIR_STATION_NAME in started or COMPLEX_REPAIR_STATION_NAME in started

    @staticmethod
    def _require_status(device):
        if device.final_status is None:
            raise RuntimeError(f"{device!r} has no final status; classify it first (step 5)")

    @staticmethod
    def all_technicians(simulation):
        """The workers of the two repair stations (only they repair and can be blocked)."""
        return [worker for station_name in REPAIR_STATION_NAMES
                for worker in simulation.stations_by_name[station_name].workers]

    @staticmethod
    def all_waiting_queues(simulation):
        """The seven station queues and the shipment queue (the shipment is not a station)."""
        queues = [station.waiting_queue for station in simulation.stations_by_name.values()]
        queues.append(simulation.shipment.waiting_queue)
        return queues

    # ---------- the metrics (read after close_day) ----------

    def net_daily_profit(self):
        """Revenue - costs - penalties of the day (PDF p.6).

        The package cost is NOT subtracted here: Experiment subtracts it (T4 decision 26).
        """
        self._require_closed_day()
        return self.total_revenue - self.total_costs - self.total_penalties

    def on_time_delivery_rate(self):
        """Share of ALL devices that were delivered on time (OQ-05, option A, chosen by the group).

        The denominator is every device that arrived during the day, so a device that was
        abandoned, failed or not completed counts as "not on time". A package that saves
        devices from being lost is therefore rewarded, even if some of them arrive late.
        Rejected option B (only delivered devices in the denominator): it can make a package
        that delivers more devices look worse, because the extra late deliveries enter the
        denominator.
        """
        self._require_closed_day()
        if self.total_devices == 0:
            raise ValueError("no devices arrived, the on-time rate is undefined")
        return self.status_counts[FinalStatus.DELIVERED] / self.total_devices

    @property
    def total_devices(self):
        """Number of devices of the day (the sum of status_counts)."""
        return sum(self.status_counts.values())

    def _require_closed_day(self):
        if not self.day_was_closed:
            raise RuntimeError("close_day was not called yet; the metrics are not ready")

    # ---------- step 8: the invariant of PDF p.6 ----------

    def check_every_device_classified_once(self, devices):
        """The invariant of PDF p.6: every device has exactly one final status.

        Device.classify already refuses a second status, so what is left to check here is
        that nobody was forgotten, that the counts add up, and that no device is listed twice.
        Raises AssertionError listing every problem found (like Simulation.check_invariants).
        """
        problems = []
        for device in devices:
            if not isinstance(device.final_status, FinalStatus):
                problems.append(f"{device!r} has no final status")
        if len({id(device) for device in devices}) != len(devices):
            problems.append("a device is listed more than once")
        if sum(self.status_counts.values()) != len(devices):
            problems.append(f"status_counts add up to {sum(self.status_counts.values())}, "
                            f"but there are {len(devices)} devices")
        if problems:
            raise AssertionError("devices are not classified exactly once:\n  " + "\n  ".join(problems))
