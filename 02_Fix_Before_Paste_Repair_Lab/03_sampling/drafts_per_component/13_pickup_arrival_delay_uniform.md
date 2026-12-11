# Sampler 13: customer arrival delay for pickup (continuous uniform)

Owner: S3 | Reviewer: S4 | Task: T3

Status: drafted

All samplers draw only from U(0,1) via `random.random()` (through one `random.Random(seed)` instance), as required by the project.

---

<div dir="rtl">

## 13. זמן הגעת לקוח לאיסוף

בסיום האריזה של מכשיר פרטי נשלחת הודעה ללקוח. הלקוח מגיע לאיסוף אחרי זמן שמתפלג אחיד רציף בין 10 ל-25 דקות: $X \sim U(10, 25)$.

הפונקציה המצטברת של התפלגות אחידה הפיכה בצורה אנליטית, ולכן נדגום בטרנספורם ההופכי.

### גזירה

הצפיפות היא $f(x) = \dfrac{1}{25-10} = \dfrac{1}{15}$ עבור $10 \le x \le 25$, ולכן הפונקציה המצטברת היא:

$$F(x) = \int_{10}^x \frac{1}{15}\,dt = \frac{x-10}{15}, \qquad 10 \le x \le 25$$

נשווה ל-$u$ ונחלץ את $x$:

$$\frac{x-10}{15} = u \;\Longrightarrow\; x - 10 = 15u \;\Longrightarrow\; x = 15u + 10 = F^{-1}(u)$$

### האלגוריתם

1. דוגמים $u \sim \text{Unif}(0,1)$.
2. מחזירים $X = 15u + 10$.

### בדיקת שפיות

- $u = 0$: $x = 10$, תחילת התחום.
- $u \to 1$: $x \to 25$, סוף התחום.
- $F$ עולה, ולכן בין הקצוות $10 \le x \le 25$ תמיד, כלומר $x$ נמצא בתחום שבו $f$ חיובית.

### הנחות מימוש

- הדגימה מתבצעת פעם אחת לכל מכשיר פרטי, ב-`PackingEndEvent`, ברגע שהאריזה מסתיימת ונשלחת ההודעה. זמן ההגעה לאיסוף הוא רגע סיום האריזה ועוד הערך שנדגם.
- זמן החזרה אחרי עזיבה (30 דקות) הוא קבוע ולא נדגם, ולכן הדוגם הזה לא נקרא שוב כשהלקוח חוזר.

### קוד

</div>

```python
def sample_pickup_arrival_delay(random_source):
    """Inverse transform for U(10, 25): x = u * (b - a) + a with a = 10, b = 25."""
    u = random_source.random()           # U in [0, 1)
    return 15 * u + 10
```
