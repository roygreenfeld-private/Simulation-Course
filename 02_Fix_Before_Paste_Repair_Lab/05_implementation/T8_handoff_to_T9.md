<div dir="rtl">

# מסמך מסירה: T8 → T9 (מודול כספי, סגירת היום ואיסוף מדדים)

אחראי T9: S3 | בודק: S4 | נכתב ב-17.12.2026, בסוף T8.

**נקודת המוצא:** `main` אחרי מיזוג T8 והשלמותיו (קומיט `291ba9683f6299de92c37288095daa77650d1d8d`; הענף `t8-stations-5-7` מוזג, ומחיקתו בגיטהאב נעשית ידנית). 376 בדיקות עוברות. הפקודה: `cd 02_Fix_Before_Paste_Repair_Lab/05_implementation && python3 -m pytest -q tests`.

**מקור מחייב:** `Project2027A.pdf` (עמ' 5–6 לסגירה ולכלכלה). בכל סתירה בין המסמך הזה ל-PDF, ה-PDF קובע.

## 1. מה כבר קיים (אפשר להסתמך)

| נושא | מה יש | איפה |
|---|---|---|
| יום שלם | `prepare_day()` ואחריו `run_until_day_end()`, שמסתיים ב-`close_day()` | `src/simulation.py` |
| כל 14 המפתחות של האירועים | `all_event_classes()` | `src/event_registry.py` |
| כל המכשירים | `sim.all_devices` (מסודר לפי מספר סידורי, מ-1) | `Simulation` |
| תחנות ותורים | `sim.stations_by_name[...]` עם `waiting_queue`, `workers`. התור של המשלוח: `sim.shipment.waiting_queue` | `Station`, `Shipment` |
| שטח אורך התור | `WaitingQueue.queue_length_time_area`, `update_length_area(t)`, `average_queue_length(total_time)` | `src/waiting_queue.py` |
| עובדים | `current_device`, `service_start_time`, `total_busy_minutes`. טכנאי: `is_blocked()`, `is_on_break`, `repairs_since_last_break` | `src/worker.py` |
| מכשיר | `final_status`, `source`, `is_urgent`, `repair_route`, `failed_inspections_count`, `billable_repair_minutes`, `blocked_minutes`, `repair_end_time`, `packing_end_time`, `started_service_station_names`. שיטות: `is_late(t, config)`, `revenue(config)` | `src/device.py` |
| סיווג בזמן האירוע (תמיד דרך `Device.classify` או `classify_as_delivered`, עם הגנה מסיווג כפול) | `DELIVERED` או `DELIVERED_LATE` (מסירה ויציאת משלוח), `ABANDONED_AT_INTAKE` (פקיעת סבלנות בקליטה), `FAILED` (כישלון שני). את שאר המכשירים אף אחד לא מסווג | `src/events_stations_*.py` |
| פרמטרים כספיים | `revenue_regular/urgent/store`, `fixed_cost_per_day`, `repair_cost_per_minute`, `spare_parts_cost_by_route`, `packing_cost`, `penalty_abandoned_at_intake`, `penalty_failed`, `penalty_not_completed`, `penalty_late`, `package_cost_per_day` | `src/config.py` |
| אינווריאנטים | `check_invariants(after_close=True)` בודק גם שלכל מכשיר יש `final_status` | `src/simulation.py` |
| שלד `Statistics` | שדות ושיטות בלי מימוש | `src/run_statistics.py` |

**חשוב:** המודול נקרא `run_statistics.py` ולא `statistics.py`. קובץ בשם `statistics.py` בתיקיית `src` היה מסתיר את מודול `statistics` של פייתון.

## 2. מה חסר, ומה T9 צריך לכתוב

1. את גוף `Statistics.close_day(simulation)` ואת שאר שיטות השלד.
2. חיווט: `Simulation.close_day()` כבר קוראת ל-`self.statistics.close_day(self)` **רק אם `statistics` אינו `None`**. כרגע הוא תמיד `None`, ולכן ריצה מסתיימת בלי סיווג (בריצה של 300 ימים נשארו 47% מהמכשירים בלי `final_status`). מי שבונה `Simulation` (בדיקה או `Experiment`) צריך להציב `sim.statistics = Statistics(config)`. **החלטה פתוחה (OQ-17):** האם `close_day` תזרוק שגיאה כשאין `statistics`, והאם החתימה היא `close_day(simulation)` (המצב בקוד) או `(devices, stations, day_end_time)` כמו ב-`CLASS_DESIGN` סעיף 4. ההמלצה: להישאר ב-`close_day(simulation)`, כי היא צריכה גם את `shipment` וגם את `config`.
3. בדיקות (סעיף 5), ותא דוח (סעיף 7).

## 3. החוזה של `close_day`: הצעדים לפי הסדר

הסדר חשוב. כל צעד מניח את קודמיו.

| # | צעד | פירוט וסימוכין |
|---|---|---|
| 1 | להשלים את שטח התור | `update_length_area(480)` לכל `waiting_queue` של כל התחנות **ושל `shipment`** (הערות T8) |
| 2 | עובדים שעדיין משרתים ב-480 | `total_busy_minutes += 480 − service_start_time`, **בלי** `finish_serving`, כדי שהמכשיר יישאר אצלם |
| 3 | טכנאי שעדיין מתקן (לא חסום) | `device.billable_repair_minutes += 480 − service_start_time` |
| 4 | טכנאי חסום | `device.blocked_minutes += 480 − device.repair_end_time` |
| 5 | סיווג כל מי שטרם סווג | `device.classify(FinalStatus.NOT_COMPLETED)` (השיטה בודקת שאין סיווג קודם, PD-27). כולל: מכשיר בתור כלשהו, אצל עובד, בתור המשלוח, לקוח פרטי שטרם הגיע או שעזב וממתין לחזור (אירוע `PickupArrivalEvent` שנשאר ביומן אחרי 480), ומכשיר שממתין לקליטה (סבלנותו לא פקעה, PDF עמ' 6) |
| 6 | חישוב הכנסות, עלויות וקנסות לכל מכשיר | סעיף 4 |
| 7 | אגרגטים | `status_counts`, סכומים, אורך תור ממוצע לכל תחנה, נצילות |
| 8 | בדיקת תקינות | `check_every_device_classified_once`, ו-`sim.check_invariants(after_close=True)` בבדיקות |

**שלושה דברים לשים לב אליהם:**
- אין לקרוא ל-`finish_serving` בצעד 2. מי שיעשה זאת ישחרר את המכשיר מהעובד, והחישוב בצעדים 3 ו-4 ייכשל.
- ההגעות של לקוחות פרטיים נפסקות ב-420, והסבלנות בקליטה לכל היותר 20. לכן פקיעה בדיוק ב-480 וסבלנות שלא פקעה בסגירה לא קורות ללקוח פרטי (A-17). רק מכשיר של חנות יכול להמתין לקליטה ב-480, והוא `NOT_COMPLETED` בלי קנס.
- אירוע ב-480 בדיוק **מטופל** (480 כלול). רק אירוע אחרי 480 נשאר ביומן.

## 4. כללי הכספים לכל מכשיר (PDF עמ' 6)

| רכיב | הכלל |
|---|---|
| הכנסה | רק ל-`DELIVERED` ול-`DELIVERED_LATE`: `device.revenue(config)` (160 רגיל, 230 דחוף, 140 חנות). גם באיחור |
| עבודת תיקון | `repair_cost_per_minute × billable_repair_minutes`. כולל תיקון חוזר, בלי חסימה ובלי הפסקה, עד 480 |
| חלקי חילוף | פעם אחת, אם `short_repair` או `complex_repair` ב-`started_service_station_names`: `spare_parts_cost_by_route[device.repair_route]` (15 קצר, 45 מורכב) |
| אריזה | 4, אם `packing` ב-`started_service_station_names` (גם אם האריזה לא הסתיימה עד 480) |
| קבוע | `fixed_cost_per_day` (4,500), פעם אחת ליום |
| קנס `ABANDONED_AT_INTAKE` | 20 |
| קנס `FAILED` | 60 |
| קנס `NOT_COMPLETED` | 50 **רק אם** `intake` ב-`started_service_station_names`. אחרת 0 |
| קנס `DELIVERED_LATE` | 20 |
| קנס `DELIVERED` | 0 |
| אין כפל | קנס סיום אחד לכל מכשיר, לפי הסיווג |
| חבילה | `package_cost_per_day` מופחת בניסוי (`Experiment`), לא ב-`Statistics` (החלטה 26) |

## 5. בדיקות מומלצות (PD-20 ו-PD-25)

חישוב התוצאה הצפויה **ביד, לפני הקוד**, ואחר כך הרצה. אחרי שהבדיקות עוברות, מכניסים באגים מכוונים (מוטציות) ומוודאים שהבדיקה נכשלת.

| בדיקה | מה בודקת | מקור |
|---|---|---|
| ת-6 | בסגירה: `blocked_minutes = 417` למכשיר 6 וזמן עבודה `477` לטכנאי | `T7_test_scenarios.md` |
| ת-8 | מכשירים 1–3 `NOT_COMPLETED` עם קנס 50, מכשיר 4 (חנות, הקליטה לא התחילה) `NOT_COMPLETED` בלי קנס. דקות תיקון `79` ו-`39` | `T7_test_scenarios.md` |
| חדשה | מכשיר שנמסר באיחור: הכנסה מלאה וקנס 20 בלבד | PDF עמ' 6 |
| חדשה | מכשיר `FAILED` שעבר שני תיקונים: דקות תיקון וחלקי חילוף פעם אחת, קנס 60 בלבד, בלי קנס אי-מסירה | PDF עמ' 6 |
| חדשה | `ABANDONED_AT_INTAKE`: קנס 20, בלי חלקים ובלי אריזה | PDF עמ' 6 |
| חדשה | תיקון שנמשך אחרי 480: מחייבים רק עד 480 | PDF עמ' 6 |
| חדשה | לקוח פרטי שעזב את תור האיסוף ומחכה לחזור (אירוע ב-FEL אחרי 480): `NOT_COMPLETED` עם קנס 50 | הערות T8 |
| חדשה | מכשיר חנות בתור המשלוח ב-480: `NOT_COMPLETED` עם קנס 50, ושטח תור המשלוח מושלם עד 480 | הערות T8 |
| יום מלא | הרצה עם `trace=True` ו-`check_each_event=True`, ואחריה `check_invariants(after_close=True)`. **זה סוגר את T6** | `project_state` |
| חוק ההיגיון | סכום `status_counts` שווה למספר המכשירים. סיווג כפול אינו אפשרי | `check_every_device_classified_once` |

## 6. נקודות פתוחות שהחלטה עליהן שייכת ל-T9

| נושא | הצעה |
|---|---|
| OQ-17: חתימת `close_day` ושגיאה כשאין `statistics` | `close_day(simulation)`, וזריקת שגיאה אם `statistics` ריק (דורש לעדכן את הבדיקות שמריצות ימים בלי `statistics`) |
| OQ-05: המכנה של שיעור מסירה בזמן | להציע את שתי הגרסאות (כל מי שהגיע, או רק מי שנמסר), להמליץ לפי המדדים שייבחרו, ולבדוק בפורום |
| אילו 2–3 מדדים נבחרים | מועמדים: רווח נטו, שיעור מסירה בזמן, זמן חסימה כולל. הבחירה נעשית **אחרי** ניתוח המצב הקיים (T11), ולא לפני |
| נצילות | `total_busy_minutes ÷ (480 × מספר עובדים)`. אצל טכנאי כולל גם חסימה (A-24 ביומן T4) |
| חבילה ח | נשארת `NotImplementedError` עד OQ-14 |

## 7. חומר לדוח ולהגנה

תא Markdown שדורש כתיבה בקבוצה: כללי הסגירה (סעיף 3) והכללים הכספיים (סעיף 4), עם טבלת סיווגים. שאלות שבודק עשוי לשאול:
1. מדוע מכשיר `FAILED` לא מחויב בקנס אי-מסירה, והאם הוא מחויב בעלות התיקון?
2. מה ההבדל בקנס בין מכשיר שממתין לקליטה בסגירה למכשיר שהקליטה שלו כבר התחילה?
3. מדוע `close_day` לא קוראת ל-`finish_serving`, ואיך מחושבות דקות התיקון של טכנאי שעדיין מתקן ב-480?

## 8. כללי עבודה שנשמרים

- הסבר ה"למה" לפני ה"איך". הסטודנט כותב את הקוד, ו-Claude מכוון, בודק ומצביע על באגים. זו מדיניות ה-AI של הקורס.
- הערות בקוד ושמות באנגלית. טקסט עברי בדוח ב-`<div dir="rtl">`.
- דגימות מ-U(0,1) בלבד. אין `np.random` בתוך הסימולציה.
- כל הנחה שאינה ב-PDF נרשמת כהנחה (`A-nn`) וכל החלטה כ-`PD-nn` דרך `/project-state-log`.
- מספרי ההחלטות וההנחות האחרונים: `PD-27`, `A-31`, `OQ-19`.

</div>
