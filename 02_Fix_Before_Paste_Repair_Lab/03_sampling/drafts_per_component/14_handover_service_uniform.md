# Sampler 14: handover service time (continuous uniform)

Owner: S3 | Reviewer: S4 | Task: T3

Status: drafted

All samplers draw only from U(0,1) via `random.random()` (through one `random.Random(seed)` instance), as required by the project.

---

<div dir="rtl">

## 14. משך מסירה ללקוח פרטי

משך השירות אצל פקיד המסירה מתפלג אחיד רציף בין 1 ל-2.5 דקות: $X \sim U(1, 2.5)$.

הפונקציה המצטברת של התפלגות אחידה הפיכה בצורה אנליטית, ולכן נדגום בטרנספורם ההופכי.

### גזירה

הצפיפות היא $f(x) = \dfrac{1}{2.5-1} = \dfrac{1}{1.5}$ עבור $1 \le x \le 2.5$, ולכן הפונקציה המצטברת היא:

$$F(x) = \int_1^x \frac{1}{1.5}\,dt = \frac{x-1}{1.5}, \qquad 1 \le x \le 2.5$$

נשווה ל-$u$ ונחלץ את $x$:

$$\frac{x-1}{1.5} = u \;\Longrightarrow\; x - 1 = 1.5u \;\Longrightarrow\; x = 1.5u + 1 = F^{-1}(u)$$

### האלגוריתם

1. דוגמים $u \sim \text{Unif}(0,1)$.
2. מחזירים $X = 1.5u + 1$.

### בדיקת שפיות

- $u = 0$: $x = 1$, תחילת התחום.
- $u \to 1$: $x \to 2.5$, סוף התחום.
- $F$ עולה, ולכן בין הקצוות $1 \le x \le 2.5$ תמיד, כלומר $x$ נמצא בתחום שבו $f$ חיובית.

### הנחות מימוש

- הדגימה מתבצעת בתחילת השירות, ולכן כל מסירה מקבלת משך חדש ובלתי תלוי.
- לקוח שהתחיל שירות לא עוזב, והמסירה מושלמת בסיום המשך שנדגם.

### קוד

</div>

```python
def sample_pickup_service_duration(random_source):
    """Inverse transform for U(1, 2.5): x = u * (b - a) + a with a = 1, b = 2.5."""
    u = random_source.random()           # U in [0, 1)
    return 1.5 * u + 1
```
