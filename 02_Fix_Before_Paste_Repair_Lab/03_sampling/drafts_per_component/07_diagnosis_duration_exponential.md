# Sampler 7: diagnosis duration (exponential, fitted in T2)

Owner: S3 | Reviewer: S4 | Task: T3

Status: drafted

All samplers draw only from U(0,1) via `random.random()` (through one `random.Random(seed)` instance), as required by the project.

---

<div dir="rtl">

## 7. משך אבחון

בהתאמת ההתפלגויות (T2) על 80 התצפיות של גיליון `Assessment Duration`, משך האבחון הותאם להתפלגות מעריכית עם $\lambda = 0.2293$, כלומר תוחלת $1/\lambda = 4.361$ דקות. מבחן חי-בריבוע (5.20 מול ערך קריטי 12.592) ומבחן KS (0.786 מול 1.094) לא דחו את ההתאמה ברמת מובהקות $0.05$.

לפונקציה המצטברת של המעריכית יש הופכית אנליטית, ולכן נדגום בשיטת הטרנספורם ההופכי, עם מספר אקראי אחד בלבד לכל דגימה.

### גזירה

הצפיפות היא $f(x) = \lambda e^{-\lambda x}$ עבור $x \ge 0$, ולכן הפונקציה המצטברת היא:

$$F(x) = \int_0^x \lambda e^{-\lambda t}\,dt = 1 - e^{-\lambda x}$$

נשווה ל-$u$ ונחלץ את $x$:

$$1 - e^{-\lambda x} = u \;\Longrightarrow\; e^{-\lambda x} = 1-u \;\Longrightarrow\; x = -\frac{\ln(1-u)}{\lambda} = F^{-1}(u)$$

### האלגוריתם

1. דוגמים $U \sim \text{Unif}(0,1)$.
2. מחזירים $X = -\dfrac{\ln(1-U)}{\lambda}$.

בקוד הפרמטר הוא התוחלת $m = 1/\lambda = 4.361$, ולכן $X = -m \cdot \ln(1-U)$.

כותבים $\ln(1-u)$ ולא $\ln(u)$, כי `random.random()` יכול להחזיר 0 ו-$\ln(0)$ לא מוגדר. $1-u$ מתפלג אחיד בדיוק כמו $u$, ולכן התוצאה זהה.

### בדיקת שפיות

מציבים את קצוות $u$:

- $u = 0$: $x = -\ln(1)/\lambda = 0$, תחילת התחום.
- $u \to 1$: $\ln(1-u) \to -\infty$, ולכן $x \to \infty$.
- בין הקצוות $\ln(1-u) \le 0$, ולכן $x \ge 0$ תמיד, כלומר $x$ נמצא בתחום שבו $f$ חיובית.

כדי לבדוק שהפרמטר הוצב נכון: $u = 1 - e^{-1}$ נותן $x = 1/\lambda = 4.361$, כלומר התוחלת.

### הנחות מימוש

- הפרמטר הוא תוצאת ההתאמה מ-T2 (תוחלת $4.361$). אם ההתאמה תתעדכן, משנים רק את הקבוע.
- הדגימה מתבצעת פעם אחת לכל מכשיר, בתחילת האבחון שלו.

### קוד

</div>

```python
# sample_exponential is the function defined in section 1
DIAGNOSIS_MEAN_DURATION = 4.361      # 1 / lambda, from the T2 fit

def sample_diagnosis_duration(random_source):
    """Diagnosis duration: exponential with mean 4.361 (inverse transform)."""
    return sample_exponential(random_source, DIAGNOSIS_MEAN_DURATION)
```
