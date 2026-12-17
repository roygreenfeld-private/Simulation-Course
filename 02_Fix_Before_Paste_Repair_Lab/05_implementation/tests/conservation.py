"""Test-only helper: the conservation law of devices (not part of the submission).

At every moment between two events a device that has not been classified is in EXACTLY one
place, and a classified device is in none:
    a station queue, at a worker, the shipment queue, or waiting for its owner
    (a PickupArrivalEvent of the device is in the future event list).
A device that is nowhere and not classified was lost by some event; a device in two places
was duplicated. Used with check_each_event=True, so it is checked after every event.
"""
from simulation import Simulation


def places_of_devices(simulation):
    places = {id(d): [] for d in simulation.all_devices}

    def put(device, place):
        places.setdefault(id(device), []).append(place)

    for station in simulation.stations_by_name.values():
        for device in station.waiting_queue.waiting_devices:
            put(device, f"{station.station_name} queue")
        for worker in station.workers:
            if worker.current_device is not None:
                put(worker.current_device, f"{station.station_name} worker {worker.worker_number}")
    if simulation.shipment is not None:
        for device in simulation.shipment.waiting_queue.waiting_devices:
            put(device, "shipment queue")
    for event in simulation.future_event_list:
        if type(event).__name__ == "PickupArrivalEvent":
            put(event.device, "waiting for its owner")
    return places


def conservation_problems(simulation):
    problems = []
    places = places_of_devices(simulation)
    for device in simulation.all_devices:
        found = places[id(device)]
        if device.final_status is None and len(found) != 1:
            problems.append(f"{device!r} is not classified and is in {len(found)} places: {found}")
        if device.final_status is not None and found:
            problems.append(f"{device!r} is {device.final_status.name} but still in {found}")
    return problems


class ConservationCheckedSimulation(Simulation):
    """A Simulation whose check_invariants also checks the conservation law."""

    def check_invariants(self, after_close=False):
        super().check_invariants(after_close)
        problems = conservation_problems(self)
        if problems:
            raise AssertionError("conservation broken:\n" + "\n".join(problems))
