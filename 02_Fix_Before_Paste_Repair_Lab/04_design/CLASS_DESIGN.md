Owner: S4 | Reviewer: S1 | Task: T4

Status: ready for review (Student 1)

Class diagram: `diagram_sources/` here, published canvas https://claude.ai/artifact/986nRHCybjticoPDPV9o3Z

# CLASS_DESIGN: תכנון מחלקות (T4)

קבוצה 59, סימולציית מעבדת התיקונים "פיקס לפני הפסט". מקור ההחלטות המלא והנימוקים: `claude/T4_decisions_log.md` (Projects). התרשים: `diagram_sources/canvas_project` וה-canvas שפורסם (קישור ב-`README.md`).

## 0. תרשימי המחלקות
התרשים הכללי (שמות מחלקות בלבד):

![Overview](diagrams/1_overview_class_names.png)

תרשימים מפורטים (שדות, שיטות ויחסים):

![Part A](diagrams/2_part_A_engine.png)

![Part B](diagrams/3_part_B_resources_entities.png)

![Part C](diagrams/4_part_C_events.png)

## 1. עקרונות
- **המנוע** (שעון, לוח אירועים, לולאה ראשית) יושב ב-`Simulation` ו-`Event` בלבד. **הלוגיקה העסקית** (תחנות, עובדים, חסימה, הפסקות, כספים) יושבת במחלקות הדומיין ובאירועים.
- רק `Simulation.run_until_day_end` משנה את `current_time`.
- ירושה רק כשיש הבדל התנהגות אמיתי (`Technician`, אירועים). הבדלי נתונים הם שדות (`Station.station_name`, `Device.source`).
- חבילות שיפור הן שינוי ערכים ב-`Config`, בלי שכפול קוד.

## 2. כרטיסי CRC (אחריות במשפט אחד)

| מחלקה | אחריות אחת | משתפת פעולה עם |
|---|---|---|
| `Event` | יודעת מתי היא מתרחשת, באיזו עדיפות, ואיך מטפלים בה (`process_event`). | `Simulation` |
| `ServiceEndEvent` | כותבת פעם אחת את שלבי סיום השירות המשותפים לכל התחנות (שיטת תבנית). | `Station`, `Worker` |
| `IntakeEndEvent`, `DiagnosisEndEvent`, `RepairEndEvent`, `QualityCheckEndEvent`, `PackingEndEvent`, `PickupServiceEndEvent` | כל אחת מעבירה את המכשיר לשלב הבא אחרי הסיום של התחנה שלה. | `Station`, `Device` |
| `TechnicianBreakEndEvent` | מסיימת הפסקה של טכנאי ומחזירה אותו לעבודה. | `Technician`, `Station` |
| `PrivateArrivalEvent`, `StoreBoxArrivalEvent`, `PickupArrivalEvent` | יוצרות או מכניסות מכשירים לתור הנכון בזמן הגעה. | `Device`, `Customer`, `Station` |
| `IntakePatienceExpiryEvent`, `PickupPatienceExpiryEvent` | מטפלות בפקיעת סבלנות (נטישה בקליטה, עזיבה וחזרה באיסוף). | `WaitingQueue`, `Customer` |
| `ShipmentDepartureEvent` | מוציאה משלוח ומסווגת את המכשירים שהועמסו. | `Shipment` |
| `Station` | מנהלת תור ועובדים של שלב אחד, ומתחילה שירות כשיש עובד פנוי. | `Worker`, `WaitingQueue` |
| `Worker` | יודע אם הוא פנוי, איזה מכשיר הוא מחזיק וכמה זמן עבד. | `Station` |
| `Technician` | עובד שסופר תיקונים ויוצא להפסקה אחרי כל 6. | `Station` |
| `WaitingQueue` | שומרת מכשירים ממתינים לפי סדר, מגבלת מקום ושטח אורך התור. | `Station`, `Shipment` |
| `Shipment` | יודעת מי ממתין למשלוח ומעמיסה עד 8 יחידות עם דילוג. | `WaitingQueue` |
| `Device` | מחזיקה עובדות על מכשיר אחד: מקור, סוג, מסלול, זמנים וסיווג סופי. | `Customer` |
| `Customer` | מחזיק את סבלנות הקליטה ומספר הביקור הנוכחי באיסוף. | `Device` |
| `Config` | מחזיקה את כל פרמטרי המעבדה ויוצרת עותק משונה לחבילה. | כולם קוראים ממנה |
| `SamplingAlgorithms` | מייצרת מספרים אקראיים מ-U(0,1) בלבד. | `Simulation` |
| `Statistics` | סוגרת את היום ומחשבת מדדים של הרצה אחת. | `Device`, `Station` |
| `Simulation` | מריצה יום אחד: שעון, לוח אירועים ובניית המעבדה. | כולם |
| `Experiment` | מריצה רפליקציות, מחשבת מספר הרצות ומשווה בין חבילות. | `Simulation`, `Statistics` |

