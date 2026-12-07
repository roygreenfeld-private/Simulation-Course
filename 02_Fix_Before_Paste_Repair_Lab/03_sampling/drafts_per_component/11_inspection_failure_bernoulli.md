# Sampler 11: failure in a quality inspection (Bernoulli)

Owner: S3 | Reviewer: S4 | Task: T3

Status: drafted

All samplers draw only from U(0,1) via `random.random()` (through one `random.Random(seed)` instance), as required by the project.

---

<div dir="rtl">

## 11. כישלון בבדיקת איכות

בסוף כל בדיקה המכשיר נכשל בהסתברות $p$ ועובר בהסתברות $1-p$. ההסתברות תלויה במספר הבדיקה ובמסלול התיקון:

| בדיקה | מסלול | הסתברות כישלון |
|---|---|---|
| ראשונה | קצר | 0.12 |
| ראשונה | מורכב | 0.20 |
| שנייה | כל המסלולים | 0.05 |

זה משתנה ברנולי: $X = 1$ (נכשל) בהסתברות $p$, ו-$X = 0$ (עבר) בהסתברות $1-p$. נדגום בטרנספורם ההופכי הבדיד, עם שני דליים:

| דלי | אורך | תוצאה |
|---|---|---|
| $[0, p)$ | $p$ | נכשל |
| $[p, 1)$ | $1-p$ | עבר |

### האלגוריתם

1. קובעים את $p$ לפי מספר הבדיקה והמסלול: בבדיקה ראשונה $0.12$ במסלול קצר ו-$0.20$ במסלול מורכב, ובבדיקה שנייה $0.05$.
2. דוגמים $u \sim \text{Unif}(0,1)$.
3. אם $u < p$, המכשיר נכשל. אחרת הוא עבר.

### בדיקת שפיות

- בכל מקרה בטבלה $p \in (0,1)$ ו-$p + (1-p) = 1$, ולכן שני הדליים מכסים את $[0,1)$ ושתי התוצאות אפשריות.
- בגבול: $u = p$ נותן "עבר", כי הגבול העליון של דלי לא כלול בו. לדוגמה, בבדיקה שנייה $u = 0.05$ עובר.

### הנחות מימוש

- ההכרעה נדגמת בסיום כל בדיקה, ב-`QualityCheckEndEvent`, בדגימה חדשה ובלתי תלויה במשך הבדיקה.
- כישלון בבדיקה הראשונה מחזיר את המכשיר פעם אחת לסוף תור התיקון באותו מסלול. כישלון בבדיקה השנייה מסיים את הטיפול במיחזור.

### קוד

</div>

```python
def sample_inspection_failure(random_source, inspection_number, route):
    """Bernoulli by inverse transform: returns True if the device fails the inspection."""
    if inspection_number == 1:
        if route == "short":
            failure_probability = 0.12
        else:                            # complex route
            failure_probability = 0.20
    else:                                # second inspection, all routes
        failure_probability = 0.05
    u = random_source.random()           # U in [0, 1)
    if u < failure_probability:          # bucket [0, p)
        return True                      # failed
    else:                                # bucket [p, 1)
        return False                     # passed
```
