"""Generates the T5 flowcharts in the notation of lecture video 75 (Law & Kelton style):
  oval with the event name = entry of the event routine,  oval 'Return' = exit
  rectangle                = an action of the event routine
  diamond + Yes / No       = a decision
Every action belongs to one of the three groups of the lecture's "event routine i" box:
  1. update system state (white)   2. update statistical counters (blue)
  3. generate future events and add them to the event list (orange)
The handler never changes the clock: current_time is only read (course iron rule).

Diagrams: 6/7/8 = handling diagrams of three events, 9 = main loop (lecture figure 1.3 adapted).
Run: python3 t5_handling_diagrams.py   (needs the `dot` binary)
"""
import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'diagrams')
FONT = 'DejaVu Sans'

HEADER = f'''digraph G {{
  graph [rankdir=TB, splines=ortho, forcelabels=true, fontname="{FONT}", nodesep=0.6, ranksep=0.5, pad=0.4,
         labelloc=t, fontsize=18, label="%TITLE%"];
  node [fontname="{FONT}", fontsize=11, shape=box, style="filled", fillcolor="white", color="#111827", penwidth=1.1, margin="0.14,0.09"];
  edge [fontname="{FONT}", fontsize=11, color="#111827", arrowsize=0.8, penwidth=1.0];
'''
LEGEND = '''  subgraph cluster_legend { label="Legend"; fontsize=11; color="#94a3b8"; style=rounded;
    lg0 [label="event / Return", shape=ellipse];
    lg1 [label="1. update system state"];
    lg2 [label="2. update statistical counters", fillcolor="#dbeafe"];
    lg3 [label="3. schedule a future event", fillcolor="#ffe8c2", color="#b45309", penwidth=2];
    lg4 [label="decision", shape=diamond];
    lg0 -> lg1 -> lg2 -> lg3 -> lg4 [style=invis];
  }
'''
KIND = {
    'state': '',
    'stat': ', fillcolor="#dbeafe"',
    'sch': ', fillcolor="#ffe8c2", color="#b45309", penwidth=2',
}


def n(name, label, kind='state'):
    label = label.replace('"', "'").replace('\n', '\\n')
    if kind in ('start', 'end'):
        return f'  {name} [label="{label}", shape=ellipse, penwidth=1.4];'
    if kind == 'dec':
        return f'  {name} [label="{label}", shape=diamond, margin="0.02,0.02"];'
    return f'  {name} [label="{label}"{KIND[kind]}];'


def e(a, b, label='', extra=''):
    lab = f'xlabel="{label}", ' if label else ''
    return f'  {a} -> {b} [{lab}{extra}];'


def repair_end():
    L = [HEADER.replace('%TITLE%', 'Repair Loop - RepairEndEvent.process_event(simulation)\\n'
                                   '(one handler for the short and the complex repair station)')]
    L += [
        n('s', 'RepairEnd\nevent', 'start'),
        n('a0', 'worker = the technician who finished\ndevice = worker.current_device'),
        n('a1', 'technician.repairs_since_last_break += 1\n(a repeat repair counts too)'),
        n('a2', 'device.repair_end_time = now\ndevice.billable_repair_minutes +=\nnow - worker.service_start_time', 'stat'),
        n('d1', 'Is the quality\nqueue full?\n(6 waiting; 12 with the\nqueue-extension package)', 'dec'),
        n('b1', 'BLOCKED: the device stays at the technician\nno release, no break, nothing scheduled\n(blocked time is counted when it moves on,\nsee QualityCheckEnd)'),
        n('c1', 'Add the device to the end of\nthe quality queue'),
        n('sch1', 'If the inspector was free AND now < 480:\nSchedule a QualityCheckEnd event\nat now + f_Q sample', 'sch'),
        n('c2', 'Release the technician\n(the device left the desk)'),
        n('d2', 'Repairs since last break >= 6\nand now < 480?', 'dec'),
        n('c3', 'Technician starts the break'),
        n('sch2', 'Schedule a TechnicianBreakEnd event\nat now + 10', 'sch'),
        n('d3', 'Repair queue not empty\nand now < 480?', 'dec'),
        n('c4', 'Take the next device (FIFO) and start the repair\nduration: short f_R / complex Normal;\nrepeat repair = 0.6 x a new sample;\nshort repair x 0.8 in fast mode (also a repeat)\nparts charged once (first start only)'),
        n('sch3', 'Schedule a RepairEnd event\nat now + duration', 'sch'),
        n('c5', 'Technician stays idle'),
        n('end', 'Return', 'end'),
    ]
    L += [e('s', 'a0'), e('a0', 'a1'), e('a1', 'a2'), e('a2', 'd1'),
          e('d1', 'b1', 'Yes'), e('b1', 'end'),
          e('d1', 'c1', 'No'), e('c1', 'sch1'), e('sch1', 'c2'), e('c2', 'd2'),
          e('d2', 'c3', 'Yes'), e('c3', 'sch2'), e('sch2', 'end'),
          e('d2', 'd3', 'No'),
          e('d3', 'c4', 'Yes'), e('c4', 'sch3'), e('sch3', 'end'),
          e('d3', 'c5', 'No'), e('c5', 'end')]
    L.append(LEGEND)
    L.append('}')
    return '\n'.join(L)


