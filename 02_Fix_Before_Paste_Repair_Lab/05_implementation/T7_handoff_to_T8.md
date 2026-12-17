<div dir="rtl">

# מסירה מ-T7 ל-T8: מה קיים, מה T8 יכול להניח, ומה פתוח

מאת: S1 (T7) | אל: T8 (תחנות 5–7 ומשלוחים) | 17.12.2026 | מצב: T6 ו-T7 גמורים ב-`main` (302 בדיקות עוברות)

**המטרה:** שהשיחה על T8 תתחיל בלי לשחזר מה נעשה. T8 כותב את האירועים 8–13 (`QualityCheckEndEvent`, `PackingEndEvent`, `PickupArrivalEvent`, `PickupServiceEndEvent`, `PickupPatienceExpiryEvent`, `ShipmentDepartureEvent`) ואת `Shipment`.

**מקורות מחייבים:** `Project2027A.pdf` (עמ' 4–6), `claude/T4_decisions_log.md` (החלטות 11, 15, 24, 29, 30, 31, 34), `04_design/EVENT_SPECIFICATION.md`, והתרשימים `diagrams/final_T5/T5_3_quality_check_loop` ו-`T5_4_shipment_loop`. התרשימים קובעים. הקוד חייב להתאים להם.

## 1. מה כבר קיים ואפשר להסתמך עליו

| רכיב | קובץ | מה חשוב ל-T8 |
|---|---|---|
| `Station` | `src/station.py` | `admit_device(device, simulation)`, `start_next_service`, `release_worker`, `find_lowest_numbered_free_worker`. כל התחנות, כולל בדיקה, אריזה ואיסוף, כבר נבנות ב-`Simulation.build_stations` |
| `WaitingQueue` | `src/waiting_queue.py` | `add_device`, `take_next_device`, `remove_device` (מחזירה אמת/שקר), `is_full`, `is_empty`, `waiting_count`. `Shipment` אמורה להחזיק אחד, בלי מגבלה |
| `Worker`, `Technician` | `src/worker.py` | `is_blocked()` אמת כשהטכנאי מחזיק מכשיר שתיקונו הסתיים. `release_worker` של התחנה היא שמתחילה הפסקה |
| `ServiceEndEvent` | `src/event.py` | שיטת תבנית: `hand_over_device` (מחזירה `True`/`False`) ו-`after_service_end`. שגיאת סוג אם `hand_over_device` מחזירה ערך שאינו בוליאני |
| 7 האירועים של תחנות 1–4 | `src/events_stations_1_4.py` | `RepairEndEvent` כבר מכניס מכשיר לתור הבדיקה דרך `admit_device`, או נחסם |
| דוגמים | `src/sampling_algorithms.py` | `sample_inspection_failure(inspection_number, route)` (1 או 2), `sample_service_duration_at_quality_check/packing/pickup(device)`, `sample_pickup_arrival_delay()`, `sample_store_box_size` ועוד. הדוגמים של תחנות 5–7 מחוברים כבר לתחנות |
| `Device`, `Customer` | `src/device.py`, `src/customer.py` | `delivery_deadline(config)`, `is_late(delivery_time, config)`, `revenue(config)` מקבלות `config`. `Customer.start_new_pickup_visit()` ו-`is_current_visit(token)` |
| `Simulation` | `src/simulation.py` | `get_repair_station_for(device)`, `register_new_device`, `can_start_work_now()`, `get_event_class(name)`, `check_invariants()`, `trace`. `self.shipment = None` ממתין ל-T8 |
| `Event.__repr__` | `src/event.py` | ה-trace מציג תחנה, עובד ומכשיר (OQ-15 נסגרה) |

## 2. החוזה: מה `QualityCheckEndEvent` חייב לעשות (הנקודה הרגישה ביותר)

הוא המקום היחיד ש-T7 תלוי בו. מההחלטות 11 ו-30, ומתרשים T5_3:

1. **`hand_over_device`:** לפי `failed_inspections_count`:
   - בדיקה ראשונה (`0`): `sample_inspection_failure(1, route)`. כישלון: `failed_inspections_count = 1`, והמכשיר חוזר ל-`simulation.get_repair_station_for(device).admit_device(device, simulation)`, כלומר **לסוף** התור של אותו מסלול.
   - בדיקה שנייה (`1`): `sample_inspection_failure(2, route)` (0.05). כישלון: `failed_inspections_count = 2`, `final_status = FAILED`, ושום תחנה לא מקבלת אותו. אין מסלול שלישי.
   - הצלחה: `packing` של התחנה מקבלת אותו דרך `admit_device`.
   - מחזיר `True` (המכשיר תמיד עוזב את הבודק).
2. **`after_service_end` (שחרור טכנאים חסומים):** אחרי ש-`release_worker` של הבודק התחיל בדיקה הבאה ופינה מקום. כל עוד תור הבדיקה **לא מלא** ויש טכנאי חסום:
   - לבחור את הטכנאי שהמכשיר שלו סיים תיקון מוקדם יותר (`repair_end_time` נמוך), ובשוויון את בעל המספר הסידורי הנמוך של **המכשיר** (PDF עמ' 4).
   - `device.blocked_minutes += current_time − device.repair_end_time`.
   - להכניס את המכשיר לתור הבדיקה (`admit_device` של תחנת הבדיקה).
   - `release_worker` של תחנת התיקון של אותו טכנאי: זה שמתחיל **הפסקה** (אם המונה הגיע ל-6) או תיקון הבא. אסור לעקוף אותו.
   - לחזור על הלולאה, כי שחרור אחד יכול לפנות את הבא.
3. **הכלל `now < 480`:** `start_next_service` כבר בודקת אותו. מכשיר שנכנס לתור הבדיקה אחרי 480 נשאר שם, וזה תקין.

**הערה לגבי סדר הפעולות:** תרחיש ת-9 ב-`T7_test_scenarios.md` מתאר בדיוק את המצב הזה ואת התוצאה הצפויה, כולל הפסקה שמתחילה בשחרור (דקה 83) ושחרור שני (דקה 118). הוא נבדק מול מימוש זמני, והתוצאות זהות לחישוב ביד.

## 3. נקודות שדורשות החלטה בשיחת T8

| # | נושא | מה ידוע | הצעה |
|---|---|---|---|
| 1 | **מפתחות `event_classes` חסרים** | המנוע מכיר 11 מפתחות. `PickupArrivalEvent` ו-`PickupPatienceExpiryEvent` נוצרים מתוך אירועים אחרים (סיום אריזה, פקיעת סבלנות), ואין להם מפתח | להוסיף מפתחות `"pickup_arrival"` ו-`"pickup_patience_expiry"` ולתעד בסעיף 34 ביומן T4. כך האירועים נוצרים דרך `get_event_class`, כמו בכל T7 |
| 2 | **איפה נבנה `Shipment`** | `Simulation.shipment = None`. החלטה 33: תחנות נבנות ב-`build_stations`. לגבי `Shipment` לא נקבע | לבנות אותו ב-`prepare_day` אחרי `build_stations`, עם `Config` |
| 3 | **`Shipment` מול `WaitingQueue`** | החלטה 24: `Shipment` מחזיקה `WaitingQueue` ללא מגבלה, ומעמיסה עם דילוג | להשתמש בו כפי שהוא. מקרה ביקורת: מכשיר שסיים אריזה בדיוק ב-60 עדיין נכנס למשלוח של 60 |
| 4 | **שחרור חסומים כשהתור מלא ב-480** | תור מלא כשהבודק פנוי יכול לקרות רק ב-480 (A-18). אז אין בדיקה חדשה, ולכן אין שחרור | להסתפק בהערה בקוד. אין צורך בטיפול נוסף |
| 5 | **סיווג סופי בסגירה** | שייך ל-T9 (`Statistics.close_day`), אבל `ShipmentDepartureEvent` ו-`PickupServiceEndEvent` קובעים `DELIVERED` או `DELIVERED_LATE` בעצמם | לקבוע בכל אירוע לפי `device.is_late(now, config)`. אין בדיקה אחרת בסגירה |

## 4. מה צריך להחליף בבדיקות כשיש קוד אמיתי

1. ב-`tests/test_t7_scenarios.py` יש ארבע מחלקות ריקות: `EmptyQualityCheckEndEvent`, `EmptyPackingEndEvent`, `EmptyPickupServiceEndEvent`, `EmptyShipmentDepartureEvent`. להחליף את הריקות באמיתיות ב-`event_classes()` של הקובץ. 12 התרחישים הקיימים צריכים להמשיך לעבור, ובמיוחד ת-6 (טכנאי חסום).
2. ב-`tests/fake_sampling.py` להוסיף פרמטר **`inspection_failures`**: רשימה לפי סדר הבדיקות (`True` = כישלון), ברירת מחדל: אף בדיקה לא נכשלת. בלי זה `sample_inspection_failure` נשארת אקראית, ותרחישי הכישלון אינם דטרמיניסטיים.
3. לכתוב כבדיקות את **ת-9, ת-10א ות-10ב** (מפורטים ב-`T7_test_scenarios.md`, עם תוצאות חישוב ביד). זו התוצאה הצפויה של האירוע האמיתי.

## 5. מה לא ניתן לבדוק עד T9 (`Statistics.close_day`)

- ת-6, בסגירה: `blocked_minutes = 417` למכשיר 6, וזמן עבודה של הטכנאי `477`.
- ת-8, בסגירה: מכשירים 1–3 `NOT_COMPLETED` עם קנס 50, מכשיר 4 (חנות, הקליטה לא התחילה) `NOT_COMPLETED` בלי קנס. דקות תיקון מחויבות `79` ו-`39`.
- ריצת יום מלא עם `check_each_event=True` ו-`close_day(after_close=True)` על אירועי T8 ו-T9 האמיתיים. כרגע נבדקו 20 ימים עם אירועים ריקים של T8, וללא הפרת אינווריאנט.

## 6. מה T8 צריך לבדוק בעצמו (בנוסף)

- **אינווריאנט:** כל מכשיר בדיוק במקום אחד, גם אחרי כישלון (תיקון חוזר) ומיחזור. `check_each_event=True` כבר בודק את זה.
- **סדר העמסה:** מכשיר שלא נכנס שומר על מקומו, ולא מוחזר לסוף.
- **ביקור חדש בפקיעת סבלנות באיסוף:** אירוע ישן לא משפיע על ביקור חדש (`visit_token`).
- **עדיפויות:** `PickupArrivalEvent` 1, `PickupPatienceExpiryEvent` 3, `ShipmentDepartureEvent` 4, וסיומי שירות 0. הבדיקה הקיימת `test_priorities_match_decision_28` מכסה רק את אירועי T7, וכדאי להרחיב אותה.

## 7. מה נשאר ב-T7 עד שיש T8 ו-T9

| פריט | תלוי ב |
|---|---|
| הרצת ת-9, ת-10א, ת-10ב מול האירוע האמיתי | T8 |
| בדיקות הסגירה של ת-6 ושל ת-8 | T9 |
| יום מלא עם האירועים האמיתיים | T8 ו-T9 |
| בדיקת S2 ל-T7 | הקבוצה |

</div>
