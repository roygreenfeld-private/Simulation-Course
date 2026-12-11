# Sampler 2: urgent or regular customer (Bernoulli)

Owner: S3 | Reviewer: S4 | Task: T3

Status: drafted

All samplers draw only from U(0,1) via `random.random()` (through one `random.Random(seed)` instance), as required by the project.

---

<div dir="rtl">

## 2. לקוח דחוף או רגיל

כל לקוח פרטי בוחר שירות דחוף בהסתברות $p$, ושירות רגיל בהסתברות $1-p$. ההסתברות תלויה במספר הקבוצה: $r = 59 \bmod 20 = 19$, ולכן

$$p = 0.20 + 0.005 \cdot r = 0.20 + 0.005 \cdot 19 = 0.295$$

זה משתנה ברנולי: $X = 1$ (דחוף) בהסתברות $p$ ו-$X = 0$ (רגיל) בהסתברות $1-p$. נדגום אותו בטרנספורם ההופכי הבדיד: מחלקים את הקטע $[0,1)$ לשני דליים באורכים שווים להסתברויות, והערך שמוחזר נקבע לפי הדלי ש-$u$ נפל בו.

| דלי | אורך | ערך |
|---|---|---|
| $[0, p)$ | $p$ | $X = 1$ |
| $[p, 1)$ | $1-p$ | $X = 0$ |

### האלגוריתם

1. דוגמים $u \sim \text{Unif}(0,1)$.
2. אם $u < p$, מחזירים $X = 1$. אחרת מחזירים $X = 0$.

### בדיקת שפיות

- ההסתברויות מסתכמות ל-1 ($p + (1-p) = 1$), ולכן שני הדליים מכסים את $[0,1)$ בלי חורים ובלי חפיפות. אורך הדלי של $X = 1$ הוא $p$, כלומר $P(X=1) = p$.
- בגבול: $u = p$ נותן $X = 0$, כי הגבול העליון של דלי לא כלול בו.

### הנחות מימוש

- הדוגם מקבל את $p$ כפרמטר. את הערך 0.295 מחשבים פעם אחת מתוך מספר הקבוצה.
- הדוגם נקרא ב-`PrivateArrivalEvent` בעת יצירת המכשיר, ו-$X = 1$ נשמר בשדה `is_urgent` של `Device`.

### קוד

</div>

```python
def sample_event_happens(random_source, probability):
    """Inverse transform for a Bernoulli variable: True with the given probability."""
    u = random_source.random()           # U in [0, 1)
    if u < probability:                  # bucket [0, p)
        return True                      # X = 1
    else:                                # bucket [p, 1)
        return False                     # X = 0
```