def quality_end():
    L = [HEADER.replace('%TITLE%', 'Quality Check Loop - QualityCheckEndEvent.process_event(simulation)')]
    L += [
        n('s', 'QualityCheckEnd\nevent', 'start'),
        n('a0', 'worker = the inspector\ndevice = worker.current_device'),
        n('d1', 'First inspection of\nthis device? (count = 0)', 'dec'),
        n('p1', 'failure probability by route:\n0.12 short, 0.20 complex'),
        n('p2', 'failure probability = 0.05\n(second inspection)'),
        n('d2', 'Sample u ~ U(0,1)\nu < failure probability?', 'dec'),
        n('pass', 'PASS: add the device to the\npacking queue (no limit)'),
        n('sch1', 'If the packer was free AND now < 480:\nSchedule a PackingEnd event at\nnow + Normal(2.5, 0.5) sample (> 0)', 'sch'),
        n('d3', 'First failure?\n(count = 0)', 'dec'),
        n('f1', 'failed_inspections_count = 1\nadd the device to the END of the\nrepair queue of the same route'),
        n('sch2', 'If a technician of that station was free AND now < 480:\nSchedule a RepairEnd event at\nnow + 0.6 x a new sample', 'sch'),
        n('f2', 'failed_inspections_count = 2\nfinal_status = FAILED\n(recycled, no further resource)'),
        n('r1', 'Release the inspector; if the quality queue\nis not empty and now < 480, start the next check'),
        n('sch3', 'If a next check started:\nSchedule a QualityCheckEnd event\nat now + f_Q sample', 'sch'),
        n('d4', 'Quality queue not full AND\na blocked technician exists?', 'dec'),
        n('u1', 'Choose the blocked technician whose repair\nended first (tie: lowest device serial number)\nand add its device to the quality queue'),
        n('u1s', 'device.blocked_minutes +=\nnow - device.repair_end_time', 'stat'),
        n('u2', 'Release that technician: if now < 480: break (if it has 6 repairs)\nor start the next repair (otherwise)'),
        n('sch4', 'Schedule a TechnicianBreakEnd event at now + 10\nor a RepairEnd event at now + duration\n(according to the case)', 'sch'),
        n('end', 'Return', 'end'),
    ]
    L += [e('s', 'a0'), e('a0', 'd1'),
          e('d1', 'p1', 'Yes'), e('d1', 'p2', 'No'),
          e('p1', 'd2'), e('p2', 'd2'),
          e('d2', 'pass', 'No'), e('pass', 'sch1'), e('sch1', 'r1'),
          e('d2', 'd3', 'Yes'),
          e('d3', 'f1', 'Yes'), e('f1', 'sch2'), e('sch2', 'r1'),
          e('d3', 'f2', 'No'), e('f2', 'r1'),
          e('r1', 'sch3'), e('sch3', 'd4'),
          e('d4', 'u1', 'Yes'), e('u1', 'u1s'), e('u1s', 'u2'), e('u2', 'sch4'),
          e('sch4', 'd4', 'repeat', 'constraint=false, style=dashed'),
          e('d4', 'end', 'No')]
    L.append(LEGEND)
    L.append('}')
    return '\n'.join(L)


