# Sampler 6: intake service time (continuous uniform)

Owner: S3 | Reviewer: S4 | Task: T3

Status: drafted

All samplers draw only from U(0,1) via `random.random()` (through one `random.Random(seed)` instance), as required by the project.

---

<div dir="rtl">

## 6. משך קליטה

משך השירות בקליטה מתפלג אחיד רציף בין 1 ל-3 דקות: $X \sim U(1, 3)$. אותה התפלגות חלה על כל מכשיר, פרטי או מחנות, ועל שני הפקידים.

הפונקציה המצטברת של התפלגות אחידה פשוטה והפיכה בצורה אנליטית, ולכן נדגום בטרנספורם ההופכי.

### גזירה

הצפיפות היא $f(x) = \dfrac{1}{3-1} = \dfrac{1}{2}$ עבור $1 \le x \le 3$, ולכן הפונקציה המצטברת היא:

$$F(x) = \int_1^x \frac{1}{2}\,dt = \frac{x-1}{2}, \qquad 1 \le x \le 3$$

נשווה ל-$u$ ונחלץ את $x$:

$$\frac{x-1}{2} = u \;\Longrightarrow\; x - 1 = 2u \;\Longrightarrow\; x = 2u + 1 = F^{-1}(u)$$

### האלגוריתם

1. דוגמים $u \sim \text{Unif}(0,1)$.
2. מחזירים $X = 2u + 1$.

### בדיקת שפיות

- $u = 0$: $x = 1$, תחילת התחום.
- $u \to 1$: $x \to 3$, סוף התחום.
- $F$ עולה, ולכן בין הקצוות $1 \le x \le 3$ תמיד, כלומר $x$ נמצא בתחום שבו $f$ חיובית.

### הנחות מימוש

- הדגימה מתבצעת בתחילת השירות, ולא בהגעה, כך שכל מכשיר מקבל משך חדש בכל פעם שהוא מתחיל קליטה.
- אין תלות בין משכי הקליטה של מכשירים שונים, גם אם הגיעו באותו ארגז.

### קוד

</div>

```python
def sample_intake_duration(random_source):
    """Inverse transform for U(1, 3): x = u * (b - a) + a with a = 1, b = 3."""
    u = random_source.random()           # U in [0, 1)
    return 2 * u + 1
```
