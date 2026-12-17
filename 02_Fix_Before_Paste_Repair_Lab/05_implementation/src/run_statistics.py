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

    def close_day(self, simulation):
        """Called once, after the last event up to minute 480 was handled.

        Order of the steps and every rule: T8_handoff_to_T9.md, section 3.
        """
        raise NotImplementedError("T9: see T8_handoff_to_T9.md, section 3")

    def net_daily_profit(self):
        """Revenue - costs - penalties (the package cost is subtracted by Experiment)."""
        raise NotImplementedError("T9")

    def on_time_delivery_rate(self):
        """Share of on-time deliveries. The denominator is still open (OQ-05)."""
        raise NotImplementedError("T9")

    def check_every_device_classified_once(self, devices):
        """The invariant of PDF p.6: every device has exactly one final status."""
        raise NotImplementedError("T9")
