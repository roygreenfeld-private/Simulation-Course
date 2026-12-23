<div dir="rtl">

# T14: תאים למחברת (סעיף "חישוב מספר ההרצות")

מצב: 23.12.2026, שלב א (מוזג ל-`main`). תאי Markdown מוכנים להדבקה אחרי הסעיף "מימוש החלופות", ולפני "השוואה סטטיסטית". תאי הקוד נשענים על `run_planner.py` ועל `Experiment` של T13. **תא 5 דורש השלמת מספרים אחרי שלב ב.**

---

## תא 1 (Markdown): מטרה ושיטה

### חישוב מספר ההרצות

כל הרצה היא יום עצמאי אחד (מערכת מסתיימת, ללא זמן חימום), ולכן הרצות שונות הן דגימות בלתי תלויות. כדי לדעת כמה ימים להריץ, אנחנו קובעים דיוק רצוי לכל מדד, מריצים פיילוט של $n_0 = 20$ ימים ומחשבים כמה ימים נדרשים כדי להגיע אליו.

חצי רווח הסמך הוא $\delta = t\cdot s/\sqrt{n}$ ולכן הוא קטן כמו $1/\sqrt{n}$. הפיילוט נותן $\delta_0$. כדי להגיע ל-$\delta \le \beta$ נדרש $\delta_0\sqrt{n_0/N} \le \beta$, כלומר:

