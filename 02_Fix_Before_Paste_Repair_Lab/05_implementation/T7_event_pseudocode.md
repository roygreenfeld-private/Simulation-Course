<div dir="rtl">

# פסאודו-קוד לאירועי T7 (תחנות 1–4)

אחראי: S1 | בודק: S2 | משימה: T7 | סטטוס: טיוטה (16.12.2026)

**מקורות:** `Project2027A.pdf` עמ' 2–6, יומן T4 (החלטות 4, 13–18, 21–22, 25, 28–33), מפרט T5 (`04_design/EVENT_SPECIFICATION.md`, כולל טבלת הקשתות) ותרשים הטיפול `final_T5/T5_2_repair_loop`.

**סימון:** כל פעולה משויכת לאחת משלוש הקבוצות של "Event routine" (סרטון 75), כמו בתרשימי T5: `[STATE]` עדכון מצב, `[STATS]` מונים סטטיסטיים, `[SCHEDULE]` תזמון אירוע עתידי. `[ASSUME]` מפנה להנחה או להחלטה. `[CONTRACT]` מסמן דבר ש-T7 דורש מ-T6 (סעיף 4).

**הכרעות שהפסאודו-קוד נשען עליהן (16.12):** בכל נקודה פתוחה פועלים לפי T4. אם יוחלט אחרת, השינוי מקומי.

| נושא | לפי מה |
|---|---|
| דוגמים | מתודות של `SamplingAlgorithms`, ערכי Enum, פרמטרים מ-`config` (החלטות 25, 32) |
| מכפילי משך (0.6 תיקון חוזר, 0.8 מצב מהיר בקצר) | בתוך דוגם התחנה, שמקבל `device` (החלטה 31) |
| `creation_order` | נקבע ב-`Simulation.schedule_event` (T4 לא קובע; אושר 16.12) |
| מספר סידורי של מכשיר | נקבע ב-`Simulation.register_new_device` (T4 לא קובע; אושר 16.12) |
| שמות תחנות | מחרוזות (החלטה 16): `"intake"`, `"diagnosis"`, `"short_repair"`, `"complex_repair"` |

</div>

## 1. Shared skeleton (written once)

```
ServiceEndEvent(Event).process_event(simulation):            # decision 29 (template method)
  device = worker.current_device
  device_left_worker = hand_over_device(simulation, device)   # written by each subclass
  if device_left_worker:
      station.release_worker(worker, simulation)
  after_service_end(simulation)                               # hook: no-op except QualityCheckEnd (T8)

Station.admit_device(device, simulation):                     # decision 31.6
  waiting_queue.add_device(device, now)                       # area updated inside
  start_next_service(simulation)

Station.release_worker(worker, simulation):                   # decision 31.5
  worker.finish_serving(now)            # busy += now - service_start_time; current_device = None
  worker.take_break_if_needed(self, simulation)               # Worker: no-op; Technician: see 2.6
  start_next_service(simulation)

Station.start_next_service(simulation):                       # decision 17
  if not simulation.can_start_work_now(): return              # now < 480 (H-06, R-107)
  while not waiting_queue.is_empty():
      w = find_lowest_numbered_free_worker()
      if w is None: break
      d = waiting_queue.take_next_device(now)                 # area updated inside
      d.started_service_station_names.add(station_name)       # parts / packing / "intake started"
      w.start_serving(d, now)                                 # Technician also sets d.repair_end_time = None
      duration = sample_service_duration(d)
      simulation.schedule_event(service_end_event_class(now + duration, self, w))
```

## 2. The seven T7 events

### 2.1 PrivateArrivalEvent

```
PrivateArrivalEvent(Event)   priority 1   fields: (none)

process_event(simulation):
  # 1. FIRST: next arrival (lecture rule, video 75)
  [SCHEDULE] next_time = sampling.sample_next_private_arrival_time(now)
               piecewise Exp: [0,120) mean 4 | [120,300) mean 3 | [300,420) mean 5;
               a sample that crosses a boundary is cancelled and resampled from the boundary
             if next_time is not None:                            # None after 420 (A-06)
                 next_class = simulation.get_event_class("private_arrival")   # same lookup the engine uses for the first arrival
                 simulation.schedule_event(next_class(next_time))
  # 2. device and customer
  [STATE]  device_type = sampling.sample_device_type()            # 0.50 / 0.25 / 0.25
  [STATE]  is_urgent  = sampling.sample_event_happens(config.urgent_probability)   # 0.295
  [STATE]  patience   = config.intake_patience_urgent if is_urgent
                        else config.intake_patience_regular       # 14 / 20
  [STATE]  customer = Customer(intake_patience_minutes = patience)
  [STATE]  device = Device(source = PRIVATE, device_type, arrival_time = now, is_urgent, customer)
  [STATE]  simulation.register_new_device(device)                 # [CONTRACT] assigns serial_number
  # 3. patience timer, always
  [SCHEDULE] simulation.schedule_event(IntakePatienceExpiryEvent(now + patience, device))   # A-11 / H-03
  # 4. intake queue
  [STATE]  stations_by_name["intake"].admit_device(device, simulation)
  [SCHEDULE] (inside admit) IntakeEndEvent  if a clerk is free and now < 480;  delay U(1,3)
  [STATS]  intake queue area (inside add / take)
```

