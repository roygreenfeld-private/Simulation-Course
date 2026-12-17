<div dir="rtl">

# T8: פסאודו-קוד האירועים של תחנות 5–7 והמשלוח

המסמך מתאר את המימוש ב-`src/events_stations_5_7.py` ו-`src/shipment.py`. הוא נשען על תרשימי הטיפול T5_3 (סיום בדיקת איכות) ו-T5_4 (יציאת משלוח), והבודק משווה ביניהם לקוד.

## 1. עדיפויות באותה דקה (החלטה 28)

| עדיפות | אירוע |
|---|---|
| 0 | סיום שירות (בדיקה, אריזה, מסירה), סיום הפסקה |
| 1 | הגעה לקליטה, הגעה או חזרה לאיסוף |
| 2 | הגעת ארגז חנות |
| 3 | פקיעת סבלנות באיסוף |
| 4 | יציאת משלוח |

הנימוק: אריזה שנגמרת בדיוק ב-60 נכנסת למשלוח של 60 (0 לפני 4), ולקוח שהשירות שלו יכול להתחיל בדיוק כשהסבלנות פוקעת נשאר (0 ו-1 לפני 3).

## 2. `QualityCheckEndEvent` (תרשים T5_3)

```
hand_over_device(device):
    n = failed_inspections_count + 1            # 1 או 2; מחוץ לטווח: שגיאה
    failed = sample_inspection_failure(n, device.repair_route)
    if not failed:  packing.admit_device(device); return True
    failed_inspections_count += 1               # לפני הכניסה לתור התיקון (גורם 0.6)
    if count == 1:  repair_station_of(device).admit_device(device)   # סוף התור
    else:           final_status = FAILED       # כישלון שני: מיחזור מיידי
    return True

after_service_end():                            # הבודק כבר התחיל את הבא
    while quality queue is not full:
        t = חסום עם (repair_end_time, serial) מינימלי, בשתי תחנות התיקון יחד
        if none: break
        device.blocked_minutes += now - repair_end_time
        quality.admit_device(device)
        repair_station.release_worker(t)        # הפסקה או תיקון הבא
```

## 3. `PackingEndEvent`

```
hand_over_device(device):
    packing_end_time = now
    if private:  schedule PickupArrival(now + U(10,25))
    else:        shipment.add_packed_device(device, now)
    return True
```

## 4. איסוף (תחנה 7)

```
PickupArrival(device):                          # עדיפות 1
    token = customer.start_new_pickup_visit()
    schedule PickupPatienceExpiry(now + 15, device, token)
    pickup.admit_device(device)                 # פקיד פנוי מתחיל מיד

PickupServiceEnd.hand_over_device(device):      # עדיפות 0
    classify_as_delivered(device)               # DELIVERED או DELIVERED_LATE
    return True

PickupPatienceExpiry(device, token):            # עדיפות 3
    if token is not current: return             # ביקור ישן
    if not pickup.queue.remove_device(device): return   # השירות כבר התחיל
    schedule PickupArrival(now + 30, device)    # בלי קנס
```

## 5. `ShipmentDepartureEvent` (תרשים T5_4) ו-`Shipment`

```
ShipmentDeparture:                              # עדיפות 4
    for device in shipment.load_next_shipment(now): classify_as_delivered(device)

Shipment.load_next_shipment(now):
    remaining = 8
    for device in sorted(queue, key=(packing_end_time, serial)):
        if remaining == 0: break
        if units(device) <= remaining: remove from queue; load; remaining -= units
        # אחרת: מדלגים, המכשיר שומר על מקומו
    return loaded                               # אפשר רשימה ריקה
```

## 6. מה בכוונה לא נעשה כאן

- סגירת היום (מכשירים שנשארו: `NOT_COMPLETED`, קנסות, שטחי תור) שייכת ל-T9. ראו סעיף 4 בדוח.
- אין שחרור או התחלת עבודה מדקה 480: זה נאכף ב-`Station.start_next_service`.

</div>
