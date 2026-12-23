import os, html, json

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'canvas_project')
MONO = "ui-monospace,Menlo,Consolas,monospace"
SANS = "system-ui,-apple-system,'Segoe UI',Roboto,sans-serif"
BLUE, DARK = '#3b82f6', '#1e40af'
INK = '#334155'


def esc(s):
    return html.escape(s, quote=False)


class Page:
    def __init__(self, w):
        self.w = w
        self.arrows = []
        self.cards = []
        self.labels = []
        self.mid = 0
        self.bottom = 0

    def track(self, y):
        self.bottom = max(self.bottom, y)

    def seg(self, x1, y1, x2, y2, kind='plain', aria=None):
        self.mid += 1
        horizontal = (y1 == y2)
        if horizontal:
            left, top = min(x1, x2), y1 - 4
            n = abs(x2 - x1)
            w, h = n, 8
            sx, sy, ex, ey = x1 - left, 4, x2 - left, 4
            dx, dy = (1 if x2 > x1 else -1), 0
        else:
            left, top = x1 - 4, min(y1, y2)
            n = abs(y2 - y1)
            w, h = 8, n
            sx, sy, ex, ey = 4, y1 - top, 4, y2 - top
            dx, dy = 0, (1 if y2 > y1 else -1)
        defs, mk = '', ''
        if kind == 'gen':
            ex -= 12 * dx
            ey -= 12 * dy
            mid = 'dc-uml-gen-%d' % self.mid
            defs = ('<defs><marker id="%s" orient="auto" markerWidth="6" markerHeight="6" refX="0" refY="3" overflow="visible">'
                    '<path d="M0 0 L6 3 L0 6 Z" fill="#ffffff" stroke="%s" stroke-width="1" style="stroke: %s; fill: #ffffff"/></marker></defs>') % (mid, INK, INK)
            mk = ' marker-end="url(#%s)"' % mid
        if kind == 'comp':
            mid = 'dc-uml-comp-%d' % self.mid
            defs = ('<defs><marker id="%s" orient="auto" markerWidth="7" markerHeight="5" refX="0" refY="2.5" overflow="visible">'
                    '<path d="M0 2.5 L3.5 0 L7 2.5 L3.5 5 Z" fill="%s" stroke="%s" stroke-width="0.5" style="stroke: %s; fill: %s"/></marker></defs>') % (mid, DARK, DARK, DARK, DARK)
            mk = ' marker-start="url(#%s)"' % mid
        a = ('role="img" aria-label="%s"' % esc(aria)) if aria else 'aria-hidden="true"'
        s = ('<svg %s width="%d" height="%d" viewBox="0 0 %d %d" preserveAspectRatio="none" '
             'style="position: absolute; left: %dpx; top: %dpx; width: %dpx; height: %dpx; overflow: visible; fill: none; '
             'stroke: %s; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round">%s'
             '<path d="M %d %d L %d %d"%s></path></svg>') % (a, w, h, w, h, left, top, w, h, INK, defs, sx, sy, ex, ey, mk)
        self.arrows.append(s)

    def lab(self, text, left, top):
        w = len(text) * 8 + 6
        self.labels.append(
            '<div style="position: absolute; left: %dpx; top: %dpx; width: %dpx; text-align: center; font-family: %s; '
            'font-size: 13px; line-height: 16px; color: #475569">%s</div>' % (left, top, w, MONO, esc(text)))

    def mh(self, x_edge, y, direction, txt):
        w = len(txt) * 8 + 6
        left = x_edge + 4 if direction > 0 else x_edge - w - 4
        self.lab(txt, left, y - 28)

    def mv(self, x, y_edge, direction, txt):
        top = y_edge + 6 if direction > 0 else y_edge - 22
        self.lab(txt, x + 10, top)

    def klass(self, name, attrs, ops, x, y, w, enum=False, stereo=None):
        border = '#94a3b8' if enum else BLUE
        head = '#475569' if enum else DARK
        dash = 'dashed' if enum else 'solid'
        hh = 44 if enum else 30

        def blk(k):
            return 11 if k == 0 else 13 + 16 * k
        h = 4 + hh + blk(len(attrs)) + blk(len(ops))
        parts = []
        if enum:
            parts.append('<span style="display:block;background:%s;color:#fff;text-align:center;padding:6px 8px">'
                         '<span style="display:block;font-size:10px;line-height:14px">%s</span>'
                         '<span style="display:block;font-weight:700;line-height:18px">%s</span></span>' % (head, esc(stereo), esc(name)))
        else:
            parts.append('<span style="display:block;background:%s;color:#fff;text-align:center;font-weight:700;padding:6px 8px;line-height:18px">%s</span>' % (head, esc(name)))
        if attrs:
            parts.append('<span style="display:block;padding:6px 8px;border-top:1px solid %s;color:#1e293b;white-space:nowrap">%s</span>' % (border, '<br>'.join(esc(a) for a in attrs)))
        else:
            parts.append('<span style="display:block;height:10px;border-top:1px solid %s"></span>' % border)
        if ops:
            parts.append('<span style="display:block;padding:6px 8px;border-top:1px solid %s;color:#1d4ed8;font-style:italic;white-space:nowrap">%s</span>' % (border, '<br>'.join(esc(o) for o in ops)))
        else:
            parts.append('<span style="display:block;height:10px;border-top:1px solid %s"></span>' % border)
        bg = '#f8fafc' if enum else '#ffffff'
        s = ('<div style="position: absolute; left: %dpx; top: %dpx; width: %dpx; height: %dpx; box-sizing: border-box; display: flex; '
             'align-items: stretch; background: %s; border: 2px %s %s; border-radius: 4px; overflow: hidden; font-family: %s; '
             'font-size: 12px; line-height: 16px"><span style="display:block;width:100%%">%s</span></div>') % (x, y, w, h, bg, dash, border, MONO, ''.join(parts))
        self.cards.append(s)
        self.track(y + h)
        return dict(x=x, y=y, w=w, h=h)

    def stub(self, name, where, x, y, w, extra=None):
        h = 56
        lines = '<b>%s</b> (%s)' % (esc(name), esc(where))
        if extra:
            lines += '<br>' + esc(extra)
        else:
            h = 40
        s = ('<div style="position: absolute; left: %dpx; top: %dpx; width: %dpx; height: %dpx; box-sizing: border-box; display: flex; '
             'align-items: center; justify-content: center; text-align: center; background: #eff6ff; border: 2px dashed %s; border-radius: 4px; '
             'font-family: %s; font-size: 12px; line-height: 16px; color: #1e3a8a"><span>%s</span></div>') % (x, y, w, h, BLUE, MONO, lines)
        self.cards.append(s)
        self.track(y + h)
        return dict(x=x, y=y, w=w, h=h)

    def text(self, txt, x, y, size, weight, color, w=None):
        ws = ('width: %dpx; ' % w) if w else ''
        self.labels.append('<div style="position: absolute; left: %dpx; top: %dpx; %sfont-family: %s; font-size: %dpx; font-weight: %d; line-height: %dpx; color: %s">%s</div>'
                           % (x, y, ws, SANS, size, weight, int(size * 1.35), color, esc(txt)))

    def render(self, title, legend):
        H = self.bottom + 40 + 20 + 64
        self.text(legend, 64, self.bottom + 40, 13, 400, '#475569')
        body = ''.join(self.arrows) + ''.join(self.cards) + ''.join(self.labels)
        return H, ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<title>%s</title>\n<script src="./support.js"></script>\n</head>\n<body>\n<x-dc>\n'
                   '<helmet>\n<style>\nbody{margin:0}\n</style>\n</helmet>\n<div style="position: relative; width: %dpx; height: %dpx; background: #f8fafc">\n%s\n</div>\n</x-dc>\n'
                   '<script type="text/x-dc" data-dc-script data-props=\'{"$preview":{"width":%d,"height":%d}}\'>\nclass Component extends DCLogic {\nrenderVals() {\nreturn {};\n}\n}\n</script>\n</body>\n</html>\n'
                   ) % (esc(title), self.w, H, body, self.w, H)


