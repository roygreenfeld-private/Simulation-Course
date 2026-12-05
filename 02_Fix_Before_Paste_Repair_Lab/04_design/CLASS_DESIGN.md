Owner: S4 | Reviewer: S1 | Task: T4

Status: ready for review (Student 1)

Class diagram: `diagram_sources/` here, published canvas https://claude.ai/artifact/986nRHCybjticoPDPV9o3Z

# CLASS_DESIGN: תכנון מחלקות (T4)

קבוצה 59, סימולציית מעבדת התיקונים "פיקס לפני הפסט". מקור ההחלטות המלא והנימוקים: `claude/T4_decisions_log.md` (Projects). התרשים: `diagram_sources/canvas_project` וה-canvas שפורסם (קישור ב-`README.md`).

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
3. **התחנות והתורים נבנים בבנאי של `Simulation`** באמצעות `build_stations()`, לפי `Config`. כך האחריות לבנייה יושבת במקום אחד, והחלפת `Config` מספיקה כדי לקבל מעבדה אחרת.
- **למה (OOP):** אחריות אחת לכל מחלקה, והפרדה בין המנוע ללוגיקה העסקית (קריטריון ההשלמה של T4). מה שנדחה: `close_day` ב-`Simulation` (לוגיקה עסקית במנוע), ו-`Config` ללא דרך ליצירת וריאנט (נטייה לשכפל קוד לכל חבילה).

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
