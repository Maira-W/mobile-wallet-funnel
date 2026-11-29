# Method

How each number in this project is worked out. The code is in `walletfunnel/`; each statistic in `stats.py` is a few lines and is tested against statsmodels or a textbook value.

## What the analysis sees

Two tables from the simulated app, and nothing else:

- **users**: one row per install (80,000 in 2025): when the person installed, their gender, province and acquisition channel, when (if ever) they registered, had their CNIC verified, made a first cash-in and made a first transaction, whether the new account was flagged for fraud, the type of their first transaction, and their arm in each experiment.
- **months**: one row per user and calendar month with at least one transaction (106,362 rows, 951,239 transactions), split by type: P2P transfer, mobile top-up, bill payment, merchant payment and cash-out.

The planted values the simulation used are written to a separate file that the analysis never reads. `recovery.py` compares the results with them afterwards.

## Definitions

| Term | Definition |
|---|---|
| Data cut | 31 December 2025: nothing later is observed. |
| Complete install | Installed at least 30 days before the data cut (by 1 December): 72,109 installs. Funnel shares use only these, so every install had the same time to convert. |
| Reaching a step | Doing it within 30 days of install. |
| Activated | Made a first transaction within 30 days of install. |
| The descriptive funnel | Complete installs outside experiment 1's treatment arm (64,546), so that it describes the app as it normally ran. |
| Active in a month | At least one transaction in that calendar month. |
| Churned | 2 calendar months in a row with no transaction, and none afterwards. The month after the last transaction is the month the user left. Churn can therefore be seen up to November; a user who transacted in November or December counts as staying. |
| Survival time | Months from the month of the first transaction. Users whose first transaction came in November or December cannot be seen to churn and are left out of the survival tables (23,790 users remain). |

## The funnel

- **Shares** of complete installs reaching each step, with **Wilson** 95% intervals (they stay inside 0 to 1 and behave in small groups), and **step conversion**, the share of those at the step before.
- **Segments** (channel, gender, province): the same, per segment. A segment with fewer than 200 installs is shown but marked small.
- **Where the gender gap opens.** Women's activation divided by men's is the product of the four step ratios (women's step conversion over men's), so its logarithm is the sum of the step logarithms. Each step's share of the gap is its log ratio over the total. Each step ratio has an interval from the delta method on the log scale.
- **Time to each step**: median and 90th percentile, in hours, from install and from the step before, for people who reached the step within the window.
- **Step models.** A logistic regression for each step among the people who reached the step before, on women, channel (against Organic) and province (against Punjab). They are fitted on installs before 1 September: none of those was in an experiment, and every one had time to finish every step before the data cut. The analysis is not told which terms matter at which step, so every model has them all.

## After the first transaction

- **Monthly active users**, split into users in their first month and returning users, and transactions per active user.
- **Cohorts**: for users grouped by the month of their first transaction, the share who transacted in each later month. This is the share active *in* a month; survival is the share who have not yet left, so a user who skips a month counts in survival but not in the cohort table.
- **Survival**: Kaplan-Meier, with Greenwood's variance and a log-log interval, for all users and by the type of the first transaction, channel and gender.
- **Churn drivers**: a Poisson model of each user-month's churn indicator (one row per user and month at risk) with errors clustered by user, the "modified Poisson" approach: each exp(coefficient) is a **risk ratio**, the factor by which the monthly chance of leaving is multiplied. Terms: type of first transaction (against a P2P transfer), channel (against Organic), women, and months since the first transaction (so the baseline can change with time). The months-since terms pick up how the churn rule counts the first months and are not interpreted.
- **Channel value**: per 100 installs, the users with a first transaction within 30 days who are still active three months after it (activation times the Kaplan-Meier survival at three months). The interval combines the two on the log scale, treating them as independent.

| Term | Risk ratio | 95% CI | p |
| --- | ---: | ---: | ---: |
| First: Mobile top-up | 1.26 | 1.21 to 1.31 | 1.1e-29 |
| First: Bill payment | 0.69 | 0.66 to 0.73 | 5e-45 |
| First: Merchant payment | 0.93 | 0.87 to 0.98 | 0.0085 |
| Paid social | 1.22 | 1.16 to 1.28 | 4.7e-15 |
| Referral | 0.92 | 0.87 to 0.97 | 0.0013 |
| Agent-assisted | 1.16 | 1.11 to 1.21 | 7.4e-12 |
| Women | 1.02 | 0.99 to 1.06 | 0.21 |
| Month 2 | 0.90 | 0.86 to 0.94 | 1.7e-05 |
| Month 3 | 0.91 | 0.86 to 0.96 | 0.00042 |
| Month 4+ | 0.92 | 0.88 to 0.96 | 0.00018 |

