# Sampler 4: repair route (Bernoulli that depends on device type)

Owner: S3 | Reviewer: S4 | Task: T3

Status: drafted

All samplers draw only from U(0,1) via `random.random()` (through one `random.Random(seed)` instance), as required by the project.

---

<div dir="rtl">

## 4. מסלול התיקון

בסוף האבחון קובעים אם המכשיר עובר לתיקון קצר או לתיקון מורכב. ההסתברות למסלול מורכב תלויה בסוג המכשיר, שכבר נקבע בהגעה:

| סוג | $P(\text{מורכב})$ |
|---|---|
| רמקול | 0.25 |
| מקרן | 0.50 |
| מצלמה | 0.40 |

זה משתנה ברנולי שההסתברות שלו תלויה בסוג: $X = 1$ (מורכב) בהסתברות $p$, ו-$X = 0$ (קצר) בהסתברות $1-p$. נדגום בטרנספורם ההופכי הבדיד, עם שני דליים:

| דלי | אורך | מסלול |
|---|---|---|
| $[0, p)$ | $p$ | מורכב |
| $[p, 1)$ | $1-p$ | קצר |

### האלגוריתם

1. לפי סוג המכשיר קובעים את $p$: רמקול $0.25$, מקרן $0.50$, מצלמה $0.40$.
2. דוגמים $u \sim \text{Unif}(0,1)$.
3. אם $u < p$, מחזירים מסלול מורכב. אחרת מחזירים מסלול קצר.

### בדיקת שפיות

- בכל סוג $p + (1-p) = 1$ ו-$p \in (0,1)$, ולכן שני הדליים מכסים את $[0,1)$ ושני המסלולים אפשריים.
- בגבול: $u = p$ נותן מסלול קצר, כי הגבול העליון של דלי לא כלול בו. לדוגמה, ברמקול $u = 0.25$ נותן קצר.
- בדיקה משולבת עם סוג המכשיר: $P(\text{מורכב}) = 0.5 \cdot 0.25 + 0.25 \cdot 0.50 + 0.25 \cdot 0.40 = 0.35$.

### הנחות מימוש

- הדגימה מתבצעת פעם אחת, בסוף האבחון (ב-`DiagnosisEndEvent`), ולא בהגעה, כפי שמופיע בהנחיות.
- סוג המכשיר נקרא מהשדה `device_type` של `Device`. כאן הסוג נתון ולכן אין צורך לדגום אותו שוב.
- ההסתברות למסלול מורכב לא תלויה במקור המכשיר (פרטי או חנות) ולא בסוג השירות (דחוף או רגיל).
- המסלול נשאר קבוע. אחרי כישלון בבדיקה המכשיר חוזר לאותו מסלול.

### קוד

</div>

```python
def sample_repair_route(random_source, device_type):
    """Bernoulli whose parameter depends on the device type: returns "complex" or "short"."""
    if device_type == "speaker":
        complex_probability = 0.25
    elif device_type == "projector":
        complex_probability = 0.50
    else:                                # camera
        complex_probability = 0.40
    u = random_source.random()           # U in [0, 1)
    if u < complex_probability:          # bucket [0, p)
        return "complex"
    else:                                # bucket [p, 1)
        return "short"
```
