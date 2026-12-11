# Sampler 10: quality check duration f_Q (piecewise inverse transform)

Owner: S3 | Reviewer: S4 | Task: T3

Status: drafted

All samplers draw only from U(0,1) via `random.random()` (through one `random.Random(seed)` instance), as required by the project.

---

<div dir="rtl">

## 10. משך בדיקת איכות

משך בדיקת האיכות מתפלג לפי צפיפות בשלושה קטעים:

$$f_Q(t) = \begin{cases} \dfrac{3(t-2)^2}{16} & 2 \le t < 4 \\[2mm] \dfrac{1}{8} & 4 \le t < 6 \\[2mm] \dfrac{10-t}{32} & 6 \le t \le 10 \\[2mm] 0 & \text{otherwise} \end{cases}$$

נדגום בטרנספורם הופכי מקוטע: נחשב את הפונקציה המצטברת $F$ בכל קטע, ונפתור את $F(t) = u$ בכל קטע בנפרד.

### שטחי הקטעים

נוודא שהשטח הכולל הוא 1:

| קטע | חישוב | שטח |
|---|---|---|
| $[2, 4)$ | $\displaystyle\int_2^4 \frac{3(s-2)^2}{16}\,ds = \frac{2^3}{16}$ | $\dfrac{1}{2}$ |
| $[4, 6)$ | $\displaystyle\int_4^6 \frac{1}{8}\,ds = \frac{2}{8}$ | $\dfrac{1}{4}$ |
| $[6, 10]$ | $\displaystyle\int_6^{10} \frac{10-s}{32}\,ds = \frac{1}{64}\cdot 4^2$ | $\dfrac{1}{4}$ |

הסכום הוא $\dfrac{1}{2} + \dfrac{1}{4} + \dfrac{1}{4} = 1$.

### הפונקציה המצטברת

בכל קטע $F$ מתחילה מהשטח שכבר נצבר בקטעים הקודמים.

**קטע 1**, $2 \le t < 4$:

$$F(t) = \int_2^t \frac{3(s-2)^2}{16}\,ds = \frac{(t-2)^3}{16}$$

בסוף הקטע $F(4) = \dfrac{1}{2}$.

**קטע 2**, $4 \le t < 6$:

$$F(t) = \frac{1}{2} + \int_4^t \frac{1}{8}\,ds = \frac{1}{2} + \frac{t-4}{8}$$

בסוף הקטע $F(6) = \dfrac{1}{2} + \dfrac{1}{4} = \dfrac{3}{4}$.

**קטע 3**, $6 \le t \le 10$:

$$F(t) = \frac{3}{4} + \int_6^t \frac{10-s}{32}\,ds = \frac{3}{4} + \frac{1}{64}\left(16 - (10-t)^2\right) = 1 - \frac{(10-t)^2}{64}$$

בסוף הקטע $F(10) = 1$, כפי שצריך.

לכל קטע של $t$ יש קטע מתאים של $u$, לפי ערכי $F$ בגבולות:

| קטע של $t$ | קטע של $u$ |
|---|---|
| $[2, 4)$ | $[0, \tfrac{1}{2})$ |
| $[4, 6)$ | $[\tfrac{1}{2}, \tfrac{3}{4})$ |
| $[6, 10]$ | $[\tfrac{3}{4}, 1)$ |

### הפונקציה ההופכית

**קטע 1**, $0 \le u < \tfrac{1}{2}$:

$$\frac{(t-2)^3}{16} = u \;\Longrightarrow\; (t-2)^3 = 16u = 8 \cdot 2u \;\Longrightarrow\; t = 2 + 2\sqrt[3]{2u}$$

**קטע 2**, $\tfrac{1}{2} \le u < \tfrac{3}{4}$:

$$\frac{1}{2} + \frac{t-4}{8} = u \;\Longrightarrow\; t = 4 + 8\left(u - \frac{1}{2}\right) = 8u$$

**קטע 3**, $\tfrac{3}{4} \le u \le 1$:

$$1 - \frac{(10-t)^2}{64} = u \;\Longrightarrow\; (10-t)^2 = 64(1-u) \;\Longrightarrow\; t = 10 \pm 8\sqrt{1-u}$$

נבדוק את הקצוות של $u$ כדי לדעת איזה שורש נשאר:

| שורש | $u = \tfrac{3}{4}$ | $u = 1$ | תוצאה |
|---|---|---|---|
| $t = 10 - 8\sqrt{1-u}$ | $6$ | $10$ | נשאר, כי מגיע בדיוק לגבולות הקטע |
| $t = 10 + 8\sqrt{1-u}$ | $14$ | $10$ | נפסל, כי יוצא מחוץ ל-$[6, 10]$ |

### האלגוריתם

1. דוגמים $u \sim \text{Unif}(0,1)$.
2. אם $u < \tfrac{1}{2}$, מחזירים $t = 2 + 2\sqrt[3]{2u}$.
3. אחרת, אם $u < \tfrac{3}{4}$, מחזירים $t = 8u$.
4. אחרת מחזירים $t = 10 - 8\sqrt{1-u}$.

מספיקה קריאה אחת ל-$U(0,1)$.

### בדיקת שפיות

- $u = 0$ נותן $t = 2$, ו-$u \to 1$ נותן $t \to 10$, כלומר קצוות התחום.
- בגבולות הקטעים שתי הנוסחאות נותנות אותו ערך: ב-$u = \tfrac{1}{2}$ שני הקטעים הראשונים נותנים $t = 4$, וב-$u = \tfrac{3}{4}$ שני הקטעים האחרונים נותנים $t = 6$. לכן אין קפיצה.
- בכל קטע $t$ נשאר בתוך הקטע שלו, ולכן תמיד $2 \le t \le 10$.
- $F(10) = 1$, כלומר השטח הכולל שווה 1.

### הנחות מימוש

- הדגימה מתבצעת בתחילת כל בדיקה. בדיקה חוזרת (אחרי כישלון ראשון) דוגמת ערך חדש מאותה צפיפות, ללא תלות בבדיקה הראשונה.
- ההתפלגות זהה לכל המכשירים ולשני המסלולים, ולא מושפעת מחבילות השיפור.
- הזמן שמכשיר מחכה בתור או נחסם אצל טכנאי אינו חלק מהדגימה, ונמדד בנפרד.

### קוד

</div>

```python
import math

def sample_quality_inspection_duration(random_source):
    """Piecewise inverse transform for f_Q on [2, 10] (one U per sample)."""
    u = random_source.random()                       # U in [0, 1)
    if u < 0.5:                                      # segment 1: t in [2, 4)
        return 2 + 2 * (2 * u) ** (1 / 3)
    elif u < 0.75:                                   # segment 2: t in [4, 6)
        return 8 * u
    else:                                            # segment 3: t in [6, 10]
        return 10 - 8 * math.sqrt(1 - u)
```