## The experiments

### Design

| | Experiment 1: a simpler CNIC check | Experiment 2: a bill-payment reminder |
|---|---|---|
| Who | everyone installing from 1 September to 31 October 2025 (15,050) | users who started before September and transacted in September (9,251) |
| Split | at install, 50/50 | on 1 October, 50/50 |
| Primary metric | a first transaction within 30 days of install | bill payments in October per user (zero for users who did not transact) |
| Guardrail | share of new accounts flagged for fraud, at most +0.5 points | non-bill transactions; the share who transacted in October |
| Test | two-sided, 5% level | two-sided, 5% level; CUPED on September's bill payments |

The planned power of experiment 1: the users needed per arm to detect a rise from a share p to p + δ (two-sided, 5% level, 80% power) are

  n = (z₀.₉₇₅ + z₀.₈₀)² × (p(1 − p) + (p + δ)(1 − p − δ)) / δ².

With 7,525 installs per arm and the activation rate before the test (37.4%) as p, solving for δ gives the smallest lift the test could detect: 2.2 percentage points.

### Analysis

- **Sample-ratio check**: a chi-square test of the arm sizes against the planned split (experiment 1: p = 0.54; experiment 2: p = 0.76). A small p-value would mean the assignment or the logging went wrong.
- **Shares** (activation, each step, fraud flags): the difference with a Wald interval from the unpooled standard error, the p-value of the pooled two-proportion z-test, and the relative change with an interval from the log of the ratio.
- **Means** (bill payments, other transactions): the difference with Welch's standard error and degrees of freedom.
- **The guardrail** is a non-inferiority question: the one-sided 95% upper bound of the rise in fraud flags must be below the margin. Here it is +0.67 points against a 0.5-point margin. The sample needed per arm to pass with 80% probability when the true rates are p₀ and p₁ is n = (z₀.₉₅ + z₀.₈₀)² (p₀(1 − p₀) + p₁(1 − p₁)) / (margin − (p₁ − p₀))².
- **Where the effect differs.** The effect on the CNIC step itself (verification among those who registered) in each gender, channel and province group, with Holm's correction over all of them; then, for each of the three dimensions, a logistic model of the CNIC step with the arm's interaction with that dimension, and a joint Wald test of the interaction terms, Holm-corrected over the three. The interactions are tested on the log-odds scale: on the scale of percentage points the same change looks bigger wherever the step's rate is nearer one half, so segment differences in points are expected even when the change does the same thing for everyone.
- **CUPED** (experiment 2). Each user's October bill payments y are adjusted by their September bill payments x, measured before the split: y − θ(x − x̄), with θ = cov(y, x)/var(x) on both arms together. Randomisation makes x unrelated to the arm, so the adjusted difference estimates the same effect, with a variance smaller by about corr(y, x)² (0.54² here: 29% less, worth 1.42 times the users).

| Segment (registered users) | Users | Control verified | Treatment verified | Difference, points (95% CI) | Holm p |
| --- | ---: | ---: | ---: | ---: | ---: |
| Gender: Women | 4,208 | 67.7% | 76.3% | +8.6 (+5.9 to +11.3) | 4.66e-09 |
| Gender: Men | 8,105 | 73.7% | 79.3% | +5.6 (+3.7 to +7.4) | 2.42e-08 |
| Channel: Organic | 4,300 | 68.9% | 75.7% | +6.8 (+4.2 to +9.5) | 3.28e-06 |
| Channel: Paid social | 2,652 | 62.6% | 73.5% | +10.9 (+7.4 to +14.5) | 1.25e-08 |
| Channel: Referral | 2,448 | 70.5% | 77.1% | +6.5 (+3.1 to +10.0) | 0.000915 |
| Channel: Agent-assisted | 2,913 | 84.6% | 87.7% | +3.1 (+0.6 to +5.6) | 0.0156 |
| Province: Punjab | 7,417 | 71.7% | 78.1% | +6.5 (+4.5 to +8.4) | 1.36e-09 |
| Province: Sindh | 2,543 | 73.2% | 78.2% | +4.9 (+1.6 to +8.3) | 0.0107 |
| Province: KP | 1,678 | 70.2% | 78.8% | +8.6 (+4.4 to +12.8) | 0.000258 |
| Province: Other | 675 | 69.5% | 79.3% | +9.8 (+3.2 to +16.4) | 0.0107 |