def shipment_departure():
    L = [HEADER.replace('%TITLE%', 'Shipment Loop - ShipmentDepartureEvent.process_event(simulation)\\n'
                                   '(departures at 60, 120, ..., 480; priority 4 = after every service end of the same minute)')]
    L += [
        n('s', 'ShipmentDeparture\nevent', 'start'),
        n('a1', 'remaining_units = 8, loaded_devices = empty\nwaiting devices = store devices that finished\npacking, in packing-completion order\n(tie: lowest device serial number)'),
        n('d1', 'Another device in the list\nand remaining_units > 0?', 'dec'),
        n('d2', 'units(device) <= remaining_units?\n(speaker 1, projector 2, camera 1)', 'dec'),
        n('ld', 'LOAD: remove the device from the waiting list\nremaining_units -= units(device)\nadd it to loaded_devices'),
        n('sk', 'SKIP: the device does not fit,\nit keeps its place in the list'),
        n('adv', 'Advance to the next device in the list'),
        n('d3', 'For each loaded device:\nnow > arrival_time + 240?', 'dec'),
        n('late', 'final_status = DELIVERED_LATE\n(revenue 140, penalty 20)'),
        n('ontime', 'final_status = DELIVERED\n(revenue 140)'),
        n('note', 'No new event is scheduled.\nDevices still waiting are tried at the next departure;\nat close_day they become NOT_COMPLETED (penalty 50)'),
        n('end', 'Return', 'end'),
    ]
    L += [e('s', 'a1'), e('a1', 'd1'),
          e('d1', 'd2', 'Yes'), e('d2', 'ld', 'Yes'), e('d2', 'sk', 'No'),
          e('ld', 'adv'), e('sk', 'adv'),
          e('adv', 'd1', 'next', 'constraint=false, style=dashed'),
          e('d1', 'd3', 'No'),
          e('d3', 'late', 'Yes'), e('d3', 'ontime', 'No'),
          e('late', 'note'), e('ontime', 'note'), e('note', 'end')]
    L.append(LEGEND)
    L.append('}')
    return '\n'.join(L)


def main_loop():
    L = [HEADER.replace('%TITLE%', 'Simulation Loop (flowchart) - Simulation.run_until_day_end()\\n'
                                   '(lecture figure 1.3 adapted to the repair lab: terminating system, one day, minutes 0-480)')]
    L += [
        n('s', 'Start', 'start'),
        n('i1', 'Initialization routine\ncurrent_time = 0; create stations, workers, queues,\nshipment and Statistics (all counters = 0)\nfuture event list = empty'),
        n('i2', 'Schedule the initial events:\nfirst PrivateArrival (sampled from t = 0),\n7 StoreBoxArrival (30, 90, ..., 390),\n8 ShipmentDeparture (60, 120, ..., 480)', 'sch'),
        n('t1', 'Timing routine\nLook at the earliest event in the future event list\n(key: time, same-time priority, creation order)'),
        n('d1', 'Is the list empty or\nis the event time > 480?', 'dec'),
        n('t2', 'Take the event out of the list and advance\nthe clock: current_time = event time\n(the ONLY place where the clock changes)'),
        n('ev', 'Event routine\nevent.process_event(simulation)\n1. update system state\n2. update statistical counters\n3. schedule future events'),
        n('lib', 'Library routines\nSamplingAlgorithms: random variates\nfrom U(0,1) only'),
        n('r1', 'Report generator\nclose_day(): classify every unfinished device\n(NOT_COMPLETED, ...), close the queue areas,\ncompute the performance measures'),
        n('end', 'Stop', 'end'),
    ]
    L += [e('s', 'i1'), e('i1', 'i2'), e('i2', 't1'), e('t1', 'd1'),
          e('d1', 't2', 'No'), e('t2', 'ev'),
          e('ev', 't1', 'next event', 'constraint=false'),
          e('d1', 'r1', 'Yes'), e('r1', 'end'),
          e('ev', 'lib', '', 'dir=both, style=dashed, constraint=false')]
    L.append('  { rank=same; ev; lib; }')
    L.append('  { rank=same; r1; t2; }')
    L.append(LEGEND)
    L.append('}')
    return '\n'.join(L)


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    jobs = {'6_repair_loop': repair_end(),
            '7_quality_check_loop': quality_end(),
            '8_shipment_loop': shipment_departure(),
            '9_simulation_loop_flowchart': main_loop()}
    for name, src in jobs.items():
        dot_path = os.path.join(HERE, name + '.dot')
        with open(dot_path, 'w') as f:
            f.write(src)
        for ext, extra in (('png', ['-Gdpi=130']), ('svg', [])):
            subprocess.run(['dot', f'-T{ext}', *extra, dot_path, '-o', os.path.join(OUT, f'{name}.{ext}')], check=True)
    print('ok')
