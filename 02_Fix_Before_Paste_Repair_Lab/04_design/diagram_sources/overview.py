import json, os
from gen import Page, OUT

def overview():
    p = Page(1418)
    p.text('Class diagram: overview (class names only)', 64, 64, 28, 700, '#0f172a')
    p.text('Repair lab simulation, group 59. Fields and methods appear in parts A, B and C on the next boards.', 64, 104, 14, 400, '#475569')
    W, H = 200, 56
    X = [64, 324, 584, 844, 1104]
    cx = [x + W // 2 for x in X]
    R1, R2, R3, R4, R5, R6 = 150, 290, 450, 590, 730, 870
    def box(n, x, y, w=W, **k):
        return p.klass(n, [], [], x, y, w, **k)
    box('Config', X[1], R1); box('Experiment', X[3], R1)
    box('SamplingAlgorithms', X[0], R2, 200); box('Simulation', X[2], R2); box('Statistics', X[3], R2)
    box('Station', X[0], R3); box('Shipment', X[1], R3); box('Device', X[2], R3); box('Customer', X[3], R3); box('Event', X[4], R3)
    box('WaitingQueue', 194, R4); box('Worker', X[0], R5); box('Technician', X[0], R6)
    # Experiment - Config / Simulation / Statistics
    p.seg(X[3], R1 + 12, X[1] + W, R1 + 12, 'plain', 'Experiment uses one Config')
    p.mh(X[3], R1 + 12, -1, '1'); p.mh(X[1] + W, R1 + 12, 1, '1')
    p.seg(X[3], R1 + 40, cx[2], R1 + 40, 'plain')
    p.seg(cx[2], R1 + 40, cx[2], R2, 'plain', 'Experiment runs many Simulations')
    p.mh(X[3], R1 + 40, -1, '1'); p.mv(cx[2], R2, -1, '0..*')
    p.seg(cx[3], R1 + H, cx[3], R2, 'plain', 'Experiment collects the Statistics of every replication')
    p.mv(cx[3], R1 + H, 1, '1'); p.mv(cx[3], R2, -1, '0..*')
    # Config - Simulation (L)
    p.seg(cx[1], R1 + H, cx[1], R2 + 16, 'plain')
    p.seg(cx[1], R2 + 16, X[2], R2 + 16, 'plain', 'Simulation reads one Config')
    p.mv(cx[1], R1 + H, 1, '1'); p.mh(X[2], R2 + 16, -1, '1')
    # Simulation owns SamplingAlgorithms, Statistics
    p.seg(X[2], R2 + 40, X[0] + W, R2 + 40, 'comp', 'Simulation owns one SamplingAlgorithms')
    p.mh(X[2], R2 + 40, -1, '1'); p.mh(X[0] + W, R2 + 40, 1, '1')
    p.seg(X[2] + W, R2 + 28, X[3], R2 + 28, 'comp', 'Simulation owns one Statistics')
    p.mh(X[2] + W, R2 + 28, 1, '1'); p.mh(X[3], R2 + 28, -1, '1')
    # Simulation owns Station, Shipment, Device, Event (trunk)
    ty = R3 - 60
    p.seg(cx[2], R2 + H, cx[2], ty, 'comp', 'Simulation owns Stations, a Shipment, Devices and future Events')
    p.mv(cx[2], R2 + H, 1, '1')
    p.seg(cx[0], ty, cx[4], ty, 'plain')
    for i, m in ((0, '7'), (1, '1'), (2, '0..*'), (4, '0..*')):
        p.seg(cx[i], ty, cx[i], R3, 'plain', 'Simulation to child class')
        p.mv(cx[i], R3, -1, m)
    # Station owns Worker, WaitingQueue; Shipment owns WaitingQueue
    p.seg(100, R3 + H, 100, R5, 'comp', 'Station owns one or more Workers')
    p.mv(100, R3 + H, 1, '1'); p.mv(100, R5, -1, '1..*')
    p.seg(230, R3 + H, 230, R4, 'comp', 'Station owns one WaitingQueue')
    p.mv(230, R3 + H, 1, '1'); p.mv(230, R4, -1, '1')
    p.seg(360, R3 + H, 360, R4, 'comp', 'Shipment owns one WaitingQueue')
    p.mv(360, R3 + H, 1, '1'); p.mv(360, R4, -1, '1')
    # Technician is a Worker
    p.seg(cx[0], R6, cx[0], R5 + H + 1, 'gen', 'Technician is a kind of Worker')
    # WaitingQueue and Worker hold Devices
    p.seg(394, R4 + 22, 620, R4 + 22, 'plain')
    p.seg(620, R4 + 22, 620, R3 + H, 'plain', 'A WaitingQueue holds waiting Devices')
    p.mh(394, R4 + 22, 1, '0..1'); p.mv(620, R3 + H, 1, '0..*')
    p.seg(X[0] + W, R5 + 28, 740, R5 + 28, 'plain')
    p.seg(740, R5 + 28, 740, R3 + H, 'plain', 'A Worker holds at most one Device while serving')
    p.mh(X[0] + W, R5 + 28, 1, '0..1'); p.mv(740, R3 + H, 1, '0..1')
    # Device owns Customer
    p.seg(X[2] + W, R3 + 28, X[3], R3 + 28, 'comp', 'Device owns at most one Customer')
    p.mh(X[2] + W, R3 + 28, 1, '1'); p.mh(X[3], R3 + 28, -1, '0..1')
    # Event hierarchy: level 2 stack right, trunk left of it
    l2 = ['PrivateArrivalEvent', 'PickupArrivalEvent', 'StoreBoxArrivalEvent', 'IntakePatienceExpiryEvent',
          'PickupPatienceExpiryEvent', 'ShipmentDepartureEvent', 'TechnicianBreakEndEvent', 'ServiceEndEvent']
    # Event class names are long: widen stack boxes
    LW = 250; LX = 1104
    ys = [R3 + 110 + 62 * k for k in range(len(l2))]
    # remove plain Event box; widen it too
    p.cards.pop(4 + 5 + 0) if False else None
    for n, y in zip(l2, ys):
        box(n, LX, y, LW)
    tx = LX - 20
    ev_mid = R3 + 28
    p.seg(tx, ev_mid, X[4] - 1, ev_mid, 'gen', 'Eight event types are kinds of Event')
    p.seg(tx, ev_mid, tx, ys[-1] + 28, 'plain')
    for y in ys:
        p.seg(tx, y + 28, LX, y + 28, 'plain')
    # ServiceEndEvent children
    sub = ['IntakeEndEvent', 'DiagnosisEndEvent', 'RepairEndEvent', 'QualityCheckEndEvent', 'PackingEndEvent', 'PickupServiceEndEvent']
    sy = ys[-1] + H + 70
    SW, SG = 190, 30
    sx = [64 + (SW + SG) * k for k in range(6)]
    for n, x in zip(sub, sx):
        box(n, x, sy + 0, SW)
    tr = sy - 36
    see_cx = LX + LW // 2
    p.seg(see_cx, tr, see_cx, ys[-1] + H + 1, 'gen', 'Six service-end events are kinds of ServiceEndEvent')
    p.seg(sx[0] + SW // 2, tr, sx[-1] + SW // 2, tr, "plain")
    for x in sx:
        p.seg(x + SW // 2, sy, x + SW // 2, tr, 'plain')
    # enumerations
    ey = sy + H + 60
    for i, (n, vals) in enumerate([('DeviceSource', ['PRIVATE', 'STORE']), ('DeviceType', ['SPEAKER', 'PROJECTOR', 'CAMERA']),
                                   ('RepairRoute', ['SHORT', 'COMPLEX']),
                                   ('FinalStatus', ['DELIVERED', 'DELIVERED_LATE', 'ABANDONED_AT_INTAKE', 'FAILED', 'NOT_COMPLETED'])]):
        p.klass(n, vals, [], 64 + i * 280, ey, 230, enum=True, stereo='«enumeration»')
    return p.render('Class diagram overview',
                    'Plain line: association   |   filled diamond: composition (at the whole)   |   hollow triangle: generalization (at the parent)   |   dashed box: enumeration, used as an attribute type   |   multiplicity at both ends')

H, src = overview()
os.makedirs(OUT, exist_ok=True)
open(os.path.join(OUT, 'Overview.dc.html'), 'w').write(src)
c = json.load(open(os.path.join(OUT, 'canvas.json')))
bs = c['boards']
x = 0
newb = {'Overview.dc.html': {"x": 0, "y": 0, "w": 1418, "h": H, "title": "Overview: class names only"}}
x = 1418 + 80
for k in ('Main.dc.html', 'PartB.dc.html', 'PartC.dc.html'):
    b = dict(bs[k]); b['x'] = x; newb[k] = b; x += b['w'] + 80
c['boards'] = newb
c['order'] = ['Overview.dc.html', 'Main.dc.html', 'PartB.dc.html', 'PartC.dc.html']
json.dump(c, open(os.path.join(OUT, 'canvas.json'), 'w'), ensure_ascii=False)
print(H)
