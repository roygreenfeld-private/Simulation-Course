# Sampler 9: complex repair duration (normal, fitted in T2, Box-Muller)

Owner: S3 | Reviewer: S4 | Task: T3

Status: drafted

All samplers draw only from U(0,1) via `random.random()` (through one `random.Random(seed)` instance), as required by the project.

---

<div dir="rtl">

## 9. משך תיקון מורכב

בהתאמת ההתפלגויות (T2) על 80 התצפיות של גיליון `Complex Repair Durations`, משך התיקון המורכב הותאם להתפלגות נורמלית עם $\mu = 21.624$ ו-$\sigma = 4.884$. מבחן חי-בריבוע (2.40 מול ערך קריטי 11.070) ומבחן KS (0.481 מול 0.895) לא דחו את ההתאמה ברמת מובהקות $0.05$.

לנורמלית אין פונקציה מצטברת בצורה סגורה, ולכן אי אפשר להשתמש בטרנספורם ההופכי. נדגום בשיטת Box-Muller, שמייצרת משתנה נורמלי תקני $Z \sim N(0,1)$ משני מספרים אחידים, ואז נעביר אותו ל-$N(\mu, \sigma^2)$.

### מעבר מנורמלית תקנית לנורמלית כללית

אם $Z = \dfrac{X - \mu}{\sigma}$ אז $X = \sigma Z + \mu$. כלומר, מכפילים בסטיית התקן ומוסיפים את התוחלת.

### האלגוריתם

1. דוגמים $u_1, u_2 \sim \text{Unif}(0,1)$ בלתי תלויים.
2. מחשבים $z = \sqrt{-2\ln(1-u_1)}\cdot\cos(2\pi u_2)$.
3. מחשבים $x = \sigma z + \mu = 4.884\,z + 21.624$.
4. אם $x > 0$, מחזירים $x$. אחרת חוזרים לשלב 1 ודוגמים מחדש.

כותבים $\ln(1-u_1)$ ולא $\ln(u_1)$, כי `random.random()` יכול להחזיר 0 ו-$\ln(0)$ לא מוגדר. $1-u_1$ מתפלג אחיד בדיוק כמו $u_1$, ולכן התוצאה זהה.

הבדיקה של חיוביות נדרשת רק כדי שהדוגם לא יחזיר זמן שלילי. כאן היא כמעט לא משפיעה, כי $\mu/\sigma \approx 4.43$.

### בדיקת שפיות

לנורמלית אין קצוות סופיים, ולכן בודקים נקודות אחרות:

- $u_1 = 0$ נותן $z = 0$, כלומר $x = \mu = 21.624$, מרכז ההתפלגות.
- כש-$u_1 \to 1$, $\ln(1-u_1) \to -\infty$ ו-$|z| \to \infty$. זה מתאים לנורמלית, שאינה חסומה.
- $u_2$ ו-$u_2 + 0.5$ נותנים $z$ באותו גודל ובסימן הפוך, כי $\cos(\theta + \pi) = -\cos\theta$. זה מתאים לסימטריה של $N(0,1)$.
- ההסתברות לדחייה היא $P(X \le 0) = P\!\left(Z \le -\dfrac{21.624}{4.884}\right) = P(Z \le -4.43)$, כ-$5 \cdot 10^{-6}$, כלומר כמעט אף פעם.

### הנחות מימוש

- הפרמטרים הם תוצאת ההתאמה מ-T2. $\sigma$ חושב עם $n-1$ כמו בטבלת KS (אמידת הנראות המרבית עם $n$ נותנת $4.853$, הפרש זניח).
- אם נדגם ערך לא חיובי, הוא נזרק ונדגם זוג חדש. לא מחליפים אותו באפס.
- מכל זוג $(u_1, u_2)$ משתמשים רק בערך שמחושב עם $\cos$. הערך עם $\sin$ נזרק.
- הדגימה מתבצעת בתחילת כל תיקון מורכב. משך תיקון חוזר הוא $0.6$ כפול דגימה חדשה, והכפלה זו מתבצעת מחוץ לדוגם.

### קוד

</div>

```python
# sample_normal_positive is the function defined in section 12
COMPLEX_REPAIR_MEAN = 21.624               # mu, from the T2 fit
COMPLEX_REPAIR_STANDARD_DEVIATION = 4.884  # sigma, from the T2 fit

def sample_complex_repair_duration(random_source):
    """Complex repair duration: N(21.624, 4.884), resampled until positive (Box-Muller)."""
    return sample_normal_positive(
        random_source, COMPLEX_REPAIR_MEAN, COMPLEX_REPAIR_STANDARD_DEVIATION)
```