Enums (סוג נתונים, לא מחלקות עם התנהגות): `DeviceSource`, `DeviceType`, `RepairRoute`, `FinalStatus`.

## 3. יחסים

| מקור | יעד | סוג | ריבוי (מקור / יעד) |
|---|---|---|---|
| `Experiment` | `Config` | קשר | 1 / 1 |
| `Experiment` | `Simulation` | קשר | 1 / 0..* |
| `Experiment` | `Statistics` | קשר | 1 / 0..* |
| `Config` | `Simulation` | קשר | 1 / 1 |
| `Simulation` | `SamplingAlgorithms` | הרכבה | 1 / 1 |
| `Simulation` | `Statistics` | הרכבה | 1 / 1 |
| `Simulation` | `Station` | הרכבה | 1 / 7 |
| `Simulation` | `Shipment` | הרכבה | 1 / 1 |
| `Simulation` | `Device` | הרכבה | 1 / 0..* |
| `Simulation` | `Event` (לוח אירועים) | הרכבה | 1 / 0..* |
| `Station` | `Worker` | הרכבה | 1 / 1..* |
| `Station` | `WaitingQueue` | הרכבה | 1 / 1 |
| `Shipment` | `WaitingQueue` | הרכבה | 1 / 1 |
| `WaitingQueue` | `Device` | קשר | 0..1 / 0..* |
| `Worker` | `Device` | קשר | 0..1 / 0..1 |
| `Device` | `Customer` | הרכבה | 1 / 0..1 |
| `Technician` | `Worker` | הורשה | |
| `ServiceEndEvent`, 7 אירועים אחרים | `Event` | הורשה | |
| ששת אירועי סיום השירות | `ServiceEndEvent` | הורשה | |
| `ServiceEndEvent` | `Station`, `Worker` | קשר | 1 / 0..* |

## 4. החלטה 33 (נוספה אחרי החלטה 32)
1. **סגירת היום עוברת מ-`Simulation` ל-`Statistics.close_day(devices, stations, day_end_time)`.** `Simulation` נשארת מנוע בלבד: אין בה חישוב דקות תיקון, חסימה, שטח תור או נצילות. `run_until_day_end` מסיימת את הלולאה וקוראת ל-`statistics.close_day`.
2. **`Config.create_modified_copy(changes)`** מחזירה `Config` חדש עם ערכים שהוחלפו (למשל `workers_per_station`). `Experiment` מקבל `Config` אחד לכל חבילה. הקוד לא משוכפל, ו-`Config` הבסיס לא משתנה.
3. **התחנות והתורים נבנים ב-`Simulation.prepare_day()`** באמצעות `build_stations()`, לפי `Config` (תוקן אחרי T8: לא בבנאי, ראו סעיף 4א פריט 7 ו-T4 סעיף 34 פריט 15). כך האחריות לבנייה יושבת במקום אחד, והחלפת `Config` מספיקה כדי לקבל מעבדה אחרת.
- **למה (OOP):** אחריות אחת לכל מחלקה, והפרדה בין המנוע ללוגיקה העסקית (קריטריון ההשלמה של T4). מה שנדחה: `close_day` ב-`Simulation` (לוגיקה עסקית במנוע), ו-`Config` ללא דרך ליצירת וריאנט (נטייה לשכפל קוד לכל חבילה).

## 4א. עדכוני מימוש (T6 ו-T7, 17.12.2026)
הפירוט המלא ביומן T4, סעיף 34. כאן הסטיות שמשפיעות על כרטיסי ה-CRC:
1. **`Technician`:** שדה `repairs_before_break` (הסף להפסקה, מ-`Config`), כי `needs_break()` בלי פרמטרים.
2. **`Event`:** שיטה `describe_subject()`, ו-`__repr__` מציג תחנה, עובד ומכשיר. לצורך trace בלבד.
3. **`Device`:** `delivery_deadline(config)`, `is_late(delivery_time, config)` ו-`revenue(config)` מקבלות `config`, כי למכשיר אין גישה אליו.
4. **`Simulation`:** מקבלת מילון `event_classes` (שם → מחלקת אירוע) ופרמטר אופציונלי `sampling_algorithms`, ומוסיפה `prepare_day()`, `get_event_class(name)`, `print_trace()` ו-`check_invariants()`.
5. **גופי `Station.admit_device`, `start_next_service`, `release_worker` ו-`Technician.take_break_if_needed`** נכתבו ב-T6.
6. **`Shipment` (T8):** השדה `waiting_queue` (במקום `waiting_devices`), `add_packed_device(device, current_time)` ו-`load_next_shipment(current_time)`. `Simulation.build_shipment()` בונה אותה, ו-`prepare_day()` קוראת לה אחרי `build_stations()`.
7. **`Simulation.prepare_day()`** בונה את התחנות, את `Shipment` ואת האירועים הראשונים. סעיף 4.3 לעיל, שכתב שהתחנות נבנות בבנאי, הוחלף בכך.
8. **`event_classes`:** 14 מפתחות ו-13 מחלקות אירוע (`short_repair` ו-`complex_repair` חולקים את `RepairEndEvent`). `IntakePatienceExpiryEvent` רשומה במפתח `intake_patience_expiry`, וכל האירועים יוצרים אירועים אחרים דרך `get_event_class`. המילון נבנה ב-`event_registry.all_event_classes()`.
9. **`Simulation.check_blocked_technician_rule`:** מתג ציבורי (ברירת מחדל `True`) לאינווריאנט "טכנאי חסום קיים רק כשתור הבדיקה מלא". הוא נכבה רק בבדיקות שמשתמשות באירוע בדיקת איכות מדומה.