### 2.2 StoreBoxArrivalEvent

```
StoreBoxArrivalEvent(Event)   priority 2   fields: (none)
  # all 7 boxes (30, 90, ..., 390) are scheduled by schedule_initial_events: no self-arc

process_event(simulation):
  [STATE]  box_size = sampling.sample_store_box_size()            # 3/4/5/6 : .15/.35/.35/.15
  repeat box_size times:                                          # box order = serial order = queue order
      [STATE] device_type = sampling.sample_device_type()
      [STATE] device = Device(source = STORE, device_type, arrival_time = now,
                              is_urgent = False, customer = None)
      [STATE] simulation.register_new_device(device)
      [STATE] stations_by_name["intake"].admit_device(device, simulation)
      [SCHEDULE] (inside admit) IntakeEndEvent  if a clerk is free;  delay U(1,3)
  # no patience event: store devices never abandon (PDF p.3, R-308)
```

### 2.3 IntakePatienceExpiryEvent

```
IntakePatienceExpiryEvent(Event)   priority 3   fields: device

process_event(simulation):
  [STATE]  was_waiting = stations_by_name["intake"].waiting_queue.remove_device(device, now)
  if was_waiting:                                 # intake has not started
      [STATE] device.final_status = ABANDONED_AT_INTAKE
      [STATS] intake queue area (inside remove_device, only when removed)
  # else: intake already started -> stale event, do nothing (A-02, decision 30)
  # no SCHEDULE: the customer leaves for the day (R-401)
  # penalty 20 is charged by Statistics.close_day from final_status (decisions 26, 33)
```

### 2.4 IntakeEndEvent

```
IntakeEndEvent(ServiceEndEvent)   priority 0   fields: station (intake), worker (clerk)

hand_over_device(simulation, device):
  [STATE]  stations_by_name["diagnosis"].admit_device(device, simulation)
  return True                                     # the device always leaves the clerk
# then (inherited) release_worker:
  [STATS]  clerk.total_busy_minutes (inside finish_serving); queue areas (inside WaitingQueue)
  [SCHEDULE] DiagnosisEndEvent  if a diagnostician is free and now < 480;  delay Exp(mean 4.361)
  [SCHEDULE] IntakeEndEvent (self-arc)  if the intake queue is not empty and now < 480;  delay U(1,3)
```

### 2.5 DiagnosisEndEvent

```
DiagnosisEndEvent(ServiceEndEvent)   priority 0   fields: station (diagnosis), worker (diagnostician)

hand_over_device(simulation, device):
  [STATE]  device.repair_route = sampling.sample_repair_route(device.device_type)
             P(COMPLEX) = config.complex_repair_probability_by_type[type]: speaker .25 | projector .50 | camera .40
  [STATE]  simulation.get_repair_station_for(device).admit_device(device, simulation)
  return True
# then (inherited) release_worker:
  [SCHEDULE] RepairEndEvent  if a technician is free (not on break, not blocked) and now < 480;
             delay: SHORT f_R x short_repair_duration_factor | COMPLEX N(21.624, 4.884) > 0
             (first repair: failed_inspections_count == 0, no 0.6 factor)
  [SCHEDULE] DiagnosisEndEvent (self-arc)  if the diagnosis queue is not empty and now < 480
```

### 2.6 RepairEndEvent  (must match T5_2, rectangle by rectangle)

