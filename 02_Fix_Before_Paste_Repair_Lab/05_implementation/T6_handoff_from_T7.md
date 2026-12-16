<div dir="rtl">

# מסירה ל-T6: מה T7 צריך מהמנוע

מאת: S1 (T7) | אל: S4 (T6) | 16.12.2026

**המטרה:** לכתוב את T6 כך שקוד T7 יתחבר אליו בלי שינויים. כל מה שכאן כבר נקבע ב-T4, או אושר על ידי S1 ב-16.12 במקומות ש-T4 לא קבע.

**מה כבר קיים בענף `t7-stations-1-4`** (תיקייה `05_implementation`):

| קובץ | תוכן |
|---|---|
| `T7_event_pseudocode.md` | פסאודו-קוד לשבעת אירועי תחנות 1–4 ולשלד המשותף (`ServiceEndEvent`, `Station`). **סעיף 4 הוא החוזה המלא** |
| `src/waiting_queue.py`, `src/worker.py`, `src/station.py` | `WaitingQueue`, `Worker`, `Technician` ו-`Station` (בנאי ו-`find_lowest_numbered_free_worker`). שלוש שיטות של `Station` ו-`Technician.take_break_if_needed` מעלות `NotImplementedError` עד T6 |
| `tests/` | 32 בדיקות יחידה, כולן עוברות |
| `T7_test_scenarios.md` | 8 תרחישים עם תוצאה צפויה מחושבת ביד, להרצה אחרי T6 |

## 1. מה T6 צריך לספק (תקציר של סעיף 4 בפסאודו-קוד)

**`Simulation`**
- שדות: `current_time`, `config`, `sampling_algorithms`, `stations_by_name` (מפתחות מחרוזת: `"intake"`, `"diagnosis"`, `"short_repair"`, `"complex_repair"`, `"quality_check"`, `"packing"`, `"pickup"`), `all_devices`.
- `schedule_event(event)` **קובעת את `creation_order`** מ-`next_creation_order` (אושר).
- `register_new_device(device)` **קובעת את `serial_number`** ומוסיפה ל-`all_devices` (אושר).
- `can_start_work_now()`: `current_time < config.day_end_minutes`.
- `get_repair_station_for(device)`: לפי `device.repair_route`.
- **בנאי עם פרמטר אופציונלי `sampling_algorithms=None`.** אם לא הועבר, נוצר מה-seed כרגיל. נדרש כדי להריץ את תרחישי הבדיקה עם משכים קבועים.
- **`build_stations` (החלטה 33):** עובדים ממוספרים **מ-1** (אושר). כל טכנאי נבנה כ-`Technician(number, config.repairs_before_break)`. השדה `repairs_before_break` נוסף ל-`Technician` (אושר) כי `needs_break()` לא מקבלת פרמטרים ב-T4. בנאי `Station(station_name, workers, waiting_queue, service_end_event_class, sample_service_duration)`.

**`Event` ו-`ServiceEndEvent`**
- `Event.__init__(event_time)`, `same_time_priority` לפי מחלקה, `__lt__` לפי `(event_time, same_time_priority, creation_order)`.
- **בנאי אחיד** `ServiceEndEvent(event_time, station, worker)` לכל ששת סיומי השירות, כי `Station.start_next_service` יוצרת אותם דרך `service_end_event_class`.

**`Device`, `Customer`, Enums** — לפי החלטות 21, 22, 32. ערכי ההתחלה של `Device` מפורטים בסעיף 4 בפסאודו-קוד.

**`Config`** — השדות בסעיף 4 בפסאודו-קוד. `create_modified_copy` (החלטה 33) צריכה לאפשר לשנות גם רשימות (`store_box_times`, `shipment_departure_times`) וגם את `quality_queue_limit`.

**`Statistics.close_day` (T9, לידיעה)** — לפני חישוב ממוצעים: `update_length_area(480)` לכל תור. לעובד שעדיין משרת ב-480 מוסיפים `480 − service_start_time` לזמן העבודה **בלי** `finish_serving`, כדי שהמכשיר יישאר אצלו לסיווג ולדקות התיקון והחסימה.

## 2. התאמת T3 ל-T4 (נדרשת בתוך T6)

הקוד של T3 ב-`main` (`03_sampling/sampling_algorithms.md`) נכון מתמטית, אבל המבנה שלו שונה מהחלטות 25 ו-32:

| ב-T3 היום | לפי T4 | למה זה חשוב |
|---|---|---|
| פונקציות חופשיות שמקבלות `random_source` | מתודות של `SamplingAlgorithms` עם `self.random_source` | החלטה 25 |
| מחרוזות (`"speaker"`, `"complex"`) | ערכי Enum (`DeviceType`, `RepairRoute`) | החלטה 32 |
| פרמטרים כתובים בקוד, למשל 0.12 ו-0.20 ב-`sample_inspection_failure`, והסתברויות המסלול ב-`sample_repair_route` | נקראים מ-`self.config` | **חבילות ו ו-ז משנות בדיוק את הערכים האלה.** בלי השינוי אי אפשר לממש אותן באמצעות פרמטרים |
| דוגמי משך לא מקבלים מכשיר | **דוגם לכל תחנה שמקבל `device`** ומפעיל את המכפילים: 0.6 לתיקון חוזר (`failed_inspections_count == 1`), ו-0.8 לתיקון קצר במצב מהיר, גם בחוזר | החלטה 31. הדוגמים הבסיסיים של T3 נשארים כמו שהם, והשכבה החדשה עוטפת אותם |

המתמטיקה לא משתנה. זה שינוי של צורה בלבד.

## 3. תיעוד T4 שכדאי לעדכן (OQ-12)

1. החלטה 33 קיימת רק ב-`CLASS_DESIGN.md` ולא ביומן T4. היומן עדיין מציג `Simulation.close_day`.
2. בהנחה 23 ב-`CLASS_DESIGN.md` כתוב "CRC" במקום CRN.
3. מספר ההנחות: 25 ביומן, 26 ב-`CLASS_DESIGN.md`.
4. טבלת החלטה 30: חסרות הקשתות העצמיות, השורות של `PrivateArrivalEvent` ו-`StoreBoxArrivalEvent`, ומי מתזמן את `IntakePatienceExpiryEvent` (התשובה: `PrivateArrivalEvent`, בכל הגעה).
5. להוסיף את השדה `Technician.repairs_before_break` ואת הפרמטר `sampling_algorithms` בבנאי של `Simulation`.

## 4. שאלה פתוחה לקבוצה

מי מיזג את `t3-sampling` ל-`main` (PR #2, ‏11.12), והאם זה היה גם אישור הבדיקה של S4 ל-T3?

</div>