### Peeking

2,000 simulated A/A tests (no true difference) with experiment 1's size (123 users per arm per day for 61 days), checked after each day with the pooled z-test. A team that stops at the first p < 0.05 declares a winner 33% of the time. The constant boundary that keeps daily checking at 5% is the 95th percentile of the largest |z| over the 61 looks, 2.89; set on one batch of simulations, it gives 4.2% on a fresh batch. The outcome is treated as known the day a user joins; with a 30-day outcome the looks would start a month later, but the arithmetic of repeated looks is the same.

## Checking the analysis

**Against the planted truth.** Every effect in the simulated app is known, so `recovery.py` asks whether each 95% interval covers the planted value: the 40 coefficients of the step models (with zero for a term the simulation does not use at that step), the 7 churn risk ratios, 9 quantities of experiment 1 and the 2 estimates of experiment 2's effect. About 95% should be covered by chance alone.

| Planted values | Covered by the 95% interval |
| --- | ---: |
| Funnel step models (log-odds) | 38 of 40 |
| Churn risk ratios | 7 of 7 |
| Experiment 1: simpler CNIC check | 7 of 9 |
| Experiment 2: bill-payment reminder | 2 of 2 |
| **All** | **54 of 58** |

The misses:

| Group | Quantity | Planted | Estimate (95% CI) | Standard errors away |
| --- | --- | ---: | ---: | ---: |
| Funnel step models (log-odds) | Registered: Balochistan | 0 | 0.1591 (0.01338 to 0.3049) | +2.1 |
| Funnel step models (log-odds) | CNIC verified: Agent-assisted | 0.9 | 1.001 (0.9344 to 1.067) | +3.0 |
| Experiment 1: simpler CNIC check | Effect on the CNIC step for women | 0.1177 | 0.08599 (0.05898 to 0.113) | -2.3 |
| Experiment 1: simpler CNIC check | Extra log-odds effect on the CNIC step for women | 0.3 | 0.1193 (-0.05339 to 0.2921) | -2.0 |

**On more simulated years.** One experiment is one draw. The experiment analysis was repeated on 20 more simulated years (seeds 1001 to 1020): the same app and planted effects, new random draws. Over those, an unbiased method should average the planted value, its standard error should match the spread of its estimates, and its interval should cover the truth about 95% of the time. How often each effect was found is the power the design really had.

| Quantity | Planted (average) | Average estimate | Spread across years | Average standard error | Interval covered the truth | Found |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Experiment 1: effect on activation within 30 days | 0.03855 | 0.03858 | 0.00518 | 0.00804 | 100% | significant: 100% |
| Experiment 1: effect on the CNIC step for women | 0.118 | 0.1182 | 0.0138 | 0.0139 | 100% | significant after Holm: 100% |
| Experiment 1: effect on the CNIC step for men | 0.05343 | 0.05336 | 0.00824 | 0.00955 | 100% | significant after Holm: 100% |
| Experiment 1: extra log-odds effect on the CNIC step for women | 0.3 | 0.3017 | 0.0944 | 0.0886 | 90% | gender difference significant after Holm: 80% |
| Experiment 1: rise in the fraud-flag rate | 0.002 | 0.001741 | 0.0016 | 0.00205 | 100% | guardrail passed: 45% |
| Experiment 2: effect on bill payments per user (raw) | 0.1759 | 0.1718 | 0.0466 | 0.0428 | 90% | significant: 100% |
| Experiment 2: effect on bill payments per user (CUPED) | 0.1759 | 0.1777 | 0.0398 | 0.0359 | 95% | significant: 100% |

## Reproducibility

The simulation is seeded (20251231), so `python -m walletfunnel all` rebuilds the same users and the same tables. The tests check the statistics against statsmodels and textbook values, check the simulation's planted structure, and check that the committed tables, documents, dashboard and notebook match a fresh run.
