# Sampler 1: private customer inter-arrival times (exponential)

Owner: S3 | Reviewer: S4 | Task: T3

Status: drafted

All samplers draw only from U(0,1) via `random.random()` (through one `random.Random(seed)` instance), as required by the project.

---

<div dir="rtl">

## 1. זמן בין הגעות של לקוחות פרטיים

זמן בין הגעות של לקוחות פרטיים מתפלג מעריכית, אבל התוחלת תלויה בשעה ביום:

| מקטע (דקות) | תוחלת $1/\lambda$ | קצב $\lambda$ |
|---|---|---|
| $[0, 120)$ | 4 | $1/4$ |
| $[120, 300)$ | 3 | $1/3$ |
| $[300, 420)$ | 5 | $1/5$ |

הפונקציה המצטברת של ההתפלגות המעריכית הפיכה בצורה אנליטית, ולכן נדגום בשיטת הטרנספורם ההופכי. זו גם השיטה היעילה ביותר, כי היא צריכה מספר אקראי אחד בלבד.

### גזירה

הצפיפות היא $f(x) = \lambda e^{-\lambda x}$ עבור $x \ge 0$, ולכן הפונקציה המצטברת היא:

$$F(x) = \int_0^x \lambda e^{-\lambda t}\,dt = 1 - e^{-\lambda x}$$

נשווה ל-$u$ ונחלץ את $x$:

$$1 - e^{-\lambda x} = u \;\Longrightarrow\; e^{-\lambda x} = 1-u \;\Longrightarrow\; x = -\frac{\ln(1-u)}{\lambda} = F^{-1}(u)$$

### האלגוריתם

1. דוגמים $U \sim \text{Unif}(0,1)$.
2. מחזירים $X = -\dfrac{\ln(1-U)}{\lambda}$.

בקוד הפרמטר הוא התוחלת $m = 1/\lambda$, ולכן $X = -m \cdot \ln(1-U)$.

אפשר גם לכתוב $-\ln(u)/\lambda$, כי $1-u$ מתפלג אחיד בדיוק כמו $u$. אבל `random.random()` יכול להחזיר 0, ו-$\ln(0)$ לא מוגדר, ולכן משאירים $1-u$.

### בדיקת שפיות

מציבים את קצוות $u$:

- $u = 0$: $x = -\ln(1)/\lambda = 0$, תחילת התחום.
- $u \to 1$: $\ln(1-u) \to -\infty$, ולכן $x \to \infty$.
- בין הקצוות $\ln(1-u) \le 0$, ולכן $x \ge 0$ תמיד, כלומר $x$ נמצא בתחום שבו $f$ חיובית. ערך שלילי היה מראה על טעות.

הבדיקה לא תלויה ב-$\lambda$, ולכן היא מתקיימת בשלושת המקטעים.

### דגימת ההגעה הבאה

בפועל צריך לדגום את זמן ההגעה הבאה ולא רק את ההפרש, כי התוחלת תלויה במקטע שבו נמצאים. הפונקציה מקבלת את הזמן הנוכחי $t$ ומחזירה את זמן ההגעה הבאה:

1. מוצאים את המקטע שבו נמצא $t$, עם סוף המקטע $e$ והתוחלת $m$ שלו.
2. דוגמים $X$ מעריכית עם תוחלת $m$, ומחשבים $c = t + X$.
3. אם $c < e$, מחזירים $c$.
4. אחרת מבטלים את ההגעה שנדגמה, מגדירים $t = e$ וחוזרים לשלב 1 עם המקטע הבא. אם $e = 420$ אין עוד הגעות, והפונקציה לא מחזירה זמן.

מותר לבטל ולדגום מחדש כי למעריכית אין זיכרון: מה שקרה לפני הגבול לא משפיע על מה שאחריו.

בדיקת שפיות: הזמן שמוחזר תמיד גדול מ-$t$ וקטן מסוף המקטע שבו נדגם, ולכן $t < c < e \le 420$. אחרי ביטול, הדגימה מתחילה מהגבול עצמו, ולכן ההגעה הבאה גדולה מהגבול.

### הנחות מימוש

- כשאין עוד הגעות הפונקציה מחזירה `None`, ו-`PrivateArrivalEvent` מתזמן הגעה הבאה רק אם הוחזר זמן.
- ההגעה הראשונה נדגמת מ-$t = 0$.

### קוד

</div>

```python
import math

def sample_exponential(random_source, mean):
    """Inverse transform for an exponential variable: X = -mean * ln(1-U)."""
    u = random_source.random()              # U in [0, 1)
    return -mean * math.log(1.0 - u)        # 1-U is in (0, 1], so the log is defined

def sample_next_private_arrival_time(random_source, current_time):
    """Next private arrival time after current_time, or None if there are no more arrivals."""
    segments = [(120, 4), (300, 3), (420, 5)]   # (segment end time, mean inter-arrival time)
    search_start_time = current_time
    for segment_end_time, mean_inter_arrival_time in segments:
        if search_start_time >= segment_end_time:
            continue                             # this segment is already behind us
        candidate_arrival_time = search_start_time + sample_exponential(
            random_source, mean_inter_arrival_time)
        if candidate_arrival_time < segment_end_time:
            return candidate_arrival_time
        search_start_time = segment_end_time     # cancel the sample and restart from the boundary
    return None                                  # reached 420: no more arrivals
```
