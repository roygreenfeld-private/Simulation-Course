# Sampler 12: packing duration (normal conditioned on positive, Box-Muller)

Owner: S3 | Reviewer: S4 | Task: T3

Status: drafted

All samplers draw only from U(0,1) via `random.random()` (through one `random.Random(seed)` instance), as required by the project.

---

<div dir="rtl">

## 12. משך אריזה

משך האריזה מתפלג נורמלית עם תוחלת $\mu = 2.5$ וסטיית תקן $\sigma = 0.5$, בתנאי שהערך חיובי: אם נדגם ערך שאינו חיובי, דוגמים מחדש. אסור להחליף אותו באפס או בקבוע קטן.

לנורמלית אין פונקציה מצטברת בצורה סגורה, ולכן אי אפשר להשתמש בטרנספורם ההופכי. נדגום בשיטת Box-Muller, שמייצרת משתנה נורמלי תקני $Z \sim N(0,1)$ משני מספרים אחידים, ואז נעביר אותו ל-$N(\mu, \sigma^2)$.

### מעבר מנורמלית תקנית לנורמלית כללית

אם $Z = \dfrac{X - \mu}{\sigma}$ אז $X = \sigma Z + \mu$. כלומר, מכפילים בסטיית התקן ומוסיפים את התוחלת.

### האלגוריתם

1. דוגמים $u_1, u_2 \sim \text{Unif}(0,1)$ בלתי תלויים.
2. מחשבים $z = \sqrt{-2\ln(1-u_1)}\cdot\cos(2\pi u_2)$.
3. מחשבים $x = \sigma z + \mu = 0.5z + 2.5$.
4. אם $x > 0$, מחזירים $x$. אחרת חוזרים לשלב 1 ודוגמים מחדש.

ב-Box-Muller כותבים בדרך כלל $\ln(u_1)$. כאן כתוב $\ln(1-u_1)$, כי `random.random()` יכול להחזיר 0 ו-$\ln(0)$ לא מוגדר. $1-u_1$ מתפלג אחיד בדיוק כמו $u_1$, ולכן התוצאה זהה.

### בדיקת שפיות

לנורמלית אין קצוות סופיים, ולכן בודקים נקודות אחרות:

- $u_1 = 0$ נותן $z = 0$, כלומר $x = \mu = 2.5$, מרכז ההתפלגות.
- כש-$u_1 \to 1$, $\ln(1-u_1) \to -\infty$ ו-$|z| \to \infty$. זה מתאים לנורמלית, שאינה חסומה.
- $u_2$ ו-$u_2 + 0.5$ נותנים $z$ באותו גודל ובסימן הפוך, כי $\cos(\theta + \pi) = -\cos\theta$. זה מתאים לסימטריה של $N(0,1)$.
- הדגימה החוזרת מבטיחה $x > 0$ תמיד. ההסתברות לדחייה היא $P(X \le 0) = P(Z \le -5)$, כ-$3 \cdot 10^{-7}$, כלומר כמעט אף פעם.

### הנחות מימוש

- הדגימה מתבצעת בתחילת האריזה, ודגימה חוזרת (אחרי דחייה) משתמשת בשני מספרים אחידים חדשים.
- מכל זוג $(u_1, u_2)$ משתמשים רק בערך שמחושב עם $\cos$, כמו באלגוריתם שנלמד. הערך עם $\sin$ נזרק. זה פשוט יותר, ועולה שתי קריאות ל-$U(0,1)$ בכל ניסיון.
- הערך הלא חיובי נזרק לגמרי, ולא מוחלף באפס, כפי שדורשות ההנחיות.

### קוד

</div>

```python
import math

def sample_normal_positive(random_source, mean, standard_deviation):
    """Box-Muller for a normal variable, resampled until the value is positive."""
    while True:
        u1 = random_source.random()                                  # U in [0, 1)
        u2 = random_source.random()
        z = math.sqrt(-2 * math.log(1 - u1)) * math.cos(2 * math.pi * u2)
        x = standard_deviation * z + mean
        if x > 0:
            return x
        # otherwise discard x and sample a new pair

def sample_packing_duration(random_source):
    """Packing duration: N(2.5, 0.5) conditioned on being positive."""
    return sample_normal_positive(random_source, 2.5, 0.5)
```