## 5. שאלות מכוונות ותשובות
1. **למה `Device` ו-`Customer` נפרדות, ומה קורה אם נאחד?**
   - המכשיר הוא הישות שזורמת במערכת: הוא נכנס לתורים, מקבל הכנסה וקנסות. הלקוח קיים רק אצל מכשיר פרטי, ומחזיק סבלנות וביקורים.
   - באיחוד, שדות הסבלנות והביקור היו ריקים אצל כל מכשירי החנויות ("שדה זמני"), וכל קוד שנוגע בלקוח היה צריך תנאי מיוחד לחנות. בנפרד, `Device.customer` פשוט ריק למכשיר של חנות. (החלטות 2, 21, 22)
2. **מי מחזיק את התור, ומי מחליט איזה מכשיר הבא?**
   - `Station` מחזיקה אובייקט `WaitingQueue`, והוא קובע את הסדר (שליפה מהראש, הוספה לסוף, מגבלת מקום). `Station.start_next_service` שולפת את המכשיר הבא ומתחילה שירות כשיש עובד פנוי.
   - התור מוזרק לתחנה מבחוץ, ולכן אפשר להחליף אותו (למשל בחבילה ח) בלי לשנות את התחנה. (החלטות 17, 19)
3. **איך חבילות ממומשות בלי לשכפל קוד?**
   - כל חבילה היא `Config` שונה: `Config.create_modified_copy(changes)` מחליפה כמה ערכים (עובדים לפי תחנה, מגבלת תור, שעות משלוח, הסתברויות כישלון). `Experiment` מריץ `Simulation` לכל `Config`.
   - המחלקות עצמן לא יודעות שיש חבילות. הן קוראות את הפרמטרים מ-`Config`. (החלטות 23, 33)

## 6. שאלות הגנה ותשובות
1. **למה החלוקה הזו, ומה ישתנה עם עובד נוסף?**
   - לכל מחלקה אחריות אחת: `Station` מנהלת שלב, `Worker` ו-`Technician` מייצגים עובד, `WaitingQueue` מנהלת סדר, `Device` מחזיקה עובדות, `Simulation` היא מנוע, `Statistics` מחשבת מדדים. הבדלי נתונים הם שדות, והבדל התנהגות אמיתי (הפסקות) הוא ירושה.
   - עם עובד נוסף משתנה ערך אחד ב-`Config.workers_per_station` (למשל תיקון קצר מ-2 ל-3). אף מחלקה לא משתנה: `Station` מקבלת רשימת עובדים, ובוחרת את העובד הפנוי בעל המספר הנמוך. זה בדיוק מה שחבילות א-ב עושות. (החלטות 16, 18, 23)
2. **מה תפקידה של מחלקת הבסיס `Event`?**
   - היא מגדירה את החוזה המשותף: `event_time`, `same_time_priority`, `creation_order`, `process_event(simulation)` והשוואה `__lt__` לפי `(זמן, עדיפות, סדר יצירה)`. לוח האירועים הוא `heapq` של אובייקטים מסוג `Event`.
   - `Simulation` שולפת את האירוע הבא וקוראת `process_event` בלי לדעת איזה אירוע זה (פולימורפיזם). כל תת-מחלקה כותבת את הלוגיקה שלה, ואירוע חדש לא מחייב לשנות את הלולאה הראשית. (החלטות 9, 28, 29)