def header(p, t, sub):
    p.text(t, 64, 64, 28, 700, '#0f172a')
    p.text(sub, 64, 104, 14, 400, '#475569')


# ------------------------------------------------------------------ Part A
def part_a():
    p = Page(1328)
    header(p, 'Class diagram, part A: experiment and simulation engine', 'Repair lab simulation, group 59. A class held by another class appears as an association, not as an attribute.')
    W = 340
    c1, c2, c3 = 64, 494, 924
    y1 = 150
    cfg = p.klass('Config', ['+ day_end_minutes : int', '+ last_arrival_minutes : int', '+ arrival_segments : list', '+ urgent_probability : float',
                             '+ store_box_times : list', '+ workers_per_station : dict', '+ quality_queue_limit : int', '+ repairs_before_break : int',
                             '+ break_duration_minutes : int', '+ shipment_departure_times : list', '+ shipment_capacity_units : int',
                             '+ ... (all other lab parameters)'], ['+ create_modified_copy(changes) : Config'], c1, y1, W)
    exp = p.klass('Experiment', ['+ experiment_name : str', '+ replication_count : int', '+ metric_names : list[str]', '+ base_random_seed : int',
                                 '+ significance_level : float', '+ relative_precision_gamma : float'],
                  ['+ run_initial_replications()', '+ add_replications(extra_count)', '+ compare_with(other_experiment, C)',
                   '+ compute_required_replications()'], c3, y1, W)
    y2 = y1 + max(cfg['h'], exp['h']) + 110
    sim = p.klass('Simulation', ['+ current_time : float', '+ next_creation_order : int', '+ next_device_serial_number : int'],
                  ['+ schedule_event(event)', '+ schedule_initial_events()', '+ run_until_day_end()', '+ register_new_device(device)',
                   '+ build_stations()', '+ can_start_work_now() : bool', '+ check_invariants()', '+ get_repair_station_for(device)'], c2, y2, W)
    stat = p.klass('Statistics', ['+ status_counts : dict', '+ total_revenue : float', '+ total_costs : float', '+ total_penalties : float',
                                  '+ total_blocked_minutes : float', '+ average_queue_length_by_station : dict', '+ utilization_by_station : dict'],
                   ['+ close_day(devices, stations, day_end_time)', '+ compute_run_results(devices, stations)', '+ net_daily_profit() : float', '+ on_time_delivery_rate() : float',
                    '+ check_every_device_classified_once(...)'], c3, y2, W)
    y_sa_line = int(y2 + 0.72 * sim['h'])
    y3 = y_sa_line + 72
    sa = p.klass('SamplingAlgorithms', ['+ random_source : random.Random'],
                 ['+ sample_uniform_zero_one()', '+ sample_exponential(mean)', '+ sample_uniform(low, high)', '+ sample_discrete(values, probabilities)',
                  '+ sample_event_happens(probability)', '+ sample_normal_positive(...)', '+ sample_next_private_arrival_time(...)',
                  '+ sample_store_box_size()', '+ sample_device_type()', '+ sample_*_duration(...)', '+ sample_pickup_arrival_delay()'], c1, y3, W)

    # Experiment - Config (horizontal across the empty middle cell)
    ye1 = int(exp['y'] + 0.3 * exp['h'])
    p.seg(c3, ye1, c1 + W, ye1, 'plain', 'Experiment uses one Config')
    p.mh(c3, ye1, -1, '1')
    p.mh(c1 + W, ye1, 1, '1')
    # Experiment - Simulation (L: left, then down into the top edge)
    ye2 = int(exp['y'] + 0.7 * exp['h'])
    xs = c2 + W // 2
    p.seg(c3, ye2, xs, ye2, 'plain')
    p.seg(xs, ye2, xs, y2, 'plain', 'Experiment runs many Simulations, one per replication')
    p.mh(c3, ye2, -1, '1')
    p.mv(xs, y2, -1, '0..*')
    # Experiment - Statistics
    xe = c3 + W // 2
    p.seg(xe, exp['y'] + exp['h'], xe, y2, 'plain', 'Experiment collects the Statistics of every replication')
    p.mv(xe, exp['y'] + exp['h'], 1, '1')
    p.mv(xe, y2, -1, '0..*')
    # Config - Simulation (L: down from the Config bottom, then right into the left edge)
    xc = c1 + 90
    ycfg = int(y2 + 0.28 * sim['h'])
    p.seg(xc, cfg['y'] + cfg['h'], xc, ycfg, 'plain')
    p.seg(xc, ycfg, c2, ycfg, 'plain', 'Simulation reads one Config')
    p.mv(xc, cfg['y'] + cfg['h'], 1, '1')
    p.mh(c2, ycfg, -1, '1')
    # Simulation composes SamplingAlgorithms (L: left, then down)
    xsa = c1 + 250
    p.seg(c2, y_sa_line, xsa, y_sa_line, 'comp')
    p.seg(xsa, y_sa_line, xsa, y3, 'plain', 'Simulation owns one SamplingAlgorithms')
    p.mh(c2, y_sa_line, -1, '1')
    p.mv(xsa, y3, -1, '1')
    # Simulation composes Statistics
    yss = int(y2 + 0.5 * min(sim['h'], stat['h']))
    p.seg(c2 + W, yss, c3, yss, 'comp', 'Simulation owns one Statistics')
    p.mh(c2 + W, yss, 1, '1')
    p.mh(c3, yss, -1, '1')
    # Stubs for classes drawn in other parts (one to many)
    y4 = max(sa['y'] + sa['h'], sim['y'] + sim['h'], stat['y'] + stat['h']) + 150
    yt = y4 - 64
    sw = 200
    xs0 = 664 - 472
    stubs = [('Station', 'part B', 'stations_by_name', '7'), ('Shipment', 'part B', 'shipment', '1'),
             ('Device', 'part B', 'all_devices', '0..*'), ('Event', 'part C', 'future_event_list', '0..*')]
    cxs = []
    for i, (n, wh, role, m) in enumerate(stubs):
        x = xs0 + i * 248
        p.stub(n, wh, x, y4, sw, role)
        cxs.append(x + sw // 2)
    p.seg(664, sim['y'] + sim['h'], 664, yt, 'comp', 'Simulation owns Stations, a Shipment, Devices and the future events')
    p.seg(cxs[0], yt, cxs[-1], yt, 'plain')
    for cx, (n, wh, role, m) in zip(cxs, stubs):
        p.seg(cx, yt, cx, y4, 'plain', 'Simulation to %s' % n)
        p.mv(cx, y4, -1, m)
    p.mv(664, sim['y'] + sim['h'], 1, '1')
    return p.render('Class diagram A: experiment and engine',
                    'Plain line: association   |   filled diamond: composition (diamond at the whole)   |   dashed box: class drawn in another part   |   multiplicity at both ends')


# ------------------------------------------------------------------ Part B
def part_b():
    p = Page(1328)
    header(p, 'Class diagram, part B: resources and entities', 'Stations, workers, queues, shipment, device and customer. Enumerations are unconnected boxes; attributes reference them by type.')
    W = 340
    c1, c2, c3 = 64, 494, 924
    y1 = 150
    tech = p.klass('Technician', ['+ repairs_since_last_break : int', '+ is_on_break : bool'],
                   ['+ needs_break() : bool', '+ start_break()', '+ end_break()', '+ is_blocked() : bool', '+ is_free() : bool',
                    '+ start_serving(device, start_time)', '+ take_break_if_needed(...)'], c1, y1, W)
    simstub = p.stub('Simulation', 'part A', c2, y1, W)
    y2 = y1 + tech['h'] + 110
    worker = p.klass('Worker', ['+ worker_number : int', '+ service_start_time : float', '+ total_busy_minutes : float'],
                     ['+ is_free() : bool', '+ start_serving(device, start_time)', '+ finish_serving(finish_time)',
                      '+ take_break_if_needed(station, simulation)'], c1, y2, W)
    station = p.klass('Station', ['+ station_name : str', '+ service_end_event_class : type', '+ sample_service_duration : callable'],
                      ['+ admit_device(device, simulation)', '+ find_lowest_numbered_free_worker()', '+ start_next_service(simulation)',
                       '+ release_worker(worker, simulation)'], c2, y2, W)
    y3 = y2 + max(worker['h'], station['h']) + 110
    wq = p.klass('WaitingQueue', ['+ max_waiting_devices : int', '+ queue_length_time_area : float', '+ last_length_change_time : float'],
                 ['+ add_device(device, current_time)', '+ take_next_device(current_time)', '+ remove_device(device, current_time) : bool',
                  '+ is_full() : bool', '+ is_empty() : bool', '+ waiting_count() : int', '+ update_length_area(current_time)',
                  '+ average_queue_length(total_time)'], c2, y3, W)
    ship = p.klass('Shipment', ['+ capacity_units : int', '+ units_by_device_type : dict'],
                   ['+ add_packed_device(device, current_time)', '+ load_next_shipment(current_time)'], c3, y3, W)
    y4 = y3 + max(wq['h'], ship['h']) + 110
    dev = p.klass('Device', ['+ serial_number : int', '+ source : DeviceSource', '+ device_type : DeviceType', '+ arrival_time : float',
                             '+ is_urgent : bool', '+ repair_route : RepairRoute', '+ failed_inspections_count : int', '+ repair_end_time : float',
                             '+ packing_end_time : float', '+ billable_repair_minutes : float', '+ blocked_minutes : float',
                             '+ started_service_station_names : set[str]', '+ final_status : FinalStatus'],
                  ['+ delivery_deadline() : float', '+ is_late(delivery_time) : bool', '+ revenue() : float'], c2, y4, W)
    cust = p.klass('Customer', ['+ intake_patience_minutes : int', '+ current_visit_token : int'],
                   ['+ start_new_pickup_visit() : int', '+ is_current_visit(visit_token) : bool'], c3, y4, W)
    y5 = y4 + max(dev['h'], cust['h']) + 120
    enums = [('DeviceSource', ['PRIVATE', 'STORE']), ('DeviceType', ['SPEAKER', 'PROJECTOR', 'CAMERA']),
             ('RepairRoute', ['SHORT', 'COMPLEX']),
             ('FinalStatus', ['DELIVERED', 'DELIVERED_LATE', 'ABANDONED_AT_INTAKE', 'FAILED', 'NOT_COMPLETED'])]
    for i, (n, vals) in enumerate(enums):
        p.klass(n, vals, [], 64 + i * 278, y5, 230, enum=True, stereo='«enumeration»')

    cx1, cx2, cx3 = c1 + W // 2, c2 + W // 2, c3 + W // 2
    # Technician is a Worker
    p.seg(cx1, tech['y'] + tech['h'], cx1, y2 - 1, 'gen', 'Technician is a kind of Worker')
    # Station owns Workers
    yw = int(y2 + 0.4 * min(worker['h'], station['h']))
    p.seg(c2, yw, c1 + W, yw, 'comp', 'Station owns one or more Workers')
    p.mh(c2, yw, -1, '1')
    p.mh(c1 + W, yw, 1, '1..*')
    # Station owns a WaitingQueue
    p.seg(cx2, station['y'] + station['h'], cx2, y3, 'comp', 'Station owns one WaitingQueue')
    p.mv(cx2, station['y'] + station['h'], 1, '1')
    p.mv(cx2, y3, -1, '1')
    # Shipment owns a WaitingQueue
    ysq = int(y3 + 0.4 * min(wq['h'], ship['h']))
    p.seg(c3, ysq, c2 + W, ysq, 'comp', 'Shipment owns one WaitingQueue')
    p.mh(c3, ysq, -1, '1')
    p.mh(c2 + W, ysq, 1, '1')
    # Simulation stub composes Station and Shipment
    p.seg(cx2, y1 + 40, cx2, y2, 'comp', 'Simulation owns seven Stations')
    p.mv(cx2, y1 + 40, 1, '1')
    p.mv(cx2, y2, -1, '7')
    ysh = y1 + 20
    p.seg(c2 + W, ysh, cx3, ysh, 'comp')
    p.seg(cx3, ysh, cx3, y3, 'plain', 'Simulation owns one Shipment')
    p.mh(c2 + W, ysh, 1, '1')
    p.mv(cx3, y3, -1, '1')
    # Worker holds a Device (L)
    ydm = int(y4 + 0.5 * dev['h'])
    p.seg(cx1, worker['y'] + worker['h'], cx1, ydm, 'plain')
    p.seg(cx1, ydm, c2, ydm, 'plain', 'A Worker holds at most one Device while serving')
    p.mv(cx1, worker['y'] + worker['h'], 1, '0..1')
    p.mh(c2, ydm, -1, '0..1')
    # WaitingQueue holds Devices
    p.seg(cx2, wq['y'] + wq['h'], cx2, y4, 'plain', 'A WaitingQueue holds waiting Devices')
    p.mv(cx2, wq['y'] + wq['h'], 1, '0..1')
    p.mv(cx2, y4, -1, '0..*')
    # Device owns its Customer
    ydc = int(y4 + 0.4 * min(dev['h'], cust['h']))
    p.seg(c2 + W, ydc, c3, ydc, 'comp', 'Device owns at most one Customer')
    p.mh(c2 + W, ydc, 1, '1')
    p.mh(c3, ydc, -1, '0..1')
    return p.render('Class diagram B: resources and entities',
                    'Plain line: association   |   filled diamond: composition   |   hollow triangle: generalization (at the parent)   |   dashed box: stub, or enumeration   |   multiplicity at both ends')


# ------------------------------------------------------------------ Part C
def part_c():
    p = Page(1130)
    header(p, 'Class diagram, part C: events', 'Thirteen event types. Every event is created by a handler and run by Simulation.run_until_day_end through process_event.')
    EV_X, L2_X, L3_X = 64, 454, 804
    T1, T2 = 414, 764
    y_stub = 150
    # level 2
    def ev(name, attrs, prio, ops=None):
        return name, attrs + ['+ same_time_priority : int = %d' % prio], ops or ['+ process_event(simulation)']
    l2 = [
        ('ServiceEndEvent', [], ['+ process_event(simulation)', '+ hand_over_device(...)', '+ after_service_end(simulation)']),
        ev('TechnicianBreakEndEvent', ['+ station : Station', '+ technician : Technician'], 0),
        ev('PrivateArrivalEvent', [], 1),
        ev('PickupArrivalEvent', ['+ device : Device'], 1),
        ev('StoreBoxArrivalEvent', [], 2),
        ev('IntakePatienceExpiryEvent', ['+ device : Device'], 3),
        ev('PickupPatienceExpiryEvent', ['+ device : Device', '+ visit_token : int'], 3),
        ev('ShipmentDepartureEvent', [], 4),
    ]
    l3 = [
        ('IntakeEndEvent', ['+ same_time_priority : int = 0'], ['+ hand_over_device(...)']),
        ('DiagnosisEndEvent', ['+ same_time_priority : int = 0'], ['+ hand_over_device(...)']),
        ('RepairEndEvent', ['+ same_time_priority : int = 0'], ['+ hand_over_device(...)']),
        ('QualityCheckEndEvent', ['+ same_time_priority : int = 0'], ['+ hand_over_device(...)', '+ after_service_end(simulation)']),
        ('PackingEndEvent', ['+ same_time_priority : int = 0'], ['+ hand_over_device(...)']),
        ('PickupServiceEndEvent', ['+ same_time_priority : int = 0'], ['+ hand_over_device(...)']),
    ]
    y_l2 = y_stub + 48 + 90
    cards2 = []
    y = y_l2
    for n, a, o in l2:
        c = p.klass(n, a, o, L2_X, y, 260)
        cards2.append(c)
        y += c['h'] + 30
    see = cards2[0]
    see_mid = see['y'] + see['h'] // 2
    # level 3: first child's centre sits 20px above the parent's centre line
    h3 = []
    for n, a, o in l3:
        h3.append(4 + 30 + (13 + 16 * len(a)) + (13 + 16 * len(o)))
    y3 = see_mid - 20 - h3[0] // 2
    cards3 = []
    y = y3
    for (n, a, o) in l3:
        c = p.klass(n, a, o, L3_X, y, 260)
        cards3.append(c)
        y += c['h'] + 30
    # stubs above ServiceEndEvent
    sx1, sx2 = L2_X + 50, L2_X + 210
    p.stub('Station', 'part B', sx1 - 70, y_stub, 140, None)
    p.stub('Worker', 'part B', sx2 - 70, y_stub, 140, None)
    ystub_bot = y_stub + 40
    p.seg(sx1, ystub_bot, sx1, see['y'], 'plain', 'Each ServiceEndEvent belongs to one Station')
    p.seg(sx2, ystub_bot, sx2, see['y'], 'plain', 'Each ServiceEndEvent belongs to one Worker')
    p.mv(sx1, ystub_bot, 1, '1')
    p.mv(sx1, see['y'], -1, '0..*')
    p.mv(sx2, ystub_bot, 1, '1')
    p.mv(sx2, see['y'], -1, '0..*')
    # generalization trunk 1 (Event <- level 2)
    c2s = [c['y'] + c['h'] // 2 for c in cards2]
    ev_mid = (c2s[0] + c2s[-1]) // 2
    evt = p.klass('Event', ['+ event_time : float', '+ same_time_priority : int', '+ creation_order : int'],
                  ['+ process_event(simulation)', '+ __lt__(other)'], EV_X, 0, 300)
    # move Event so that its centre sits on the trunk
    p.cards.pop()
    p.bottom = max(p.bottom, 0)
    ey = ev_mid - evt['h'] // 2
    evt = p.klass('Event', ['+ event_time : float', '+ same_time_priority : int', '+ creation_order : int'],
                  ['+ process_event(simulation)', '+ __lt__(other)'], EV_X, ey, 300)
    p.seg(T1, ev_mid, EV_X + 300 + 1, ev_mid, 'gen', 'ServiceEndEvent and the seven other event types are kinds of Event')
    p.seg(T1, c2s[0], T1, c2s[-1], 'plain')
    for yy in c2s:
        p.seg(T1, yy, L2_X, yy, 'plain')
    # generalization trunk 2 (ServiceEndEvent <- level 3)
    c3s = [c['y'] + c['h'] // 2 for c in cards3]
    p.seg(T2, see_mid, L2_X + 260 + 1, see_mid, 'gen', 'The six service-end events are kinds of ServiceEndEvent')
    p.seg(T2, c3s[0], T2, c3s[-1], 'plain')
    for yy in c3s:
        p.seg(T2, yy, L3_X, yy, 'plain')
    return p.render('Class diagram C: events',
                    'Hollow triangle: generalization (at the parent)   |   plain line: association   |   dashed box: class drawn in part B   |   references to Device, Station and Technician appear as attributes')


if __name__ == '__main__':
    pages = {}
    for name, fn in (('Main.dc.html', part_a), ('PartB.dc.html', part_b), ('PartC.dc.html', part_c)):
        H, src = fn()
        pages[name] = H
        with open(os.path.join(OUT, name), 'w') as f:
            f.write(src)
    widths = {'Main.dc.html': 1328, 'PartB.dc.html': 1328, 'PartC.dc.html': 1130}
    titles = {'Main.dc.html': 'Part A: experiment and engine', 'PartB.dc.html': 'Part B: resources and entities', 'PartC.dc.html': 'Part C: events'}
    x = 0
    boards = {}
    for name in ('Main.dc.html', 'PartB.dc.html', 'PartC.dc.html'):
        boards[name] = {"x": x, "y": 0, "w": widths[name], "h": pages[name], "title": titles[name]}
        x += widths[name] + 80
    canvas = {"v": 3, "createdOnFiles": {"v": 1, "at": "2026-12-05T17:30:00Z"}, "title": "Class diagram - repair lab simulation",
              "launch": {"view": "canvas"}, "pages": [], "boards": boards,
              "order": ["Main.dc.html", "PartB.dc.html", "PartC.dc.html"], "notes": {}, "designSystems": []}
    with open(os.path.join(OUT, 'canvas.json'), 'w') as f:
        json.dump(canvas, f, ensure_ascii=False)
    print(pages)
