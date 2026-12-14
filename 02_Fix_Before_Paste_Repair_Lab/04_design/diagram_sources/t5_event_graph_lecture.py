"""Event graph (lecture notation, video 78) for the Fix Before Paste repair lab.

Notation, copied from the lecture slide "event diagram (circles)":
  circle                 = an event (one event class in the code)
  zigzag arrow into it   = the event is initialized (scheduled before the clock starts)
  bold directed arrow    = handling A CAN schedule B (not necessarily every time)
  (thin arrow = B's time is NOT known when A is handled; our system has none)
Run: python3 t5_event_graph_lecture.py   (needs matplotlib)
"""
import os
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyArrowPatch
from matplotlib.path import Path

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'diagrams')
R = 1.0
NODES = {
    'PrivateArrival': (3.0, 10.0), 'StoreBoxArrival': (8.0, 10.0), 'ShipmentDeparture': (12.5, 10.0),
    'IntakePatienceExpiry': (0.8, 7.6), 'IntakeEnd': (5.6, 7.6),
    'DiagnosisEnd': (5.6, 5.4), 'RepairEnd': (5.6, 3.2),
    'TechnicianBreakEnd': (1.4, 3.2), 'QualityCheckEnd': (9.8, 3.2),
    'PackingEnd': (9.8, 0.6), 'PickupArrival': (9.8, -1.8),
    'PickupServiceEnd': (13.2, -1.8), 'PickupPatienceExpiry': (6.2, -1.8),
}
NODES = {k: (x * 1.25, y * 1.3) for k, (x, y) in NODES.items()}
LABEL = {
    'PrivateArrival': 'Private\nArrival', 'StoreBoxArrival': 'StoreBox\nArrival',
    'ShipmentDeparture': 'Shipment\nDeparture', 'IntakePatienceExpiry': 'Intake\nPatience\nExpiry',
    'IntakeEnd': 'Intake\nEnd', 'DiagnosisEnd': 'Diagnosis\nEnd', 'RepairEnd': 'Repair\nEnd',
    'TechnicianBreakEnd': 'Technician\nBreak\nEnd', 'QualityCheckEnd': 'Quality\nCheck\nEnd',
    'PackingEnd': 'Packing\nEnd', 'PickupArrival': 'Pickup\nArrival',
    'PickupServiceEnd': 'Pickup\nService\nEnd', 'PickupPatienceExpiry': 'Pickup\nPatience\nExpiry',
}
INIT = {'PrivateArrival': 'left', 'StoreBoxArrival': 'left', 'ShipmentDeparture': 'left'}
SELF = {'PrivateArrival': 90, 'IntakeEnd': 0, 'DiagnosisEnd': 0, 'RepairEnd': 270,
        'QualityCheckEnd': 0, 'PackingEnd': 0, 'PickupServiceEnd': 90}
# (from, to, bold?, curvature)
EDGES = [
    ('PrivateArrival', 'IntakePatienceExpiry', True, 0.0),
    ('PrivateArrival', 'IntakeEnd', True, 0.0),
    ('StoreBoxArrival', 'IntakeEnd', True, 0.0),
    ('IntakeEnd', 'DiagnosisEnd', True, 0.0),
    ('DiagnosisEnd', 'RepairEnd', True, 0.0),
    ('RepairEnd', 'QualityCheckEnd', True, 0.22),
    ('QualityCheckEnd', 'RepairEnd', True, 0.22),
    ('RepairEnd', 'TechnicianBreakEnd', True, 0.22),
    ('TechnicianBreakEnd', 'RepairEnd', True, 0.22),
    ('QualityCheckEnd', 'TechnicianBreakEnd', True, -0.5),
    ('QualityCheckEnd', 'PackingEnd', True, 0.0),
    ('PackingEnd', 'PickupArrival', True, 0.0),
    ('PickupArrival', 'PickupServiceEnd', True, 0.0),
    ('PickupArrival', 'PickupPatienceExpiry', True, 0.22),
    ('PickupPatienceExpiry', 'PickupArrival', True, 0.22),
]


def u(a):
    return np.array([np.cos(np.radians(a)), np.sin(np.radians(a))])


