# Distribution fitting (2 Excel sheets)

Owner: S2 | Reviewer: S3 | Task: T2

Status: draft ready for review

Deliverable: `T2_distribution_fitting.ipynb` (Colab notebook, Hebrew explanations, English code). The notebook reads `samples_for_simulation.xlsx` (no header row, 80 observations per sheet).

## Results (alpha = 0.05)

| Sheet | Chosen distribution | Chi-square (k=8) | KS (scaled) | Decision |
| --- | --- | --- | --- | --- |
| Assessment Duration | Exp(lambda = 0.2293), mean 4.361 | 5.20 vs 12.592 (df=6) | 0.786 vs 1.094 | do not reject H0 |
| Complex Repair Durations | Normal(mu = 21.624, sigma = 4.884) | 2.40 vs 11.070 (df=5) | 0.481 vs 0.895 | do not reject H0 |

## Decisions and assumptions

- alpha = 0.05 (not set by the guidelines; chosen by the group).
- Chi-square: k = 8 equal-probability bins (rule nPj >= 10 with n = 80), df = k - 1 - P. Results are the same for k = 5-8.
- KS: scaling and critical values from the course formula sheet (Exp with estimated lambda: 1.094; Normal with estimated mu and sigma: 0.895).
- sigma uses S(n) with n-1, as in the KS table and the official solution (the MLE with n gives 4.853; the difference is negligible).
- Chi-square critical values are taken from the table, with no `scipy` in the notebook.
- Open for T3: how to sample the Normal repair time if a non-positive value appears (resample, as in packing). mu / sigma is about 4.4, so this is very unlikely.