```
RepairEndEvent(ServiceEndEvent)   priority 0   fields: station (short or complex), worker (Technician)
  # one class for both repair stations (decision 12)

hand_over_device(simulation, device):
  [STATE]  worker.repairs_since_last_break += 1                          # T5_2 a1 (repeat repair counts)
  [STATS]  device.repair_end_time = now                                  # T5_2 a2
  [STATS]  device.billable_repair_minutes += now - worker.service_start_time
  quality_station = stations_by_name["quality_check"]
  if quality_station.waiting_queue.is_full():                            # T5_2 d1 (6 waiting; 12 with package D, queue extension)
      return False                                                       # T5_2 b1 BLOCKED: no release,
                                                                         #   no break, nothing scheduled
  [STATE]  quality_station.admit_device(device, simulation)              # T5_2 c1
  [SCHEDULE] (inside admit) QualityCheckEndEvent  if the inspector is free and now < 480;  f_Q   # T5_2 sch1
  return True
# then (inherited) release_worker(worker):                               # T5_2 c2
  finish_serving(now)                       # busy minutes include any blocked time (assumption 24)
  Technician.take_break_if_needed(station, simulation):                  # T5_2 d2
      if repairs_since_last_break >= config.repairs_before_break and simulation.can_start_work_now():
          [STATE]    start_break()  -> is_on_break = True                # T5_2 c3
          [SCHEDULE] TechnicianBreakEndEvent(now + config.break_duration_minutes, station, worker)  # T5_2 sch2
  station.start_next_service(simulation):                                # T5_2 d3
      if now < 480 and repair queue not empty and a technician is free:
          [STATE]    take next device (FIFO), add station name, start_serving   # T5_2 c4
                     duration = base sample x (0.6 if failed_inspections_count == 1)
                                            x (short_repair_duration_factor if SHORT)
          [SCHEDULE] RepairEndEvent(now + duration, station, technician)       # T5_2 sch3
      else: technician stays idle                                        # T5_2 c5
```

### 2.7 TechnicianBreakEndEvent

```
TechnicianBreakEndEvent(Event)   priority 0   fields: station, technician   (not a ServiceEndEvent)
  # scheduled by RepairEnd (via release_worker) and by QualityCheckEnd (release of a blocked technician)

process_event(simulation):
  [STATE]  technician.end_break()          # is_on_break = False; repairs_since_last_break = 0 (R-603)
  [STATE]  station.start_next_service(simulation)
  [SCHEDULE] (inside) RepairEndEvent  if the repair queue is not empty and now < 480
```

<div dir="rtl">

## 3. נקודות לתשומת לב (לבדיקות ולהגנה)