def self_loop(ax, c, ang):
    c = np.array(c)
    a0, a1 = ang - 32, ang + 32
    p0, p3 = c + R * u(a0), c + R * u(a1)
    p1, p2 = c + (R + 1.0) * u(a0 - 10), c + (R + 1.0) * u(a1 + 10)
    # the arrow runs counter-clockwise, ends on the circle
    path = Path([p0, p1, p2, p3], [Path.MOVETO, Path.CURVE4, Path.CURVE4, Path.CURVE4])
    ax.add_patch(FancyArrowPatch(path=path, arrowstyle='-|>', mutation_scale=20, lw=2.8,
                                 color='black', shrinkA=0, shrinkB=0, zorder=2))


def zigzag(ax, c, side, length=2.2, raw_end=None):
    c = np.array(c)
    end = np.array(raw_end) if raw_end is not None else (c + np.array([-R, 0.0]) if side == 'left' else c + np.array([0.0, R]))
    start = end + (np.array([-length, 0.0]) if side == 'left' else np.array([0.0, length]))
    n = 7
    pts = [start]
    d = (end - start)
    nrm = np.array([-d[1], d[0]]) / np.linalg.norm(d)
    for i in range(1, 2 * n):
        s = start + d * (i / (2 * n))
        pts.append(s + nrm * 0.11 * (1 if i % 2 else -1))
    pts.append(end)
    pts = np.array(pts)
    ax.plot(pts[:-1, 0], pts[:-1, 1], color='black', lw=1.3, zorder=2)
    ax.add_patch(FancyArrowPatch(pts[-2], pts[-1], arrowstyle='-|>', mutation_scale=13, lw=1.3,
                                 color='black', shrinkA=0, shrinkB=0, zorder=2))


def build():
    fig, ax = plt.subplots(figsize=(15.5, 13.5))
    ax.set_xlim(-2.4, 18.8)
    ax.set_ylim(-7.4, 15.4)
    ax.set_aspect('equal')
    ax.axis('off')
    circles = {}
    for name, (x, y) in NODES.items():
        circ = Circle((x, y), R, fc='white', ec='black', lw=1.5, zorder=3)
        ax.add_patch(circ)
        circles[name] = circ
        ax.text(x, y, LABEL[name], ha='center', va='center', fontsize=10,
                family='DejaVu Serif', zorder=4)
    for src, tgt, bold, rad in EDGES:
        ax.add_patch(FancyArrowPatch(
            NODES[src], NODES[tgt], patchA=circles[src], patchB=circles[tgt],
            connectionstyle=f'arc3,rad={rad}', arrowstyle='-|>',
            mutation_scale=20 if bold else 12, lw=2.8 if bold else 1.1,
            color='black', shrinkA=0, shrinkB=0, zorder=2))
    for name, ang in SELF.items():
        self_loop(ax, NODES[name], ang)
    for name, side in INIT.items():
        zigzag(ax, NODES[name], side)
    ax.set_title('Main Event Loop - event graph of the Fix Before Paste repair lab (existing state)',
                 fontsize=15, pad=14)
    # legend
    lx, ly = -2.0, -4.2
    ax.add_patch(plt.Rectangle((lx - 0.2, ly - 2.1), 7.6, 3.6, fc='white', ec='#94a3b8', lw=1, zorder=1))
    ax.text(lx, ly + 1.15, 'Legend', fontsize=11, fontweight='bold')
    zigzag(ax, (0, 0), 'left', length=1.3, raw_end=(lx + 1.4, ly + 0.5))
    ax.text(lx + 1.5, ly + 0.43, 'event is initialized (t = 0)', fontsize=9)
    ax.add_patch(FancyArrowPatch((lx + 0.1, ly - 0.1), (lx + 1.3, ly - 0.1), arrowstyle='-|>', mutation_scale=18,
                                 lw=2.8, color='black'))
    ax.text(lx + 1.5, ly - 0.17, 'handling A can create B (bold arrow)', fontsize=9)
    ax.text(lx + 1.5, ly - 0.77, 'its time is known when A is handled', fontsize=9)
    ax.text(lx, ly - 1.3, 'circle = one event class (name + "Event")', fontsize=9)
    ax.text(lx, ly - 1.85, 'loop on a circle = the event creates the same type', fontsize=9)
    return fig


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    fig = build()
    fig.savefig(os.path.join(OUT, '5_main_event_loop.png'), dpi=110, bbox_inches='tight')
    fig.savefig(os.path.join(OUT, '5_main_event_loop.svg'), bbox_inches='tight')
    print('ok')