$$N \approx n_0\left(\frac{\delta_0}{\beta}\right)^2 \quad\text{(דיוק מוחלט)},\qquad N \approx n_0\left(\frac{\delta_0/|\bar{x}|}{\gamma'}\right)^2,\ \ \gamma'=\frac{\gamma}{1+\gamma}\quad\text{(דיוק יחסי)}$$

הנוסחה היא קירוב מסדר ראשון: $s$ ו-$t$ נלקחים מהפיילוט. לכן אחרי ההרצה בודקים את התנאי שוב, ואם הוא אינו מתקיים מחשבים תוספת ומריצים אותה.

## תא 2 (Markdown): הגדרות הדיוק ולמה

| מדד | יעד לממוצע של חלופה | יעד להפרש בין חלופות |
|---|---|---|
| רווח נטו יומי | מוחלט, $\beta = 100$ ₪ | מוחלט, 100 ₪ |
| שיעור מסירה בזמן | יחסי, $\gamma = 0.05$ | מוחלט, 0.02 |
| זמן חסימה כולל | יחסי, $\gamma = 0.05$ | מוחלט, 15 דקות |

לרווח הנקי הגדרנו דיוק מוחלט. הוא נמדד בשקלים, ולכן קל לקבוע מהו הפרש שמשנה החלטה: פחות מ-100 ₪ ליום (כ-0.7% מההכנסה היומית הממוצעת, 13,485 ₪) אינו משנה את ההמלצה. בנוסף, הוא אינו תלוי בגודל הממוצע, שבמצב הקיים קטן יחסית לסטיית התקן, ולכן דיוק יחסי רגיש אליו מאוד: לפי הפיילוט (ממוצע ‎−854 ₪) נדרשו 5,385 ימים, ולפי 890 ימים (ממוצע ‎−1,255 ₪) כ-1,640 ימים. דיוק מוחלט של 100 ₪ דורש 890 ימים. להפרשים בין חלופות כל היעדים מוחלטים, כי הפרש עשוי להיות קרוב לאפס, ואז דיוק יחסי אינו מוגדר היטב.

## תא 3 (Markdown): רמות המובהקות

אנחנו משתמשים בתיקון בונפרוני בשתי רמות שונות ($\alpha = 0.05$ כולל):

- **תכנון $N$ לחלופה אחת:** $K = 3$ מדדים, ולכן $\alpha_i = \alpha/3$.
- **השוואת חלופות (Welch):** $K = 3$ מדדים ו-$C$ השוואות (כל הזוגות, $C = J(J-1)/2$), ולכן $\alpha_i = \alpha/(K\cdot C)$. הקוונטיל מחושב כבר בשלב התכנון לפי $\alpha_i$ הזה, כדי שה-$N$ יספיק לרווחים שנציג בהשוואה.

ההשוואה בין החבילות עצמן נחוצה כי ההמלצה בוחרת בין חבילות ולא רק מול המצב הקיים. החלופות נדגמות עם seeds בלתי תלויים (בלי CRN), ולכן רווח הסמך להפרש הוא Welch: $\bar{X}_1-\bar{X}_2 \pm t_f\sqrt{S_1^2/N_1+S_2^2/N_2}$.

## תא 4 (קוד): תכנון והרצה של המצב הקיים

```python
import run_planner as rp
from experiment import METRIC_NAMES, Experiment, make_experiment
from config import Config

# level 1: plan N from the 20-day pilot of the current state
pilot = make_experiment(None, 0, "pilot")
pilot.run_initial_replications()
table, n_planned = pilot.compute_required_replications()

# run n_planned fresh days and check the precision again
check = Experiment("current state (check)", Config(), rp.PLANNER_CHECK_FIRST_SEED)
check.add_replications(n_planned)
alpha_i = rp.planning_alpha(rp.ALPHA, len(METRIC_NAMES))
for name, target in check.precision_targets().items():
    mean = check.mean_of(name)
    delta = rp.mean_half_width(check.values_of(name), alpha_i)
    extra = rp.next_batch_size(check.replication_count, mean, delta, target)
    print(f"{name}: N={table[name]['n_required']}, mean={mean:.3f}, delta={delta:.3f}, extra runs={extra}")

# why profit has an absolute target: days a relative target would need
profit = check.values_of("net daily profit")
n_relative = rp.required_runs(len(profit), check.mean_of("net daily profit"),
                              rp.mean_half_width(profit, alpha_i), ("relative", rp.GAMMA))
print(f"N={n_planned}, relative precision for profit would need N={n_relative}")

# level 2, indicative only: the current state against a second pilot of itself
other = Experiment("current state (second pilot)", Config(), rp.SECOND_PILOT_FIRST_SEED)
other.run_initial_replications()
comparison_table, comparison_n = pilot.plan_comparison_with(other, number_of_comparisons=3)
for name, row in comparison_table.items():
    print(f"{name}: delta={row['delta']:.3f}, N={row['n_required']}")
print(f"N per alternative for the comparison: {comparison_n}")
```

## תא 5 (Markdown): תוצאות המצב הקיים

**דיוק הממוצע של המצב הקיים:** פיילוט של 20 ימים נתן $N$ של 890 ימים לרווח, 106 לשיעור המסירה ו-353 לחסימה, ולכן לדיוק הממוצע נדרשים 890 ימים (המקסימום). אחרי 890 ימים חדשים התקבל: רווח נטו ‎−1,255 ₪ ($\delta = 81$ ₪, מתקיים $\delta \le 100$), שיעור מסירה בזמן 0.321 ($\delta/\bar{x} = 0.016 \le 0.0476$) וזמן חסימה 167 דקות ($\delta/\bar{x} = 0.028 \le 0.0476$). כל התנאים התקיימו ללא הרצות נוספות.

שימו לב: ממוצע הרווח המדויק (‎−1,255 ₪) שונה בכ-400 ₪ מהאומדן של 20 הימים (‎−854 ₪). האומדן היה בתוך רווח הסמך שלו (± 667), והפער ממחיש מדוע 20 ימים אינם מספיקים לרווח.

**890 אינו מספר ההרצות הסופי.** ה-$N$ הסופי הוא המקסימום מבין דיוק הממוצעים ודיוק ההפרשים בין החלופות. אומדן ראשוני להשוואה (המצב הקיים מול פיילוט שני של עצמו, $C = 3$) נתן 2,196 ימים, שנקבעים לפי הרווח.

**[להשלים אחרי שלב ב: טבלת $N$ לכל חבילה, וה-$N$ הסופי המשותף.]**

## תא 6 (Markdown): הנחות מימוש לסעיף זה

- הרצות הפיילוט אינן נכללות בהרצות הסופיות, כדי שה-$N$ שנקבע מהן לא יתערבב בתוצאה.
- הקוונטיל $t$ מחושב במדויק (גם לדרגות חופש לא שלמות של Welch), ולא באינטרפולציה בטבלה.
- $N$ זהה לכל החלופות (המקסימום), על אף ש-Welch מתיר מספרי הרצות שונים.
- לכל חלופה טווח seeds נפרד (פיילוט: $5000+1000j$; הרצות סופיות: $100{,}000\,(j+1)+i$), כדי להבטיח אי-תלות בין חלופות.

## שאלות הגנה

1. למה בחרתם בדיוק מוחלט לרווח נטו ולא בדיוק יחסי?
2. למה בונפרוני בשתי רמות, ומה ה-$\alpha_i$ בכל אחת?
3. למה $\gamma' = \gamma/(1+\gamma)$, ולא $\gamma$?
4. למה בודקים את התנאי שוב אחרי ההרצה, אם כבר חישבתם $N$?
5. למה Welch ולא paired-t עם CRN, ומה המחיר של ההחלטה?

</div>
