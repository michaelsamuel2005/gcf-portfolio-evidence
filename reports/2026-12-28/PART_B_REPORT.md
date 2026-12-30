# Part B: time from Board approval to first payment, download of 28 December 2026

> Independent practice project on the Green Climate Fund's public data. Not GCF's internal data and not an official assessment. The data was first published by the Green Climate Fund (https://www.greenclimate.fund). This project is not endorsed by the Green Climate Fund.

This page is written by `python -m gcf_portfolio.part_b`. Every number comes from the tables next to it (`part_b_*.csv`), and each sentence that states a finding is chosen by the numbers.

## The question

Do projects that cover more than one country wait longer for their first payment than projects in one country? And is there still a difference between projects that are alike in sector, size, access, safeguards risk, theme and approval period?

## Short answer

- **Projects in more than one country waited longer for their first payment.** The estimated median wait is 588 days (95% interval 504 to 662) against 386 days (343 to 419) for projects in one country. Log-rank test: p = 0.014, so a gap this large would be unusual if the two groups really waited equally long.
- **The gap is clear in the first year and not at three years.** Within 365 days of approval 23% of projects in more than one country had a first payment, against 47% of projects in one country (difference -24 percentage points, 95% interval -35 to -13, p < 0.001). Within 1,095 days it was 89% against 89% (p = 0.98).
- **Between projects that are otherwise alike, the difference is a first-year difference.** Holding sector, size, access, safeguards risk, theme and approval period constant, projects in more than one country received their first payment at 0.47 times the daily rate of one-country projects in days 1 to 365 (95% interval 0.28 to 0.79, p = 0.004) and at 1.21 times the rate from day 366 (0.84 to 1.74, p = 0.32). The two ratios differ (p = 0.002).
- **As one figure for the whole wait, the adjusted ratio is 0.85** (95% interval 0.63 to 1.16, p = 0.31); the check of that model says the ratio changes over time, so this single figure averages two different periods and should not be read alone (check: p = 0.026).
- **Among projects with more than one country, no clear link between the number of countries and the wait.** Rank correlation between number of countries and days to first payment: -0.22 (95% interval -0.43 to +0.02, p = 0.065, 73 paid projects). In the adjusted model, against one-country projects: 2 to 5 countries 0.61 (0.38 to 0.96); 6 to 10 countries 1.00 (0.65 to 1.53); 11 or more countries 1.52 (0.86 to 2.67).
- **Other characteristics that go with a different rate in the same model:** private sector (against public): 0.59 (0.42 to 0.82); international access entity (against direct access): 1.40 (1.06 to 1.85).

These are associations in public data, not effects of having more than one country. Projects were not assigned to the two groups at random, and the public data does not record everything that shapes the time to a first payment.

![With more than one country, fewer projects have a first payment within a year](figures/part_b_first_payment_curves.png)

## Data and definitions

- **Projects.** The download has 394 projects. The analysis uses the 378 whose status is Approved, Under Implementation or Completed: 282 in one country and 96 in more than one. Lapsed and discontinued projects are left out here and brought back in a check below.
- **Start of the wait.** The day of Board approval.
- **End of the wait.** The first payment: the earliest disbursement row with an amount above zero.
- **Cut-off.** 17 December 2026, the latest effective date among all disbursement rows of the download (never later than the day of the download). 320 projects had a first payment by then. The other 58 were still waiting and are counted as waiting for exactly as long as they had been observed (the longest for 2,980 days).
- **Characteristics.** Sector (public or private), size (micro or small, medium, large), access (direct or international entity), safeguards risk (low: Category C or I-3; medium: B or I-2; high: A or I-1), theme, and approval period (2015-2018, 2019-2021, 2022-2024, 2025 on).

| Status | Projects in the download | In the analysis | Paid | Still waiting |
| --- | --- | --- | --- | --- |
| Under Implementation | 347 | 347 | 311 | 36 |
| Approved | 22 | 22 | 0 | 22 |
| Lapsed | 10 | 0 | 0 | 0 |
| Completed | 9 | 9 | 9 | 0 |
| Discontinued | 6 | 0 | 0 | 0 |

## Why the projects still waiting must be counted

The median of the 320 finished waits is 403.5 days. That figure leaves out the 58 projects still waiting, so it is too low. The Kaplan-Meier estimate keeps each of them for as long as it was observed and gives a median of 419 days. All medians and shares below are Kaplan-Meier estimates unless they are called finished waits.

## 1. How long the two groups waited

|  | Projects | Paid | Still waiting | Median of finished waits (days) | Estimated median wait (days), 95% interval |
| --- | --- | --- | --- | --- | --- |
| All projects | 378 | 320 | 58 | 403.5 | 419 (396 to 473) |
| One country | 282 | 247 | 35 | 365 | 386 (343 to 419) |
| More than one country | 96 | 73 | 23 | 529 | 588 (504 to 662) |

|  | Paid within 365 days (95% interval) | Paid within 730 days (95% interval) | Paid within 1,095 days (95% interval) | Average wait within 1,095 days |
| --- | --- | --- | --- | --- |
| All projects | 41% (36% to 46%) | 76% (71% to 81%) | 89% (85% to 92%) | 505 days (standard error 17) |
| One country | 47% (41% to 53%) | 78% (73% to 83%) | 89% (85% to 93%) | 473 days (standard error 20) |
| More than one country | 23% (15% to 33%) | 70% (59% to 80%) | 89% (80% to 95%) | 604 days (standard error 32) |

The finished waits are not bell-shaped, in days or in log days (Shapiro-Wilk test on log days: W = 0.82, p < 0.001; skewness of days 1.63, of log days -2.09). The tests below therefore use ranks and the order of the payments, not means.

![In every approval period the median wait is longer with more than one country](figures/part_b_medians_by_period.png)

| Approval period | One country: projects | Estimated median wait (days), 95% interval | More than one country: projects | Estimated median wait (days), 95% interval |
| --- | --- | --- | --- | --- |
| 2015-2018 | 74 (73 paid) | 490.5 (410 to 634) | 15 (15 paid) | 662 (405 to 858) |
| 2019-2021 | 74 (73 paid) | 440 (344 to 532) | 22 (22 paid) | 595.5 (335 to 739) |
| 2022-2024 | 68 (63 paid) | 315 (265 to 362) | 28 (25 paid) | 635.5 (504 to 727) |
| 2025 on | 66 (38 paid) | 258 (211 to 375) | 31 (11 paid) | 428 (284 to 526) |

## 2. Is the difference more than chance?

| Test | Result (95% interval) | p |
| --- | --- | --- |
| Log-rank test | chi-square 6.08 on 1 degree of freedom | 0.014 |
| Gehan-Breslow test (generalised Wilcoxon rank test) | chi-square 14.43 on 1 degree of freedom | < 0.001 |
| Log-rank test within approval periods | chi-square 10.78 on 1 degree of freedom | 0.001 |
| Share paid within 365 days, more than one country minus one country | -24.2 percentage points (-35.1 to -13.4) | < 0.001 |
| Share paid within 730 days, more than one country minus one country | -8.8 percentage points (-20.4 to +2.8) | 0.14 |
| Share paid within 1,095 days, more than one country minus one country | -0.1 percentage points (-8.5 to +8.3) | 0.98 |
| Average wait within 1,095 days, more than one country minus one country | +130 days (+56 to +205) | < 0.001 |
| Mann-Whitney rank-sum test on finished waits of projects approved at least 1,095 days before the cut-off (231 projects) | chance that a project in more than one country waited longer: 0.61 (0.52 to 0.70); 0.50 would mean no difference | 0.012 |

The log-rank test weighs all days equally. The Gehan-Breslow test is the Wilcoxon rank-sum test extended to projects still waiting, and it weighs the early days more, when most projects are still waiting. With 320 payments, a comparison of these two groups would detect a daily rate about 30% lower (hazard ratio 0.70) eight times in ten; smaller differences can be missed.

## 3. Between projects that are otherwise alike

A Cox regression compares the daily rate of first payment between groups. A hazard ratio of 0.50 means half the daily rate, so a longer wait; 1.00 means no difference. Projects are compared within their approval period, so that no assumption is made about how the periods differ.

More than one country against one country, as one ratio for the whole wait:

| Model | Hazard ratio | 95% interval | p | Check that the ratio is steady over time: p |
| --- | --- | --- | --- | --- |
| No other characteristic held constant | 0.72 | 0.55 to 0.94 | 0.014 | < 0.001 |
| Within approval periods | 0.64 | 0.49 to 0.84 | 0.001 | < 0.001 |
| Within approval periods, holding sector, size, access, safeguards risk and theme constant | 0.85 | 0.63 to 1.16 | 0.31 | 0.026 |

A small p in the last column means the ratio is not steady over time (test of scaled Schoenfeld residuals against the rank of time). Where that is so, one ratio for the whole wait is an average of different periods, and the model below, which allows one ratio for days 1 to 365 and another from day 366, is the one to read. For the other terms of the adjusted model the same check gives no p below 0.05.

![Rate of first payment between projects that are otherwise alike](figures/part_b_hazard_ratios.png)

| Term | Hazard ratio | 95% interval | p |
| --- | --- | --- | --- |
| More than one country, days 1 to 365 after approval | 0.47 | 0.28 to 0.79 | 0.004 |
| More than one country, from day 366 | 1.21 | 0.84 to 1.74 | 0.32 |
| Private sector (against public) | 0.59 | 0.42 to 0.82 | 0.002 |
| Medium size (against micro or small) | 0.75 | 0.55 to 1.02 | 0.071 |
| Large size (against micro or small) | 0.71 | 0.47 to 1.08 | 0.11 |
| International access entity (against direct access) | 1.40 | 1.06 to 1.85 | 0.018 |
| Medium safeguards risk, Category B or I-2 (against low, Category C or I-3) | 0.89 | 0.65 to 1.23 | 0.48 |
| High safeguards risk, Category A or I-1 (against low, Category C or I-3) | 0.67 | 0.40 to 1.11 | 0.12 |
| Mitigation (against adaptation) | 1.06 | 0.76 to 1.49 | 0.72 |
| Cross-cutting (against adaptation) | 1.00 | 0.75 to 1.33 | 0.99 |

378 projects, 320 payments. For 49 payments the number of days is shared with another project; tied days are handled with Efron's method.

### Does the number of countries matter?

The same adjusted model with the projects in more than one country divided by their number of countries:

| Term | Hazard ratio | 95% interval | p |
| --- | --- | --- | --- |
| 2 to 5 countries (against one) | 0.61 | 0.38 to 0.96 | 0.031 |
| 6 to 10 countries (against one) | 1.00 | 0.65 to 1.53 | 1.00 |
| 11 or more countries (against one) | 1.52 | 0.86 to 2.67 | 0.15 |

### A second model as a check

Ordinary least squares on the log of days, for the 231 paid projects approved at least 1,095 days before the cut-off, with the same characteristics and a term for each approval year: projects in more than one country waited 1.34 times as long (95% interval 1.06 to 1.70, p = 0.016). 6 of the 237 projects of that age are still waiting and are not in this model, which is why it is a check and not the main result. R-squared 0.13; residuals close to a bell shape (Jarque-Bera p = 0.40); unequal spread tested with Breusch-Pagan (p = 0.048) and allowed for with robust (HC3) standard errors; largest variance inflation factor 2.3.

## 4. Rank correlations

| Spearman rank correlation of | rho | 95% interval | p | Projects | Caution |
| --- | --- | --- | --- | --- | --- |
| Days to first payment and number of countries, paid projects with more than one country | -0.22 | -0.43 to +0.02 | 0.065 | 73 |  |
| Days to first payment and GCF funding, paid projects | +0.16 | +0.06 to +0.27 | 0.003 | 320 |  |
| Days to first payment and approval day, paid projects | -0.44 | -0.53 to -0.34 | < 0.001 | 320 | biased towards a negative value: a recently approved project can only be among the paid ones if it was paid quickly |

## 5. Does the result depend on the choices made?

The adjusted model again, each time with one choice changed. Ratios are for more than one country against one country.

| Choice | Projects | Paid | Ratio in days 1 to 365 (95% interval) | Ratio from day 366 (95% interval) | One ratio for the whole wait (95% interval) |
| --- | --- | --- | --- | --- | --- |
| Main analysis | 378 | 320 | 0.47 (0.28 to 0.79) | 1.21 (0.84 to 1.74) | 0.85 (0.63 to 1.16) |
| Waiting counted up to the day of the download | 378 | 320 | 0.47 (0.28 to 0.79) | 1.20 (0.83 to 1.74) | 0.85 (0.62 to 1.16) |
| With lapsed and discontinued projects, counted as waiting | 394 | 321 | 0.51 (0.31 to 0.86) | 1.43 (0.99 to 2.05) | 0.97 (0.72 to 1.32) |
| Public-sector projects only | 292 | 260 | 0.36 (0.17 to 0.73) | 0.96 (0.59 to 1.54) | 0.67 (0.44 to 0.99) |
| Without simplified-approval (SAP) projects | 309 | 260 | 0.53 (0.31 to 0.92) | 1.13 (0.77 to 1.65) | 0.87 (0.63 to 1.20) |
| Also holding the kind of financing constant (grants only or not) | 378 | 320 | 0.51 (0.31 to 0.86) | 1.17 (0.81 to 1.70) | 0.87 (0.64 to 1.18) |
| Each approval year compared within itself | 378 | 320 | 0.47 (0.28 to 0.80) | 1.22 (0.82 to 1.80) | 0.84 (0.61 to 1.16) |
| Breslow instead of Efron handling of tied days | 378 | 320 | 0.47 (0.28 to 0.79) | 1.21 (0.84 to 1.74) | 0.85 (0.63 to 1.16) |

The cut after day 365 is a round figure set in the code, not picked from the results. With other cut days:

| Cut | Ratio before the cut (95% interval) | Payments before the cut, more than one country | Ratio after the cut (95% interval) | Payments after the cut, more than one country | Do the two ratios differ? p |
| --- | --- | --- | --- | --- | --- |
| after day 182 | 0.31 (0.11 to 0.87) | 4 | 0.95 (0.69 to 1.31) | 69 | 0.037 |
| after day 365 | 0.47 (0.28 to 0.79) | 19 | 1.21 (0.84 to 1.74) | 54 | 0.002 |
| after day 547 | 0.56 (0.37 to 0.83) | 37 | 1.76 (1.11 to 2.80) | 36 | < 0.001 |
| after day 730 | 0.72 (0.51 to 1.02) | 54 | 1.64 (0.91 to 2.96) | 19 | 0.014 |

## 6. Two further looks

### Implementation start date as published

The download also gives an implementation start date. For 95 of the 356 projects that have one, it is the day of approval, and the source does not say whether that records an event on that day. Taken as published, the estimated median from approval to that date is 249 days with more than one country and 161 days with one (log-rank p = 0.051; within approval periods p < 0.001). Dates equal to the approval day, by approval period:

| Approval period | Group | Projects | With a start date | Start date is the approval day |
| --- | --- | --- | --- | --- |
| 2015-2018 | More than one country | 15 | 15 | 0 |
| 2015-2018 | One country | 74 | 74 | 0 |
| 2019-2021 | More than one country | 22 | 22 | 2 |
| 2019-2021 | One country | 74 | 74 | 10 |
| 2022-2024 | More than one country | 28 | 28 | 1 |
| 2022-2024 | One country | 68 | 66 | 31 |
| 2025 on | More than one country | 31 | 20 | 9 |
| 2025 on | One country | 66 | 57 | 42 |

### Small island developing States

Among one-country projects, the 47 in small island developing States have an estimated median wait of 340 days (95% interval 253 to 419) and the other 235 of 397 days (344 to 442); log-rank p = 0.19. In the adjusted model over all projects, having at least one small island developing State goes with a hazard ratio of 1.22 (95% interval 0.92 to 1.62, p = 0.16).

## What this does and does not show

- It describes one download of public data. The sources change, so a later download gives other figures.
- It shows associations. It does not show that covering more than one country causes a later first payment: the two groups differ in ways the public data does not record.
- A first payment is one milestone. It says nothing about what happened after it.
- One comparison was chosen as the main one: the log-rank test of the two groups. The other tests and models explore it, and their p-values are not corrected for the number of comparisons.
- It is not an evaluation of the Green Climate Fund or of any project or entity.

## Methods

- **Kaplan-Meier estimate** of the share still waiting, with Greenwood standard errors and 95% limits on the log(-log) scale; the median is the day on which the estimate falls below one half (midway between two payment days if exactly one half is left between them), with Brookmeyer-Crowley limits.
- **Average wait within 1,095 days** (restricted mean): the area under the Kaplan-Meier curve up to that day.
- **Log-rank and Gehan-Breslow tests** (statsmodels `survdiff`), also stratified by approval period.
- **Cox regression** (statsmodels `PHReg`), Efron's method for tied days, approval period as strata. The check of proportional hazards is Grambsch and Therneau's test with the rank of time. For the model with two ratios every wait is cut after day 365.
- **Mann-Whitney test** with the chance of a longer wait as effect size (Hanley-McNeil interval), **Spearman rank correlation** (interval by Fisher's z with Bonett and Wright's standard error), **Shapiro-Wilk test** (SciPy).
- **Least squares on log days** (statsmodels `OLS`) with HC3 standard errors.
- All intervals are 95% and all tests two-sided. The code is in `src/gcf_portfolio/survival.py` and `timing.py`; `tests/test_survival.py` checks the statistics against the published results of a textbook data set.
- Run with Python 3.13.18, pandas 2.3.3, numpy 2.5.3, scipy 1.18.1, statsmodels 0.15.0, matplotlib 3.11.2.

## Reproduce

```
python -m gcf_portfolio.part_a --snapshot 2026-12-28
python -m gcf_portfolio.part_b --snapshot 2026-12-28
python -m gcf_portfolio.part_b --snapshot 2026-12-28 --check   # recompute and compare with the saved tables
```