## 7. הנחות מימוש (לתא "הנחות מימוש" בדוח)
1. רשימת סוגי האירועים נגזרה על ידינו מהתהליך. ה-PDF לא מגדיר אותה.
2. העברות והתחלות שירות מיידיות מתבצעות בתוך הטיפול באירוע ולא כאירוע נפרד. ה-PDF מציג אותן כשלב בסדר הטיפול, וזו פרשנות שלנו.
3. שחרור טכנאי חסום מתבצע בתוך האירוע שמפנה מקום בתור הבדיקה. ה-PDF לא קובע זאת.
4. סיום תיקון הוא אירוע אחד לשני המסלולים (קצר ומורכב).
5. הגעה לאיסוף וחזרה לאיסוף הן אירוע אחד, וכל הגעה יוצרת ביקור חדש עם `visit_token` חדש.
6. סוג התחנה הוא שדה ולא תת-מחלקה, כי ההתנהגות זהה וההבדלים הם בנתונים. הבדלי העובדים (הפסקות, מונה תיקונים) בטיפול `Technician`, והחסימה ב-`RepairEndEvent`.
7. כל תחנה מקבלת בעת יצירתה את מחלקת אירוע הסיום ואת פונקציית הדגימה שלה.
8. רק עובדי שתי תחנות התיקון הם `Technician`. טכנאי בהפסקה אינו פנוי דרך דריסת `is_free()`, וההפסקה נשמרת בשדה נפרד כדי להבדיל אותה משירות וחסימה.
9. אם נבחר בחבילה ח: "דחוף" הוא מכשיר של לקוח פרטי דחוף, ומכשיר של חנות נחשב רגיל. ה-PDF מגדיר דחיפות ללקוחות פרטיים בלבד.
10. הדחיפות נשמרת במכשיר (`is_urgent`) וזמן החסימה ב-`blocked_minutes`, כי המכשיר הוא הישות הזורמת, ולמכשיר של חנות אין לקוח.
11. לקוח מזוהה לפי האובייקט עצמו. הקשר חד-כיווני (`Device.customer`), וביקורים ישנים מתבטלים לפי `current_visit_token`.
12. כל פרמטרי המעבדה במחלקת נתונים אחת (`Config`), ומספר העובדים כמילון לפי שם תחנה. חבילות הן שינוי ערכים ב-`Config`. מספר הרצות ו-seed שייכים ל-`Experiment`.
13. `Shipment` מחזיקה `WaitingQueue` ומחזירה את המכשירים שהועמסו. הסיווג וההכנסה נקבעים באירוע היציאה.
14. כל הדגימות מ-U(0,1) דרך `random.Random(seed)` משלו לכל הרצה, ולא דרך המחולל הגלובלי. כך ההרצות בלתי תלויות ואפשר לשחזר הרצה לפי seed.
15. מדדי הרצה מחושבים בסוף היום ממצב המכשירים (מקור אמת אחד). דקות תיקון וחסימה של מכשיר שעדיין בתיקון או חסום ב-480 נספרות עד 480. החריג: ממוצעים בזמן (אורך תור, נצילות).
16. לכל סוג אירוע מחלקה משלו (13 מחלקות מ-`Event`, ששת סיומי השירות דרך `ServiceEndEvent`).
17. בשוויון בהגעות, לקוח פרטי לפני ארגז חנות (כמו ב-PDF): עדיפות 1 מול 2.
18. אירוע פקיעת סבלנות ישן נשאר בלוח, ובזמן הטיפול בודקים מצב (האם המכשיר עדיין בתור, והאם הביקור נוכחי). אין מחיקה ואין דגל ביטול.
19. שני סיומי שירות באותה דקה באותה תחנה כמעט לא קורים (משכים רציפים), ולכן אין כלל נפרד מעבר ל-`creation_order`.
20. טכנאי שמחזיק מכשיר שסיים תיקון חסום עד שהמכשיר עובר לתור הבדיקה. זמן החסימה נמדד מסיום התיקון ועד השחרור, ובסגירה עד 480.
21. רק `run_until_day_end` משנה את `current_time`. פונקציות הטיפול רק קוראות אותו.
22. אין אירוע סוף יום. הסגירה (`Statistics.close_day`) נקראת אחרי עיבוד כל האירועים עד 480 כולל.
23. השוואת חבילות ב-Welch על הרצות בלתי תלויות: לכל חבילה `base_random_seed` בטווח שאינו נחפף. אין CRN ולכן אין paired-t.
24. ממוצע אורך תור ונצילות נצברים ב-`WaitingQueue` וב-`Worker` לפי `Area += Height · (t_now − t_last)`, ומעודכנים לפני שינוי המצב. `total_busy_minutes` של טכנאי כולל גם זמן חסימה.
25. סוגי המכשיר, המקור, המסלול והסיווג הסופי הם `Enum`. מכשיר שלא הושלם הוא `NOT_COMPLETED`, והקנס (50 ₪) נקבע לפי `started_service_station_names`.
26. (חדשה, החלטה 33) סגירת היום ב-`Statistics`, `Config.create_modified_copy` ליצירת חבילה, ובניית התחנות (בוצעה ב-`prepare_day`, לא בבנאי).

הנחות 1-3 ו-23 דורשות אישור מול הפורום או מול T5 לפני ההגשה.