**קליטה ואבחון**
1. סדר הדגימות בהגעה פרטית: ההגעה הבאה, סוג, דחיפות, ואם השירות מתחיל, משך הקליטה. הסדר קבוע לשחזור לפי seed. המסלול נדגם רק בסוף האבחון (PDF עמ' 3), לפני משך התיקון.
2. בארגז, כל מכשיר מקבל מספר ונכנס לתור לפני יצירת הבא, ולכן סדר התור = סדר המספרים (PDF עמ' 3). בשוויון עם הגעה פרטית, הפרטי ראשון (עדיפות 1 מול 2).
3. סיום שירות ופקיעת סבלנות באותה דקה: הסיום (עדיפות 0) קודם, הלקוח הבא מתחיל קליטה, והפקיעה (עדיפות 3) מוצאת אותו מחוץ לתור. הלקוח נשאר (R-1002).
4. סיום קליטה בדיוק ב-480: המכשיר עובר לתור האבחון ולא מתחיל שירות. בסגירה הוא `NOT_COMPLETED` עם קנס 50, כי הקליטה התחילה.
5. בתוך הטיפול, מכשיר יכול להיות לרגע אצל העובד הקודם וגם אצל העובד הבא (עד `release_worker`). לכן בדיקת האינווריאנט "מכשיר במקום אחד" רצה בין אירועים.
6. **ממצא:** כל ההגעות הפרטיות לפני 420 והסבלנות לכל היותר 20, ולכן סבלנות בקליטה פוקעת תמיד לפני 440. שני מקרי הקצה של PDF עמ' 6 ("פוקע בדיוק בסגירה", "ממתין לקליטה וסבלנותו טרם פקעה") לא יכולים לקרות ללקוח פרטי בפרמטרים הנוכחיים. רק מכשיר חנות יכול להמתין לקליטה ב-480, והוא `NOT_COMPLETED` בלי קנס (הקליטה לא התחילה). הקוד מטפל בשני המקרים באופן כללי ממילא.

**תיקון והפסקות**
7. מונה התיקונים עולה גם כשהטכנאי נחסם (PDF עמ' 4: "אחרי כל 6 תיקונים שסיים"), אבל ההפסקה נבדקת רק בתוך `release_worker`, כלומר רק אחרי שהמכשיר עזב (R-604). טכנאי חסום שמשוחרר ב-`QualityCheckEnd` עובר באותו `release_worker` ולכן יוצא להפסקה שם.
8. `billable_repair_minutes` נספר עד סיום התיקון. זמן החסימה נספר בנפרד (`blocked_minutes`, ב-`QualityCheckEnd`), ואינו מחויב (R-704). תיקון שנמשך אחרי 480 משלים את החיוב עד 480 ב-`Statistics.close_day`.
9. חלקי חילוף: שם התחנה נוסף ל-`started_service_station_names` בתחילת התיקון. בתיקון חוזר באותה תחנה הקבוצה לא משתנה, ולכן החיוב (לפי `repair_route` בסגירה) פעם אחת.
10. `Technician.start_serving` מאפסת `repair_end_time`. בתיקון חוזר זה מונע מ-`is_blocked()` להחזיר אמת בזמן התיקון.
11. ב-`start_next_service` המכשיר הבא הולך לטכנאי הפנוי בעל המספר הנמוך, ולא בהכרח לזה שהשתחרר. לפני 480 התוצאה זהה לתרשים (c4), כי טכנאי אחר פנוי ותור לא ריק לא מתקיימים יחד.
12. תור בדיקה מלא כשהבודק פנוי יכול לקרות רק ב-480 (הבודק סיים ואינו מתחיל בדיקה חדשה). אז `RepairEnd` חוסם, וזמן החסימה עד הסגירה הוא 0. אין השפעה על התוצאות.
13. הפסקה שמסתיימת בדיוק ב-480 מטופלת (מאפסת מונה) ולא מתחילה תיקון. הפסקה שמסתיימת אחרי 480 לא מטופלת, וזה תקין: דקות הפסקה אינן מחויבות ואינן זמן עבודה.

## 4. חוזה מול T6 (מה ש-T7 דורש)

| רכיב | דרישה |
|---|---|
| `Simulation` | `current_time`, `config`, `sampling_algorithms`, `stations_by_name` (מפתחות מחרוזת), `schedule_event(event)` שקובעת `creation_order`, `can_start_work_now()` (`current_time < day_end_minutes`), `register_new_device(device)` שקובעת `serial_number` ומוסיפה ל-`all_devices`, `get_repair_station_for(device)`. **בנאי:** פרמטר אופציונלי `sampling_algorithms=None` (אם לא הועבר, נוצר מה-seed כרגיל; נדרש לתרחישי הבדיקה). **`build_stations`:** עובדים ממוספרים מ-1, וכל `Technician` נבנה עם `Technician(number, config.repairs_before_break)` |
| `Event` | `__init__(event_time)` ושדה `same_time_priority` לפי מחלקה. `ServiceEndEvent.__init__(event_time, station, worker)` אחיד לכל ששת סיומי השירות, כי `start_next_service` יוצרת אותם דרך `service_end_event_class` |
| `Device` | `Device(source, device_type, arrival_time, is_urgent, customer)`, ושאר השדות לפי החלטה 21 עם ערכי התחלה: `repair_route=None`, `failed_inspections_count=0`, `repair_end_time=None`, `packing_end_time=None`, `billable_repair_minutes=0`, `blocked_minutes=0`, `started_service_station_names=set()`, `final_status=None` |
| `Customer` | `Customer(intake_patience_minutes)`, `current_visit_token=0` |
| `Config` | `urgent_probability`, `intake_patience_regular`, `intake_patience_urgent`, `complex_repair_probability_by_type`, `repairs_before_break`, `break_duration_minutes`, `short_repair_duration_factor`, `repeat_repair_duration_factor`, `quality_queue_limit`, `workers_per_station`, `day_end_minutes`. `create_modified_copy` (החלטה 33) מאפשרת לשנות גם רשימות (`store_box_times`, `shipment_departure_times`) |
| `SamplingAlgorithms` | `sample_next_private_arrival_time(now)`, `sample_device_type()`, `sample_event_happens(p)`, `sample_store_box_size()`, `sample_repair_route(device_type)`, ודוגם לכל תחנה שמקבל `device`: קליטה, אבחון, תיקון קצר, תיקון מורכב |
| Enums | `DeviceSource`, `DeviceType`, `RepairRoute`, `FinalStatus` |
| `Statistics.close_day` (T9) | לפני חישוב הממוצעים: `update_length_area(480)` לכל תור. לעובד שעדיין משרת ב-480: מוסיפים `480 − service_start_time` לזמן העבודה **בלי** `finish_serving`, כדי שהמכשיר יישאר אצלו לסיווג ולחישוב דקות התיקון והחסימה |

</div>
