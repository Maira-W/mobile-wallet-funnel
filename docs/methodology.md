# Method

How each number in this project is worked out. The code is in `walletfunnel/`; each statistic in `stats.py` is a few lines and is tested against statsmodels or a textbook value.

## What the analysis sees

Two tables from the simulated app, and nothing else:

- **users**: one row per install (80,000 in 2025): when the person installed, their gender, province and acquisition channel, when (if ever) they registered, had their CNIC verified, made a first cash-in and made a first transaction, whether the new account was flagged for fraud, the type of their first transaction, and their arm in each experiment.
- **months**: one row per user and calendar month with at least one transaction (107,214 rows, 965,865 transactions), split by type: P2P transfer, mobile top-up, bill payment, merchant payment and cash-out.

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
| Survival time | Months from the month of the first transaction. Users whose first transaction came in November or December cannot be seen to churn and are left out of the survival tables (24,012 users remain). |

## The funnel

- **Shares** of complete installs reaching each step, with **Wilson** 95% intervals (they stay inside 0 to 1 and behave in small groups), and **step conversion**, the share of those at the step before.
- **Segments** (channel, gender, province): the same, per segment. A segment with fewer than 200 installs is shown but marked small.
- **Where the gender gap opens.** Women's activation divided by men's is the product of the four step ratios (women's step conversion over men's), so its logarithm is the sum of the step logarithms. Each step's share of the gap is its log ratio over the total. Each step ratio has an interval from the delta method on the log scale.
- **Time to each step**: median and 90th percentile, in hours, from install and from the step before, for people who reached the step within the window.
- **Step models.** A logistic regression for each step among the people who reached the step before, on women, channel (against Organic) and province (against Punjab). They are fitted on installs before 1 September: none of those was in an experiment, and every one had time to finish every step before the data cut. The cash-in model leaves out accounts verified in Sindh after the agent launch, which changed that step there. The analysis is not told which terms matter at which step, so every model has them all.

## After the first transaction

- **Monthly active users**, split into users in their first month and returning users, and transactions per active user.
- **Cohorts**: for users grouped by the month of their first transaction, the share who transacted in each later month. This is the share active *in* a month; survival is the share who have not yet left, so a user who skips a month counts in survival but not in the cohort table.
- **Survival**: Kaplan-Meier, with Greenwood's variance and a log-log interval, for all users and by the type of the first transaction, channel and gender.
- **Churn drivers**: a Poisson model of each user-month's churn indicator (one row per user and month at risk) with errors clustered by user, the "modified Poisson" approach: each exp(coefficient) is a **risk ratio**, the factor by which the monthly chance of leaving is multiplied. Terms: type of first transaction (against a P2P transfer), channel (against Organic), women, and months since the first transaction (so the baseline can change with time). The months-since terms pick up how the churn rule counts the first months and are not interpreted.
- **Channel value**: per 100 installs, the users with a first transaction within 30 days who are still active three months after it (activation times the Kaplan-Meier survival at three months). The interval combines the two on the log scale, treating them as independent.

| Term | Risk ratio | 95% CI | p |
| --- | ---: | ---: | ---: |
| First: Mobile top-up | 1.26 | 1.21 to 1.31 | 2e-30 |
| First: Bill payment | 0.68 | 0.65 to 0.72 | 4.2e-47 |
| First: Merchant payment | 0.93 | 0.88 to 0.98 | 0.013 |
| Paid social | 1.23 | 1.17 to 1.29 | 6.9e-17 |
| Referral | 0.93 | 0.89 to 0.98 | 0.0097 |
| Agent-assisted | 1.16 | 1.11 to 1.21 | 3.6e-11 |
| Women | 1.01 | 0.98 to 1.05 | 0.44 |
| Month 2 | 0.88 | 0.84 to 0.92 | 9.2e-08 |
| Month 3 | 0.89 | 0.85 to 0.94 | 2.3e-05 |
| Month 4+ | 0.91 | 0.87 to 0.95 | 6.6e-06 |

## The experiments

### Design

| | Experiment 1: a simpler CNIC check | Experiment 2: a bill-payment reminder |
|---|---|---|
| Who | everyone installing from 1 September to 31 October 2025 (15,050) | users who started before September and transacted in September (9,297) |
| Split | at install, 50/50 | on 1 October, 50/50 |
| Primary metric | a first transaction within 30 days of install | bill payments in October per user (zero for users who did not transact) |
| Guardrail | share of new accounts flagged for fraud, at most +0.5 points | non-bill transactions; the share who transacted in October |
| Test | two-sided, 5% level | two-sided, 5% level; CUPED on September's bill payments |

The planned power of experiment 1: the users needed per arm to detect a rise from a share p to p + δ (two-sided, 5% level, 80% power) are

  n = (z₀.₉₇₅ + z₀.₈₀)² × (p(1 − p) + (p + δ)(1 − p − δ)) / δ².

With 7,525 installs per arm and the activation rate before the test (37.6%) as p, solving for δ gives the smallest lift the test could detect: 2.2 percentage points.

### Analysis

- **Sample-ratio check**: a chi-square test of the arm sizes against the planned split (experiment 1: p = 0.54; experiment 2: p = 0.75). A small p-value would mean the assignment or the logging went wrong.
- **Shares** (activation, each step, fraud flags): the difference with a Wald interval from the unpooled standard error, the p-value of the pooled two-proportion z-test, and the relative change with an interval from the log of the ratio.
- **Means** (bill payments, other transactions): the difference with Welch's standard error and degrees of freedom.
- **The guardrail** is a non-inferiority question: the one-sided 95% upper bound of the rise in fraud flags must be below the margin. Here it is +0.67 points against a 0.5-point margin. The sample needed per arm to pass with 80% probability when the true rates are p₀ and p₁ is n = (z₀.₉₅ + z₀.₈₀)² (p₀(1 − p₀) + p₁(1 − p₁)) / (margin − (p₁ − p₀))².
- **Where the effect differs.** The effect on the CNIC step itself (verification among those who registered) in each gender, channel and province group, with Holm's correction over all of them; then, for each of the three dimensions, a logistic model of the CNIC step with the arm's interaction with that dimension, and a joint Wald test of the interaction terms, Holm-corrected over the three. The interactions are tested on the log-odds scale: on the scale of percentage points the same change looks bigger wherever the step's rate is nearer one half, so segment differences in points are expected even when the change does the same thing for everyone.
- **CUPED** (experiment 2). Each user's October bill payments y are adjusted by their September bill payments x, measured before the split: y − θ(x − x̄), with θ = cov(y, x)/var(x) on both arms together. Randomisation makes x unrelated to the arm, so the adjusted difference estimates the same effect, with a variance smaller by about corr(y, x)² (0.54² here: 29% less, worth 1.41 times the users).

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

2,000 simulated A/A tests (no true difference) with experiment 1's size (123 users per arm per day for 61 days), checked after each day with the pooled z-test. A team that stops at the first p < 0.05 declares a winner 33% of the time. The constant boundary that keeps daily checking at 5% is the 95th percentile of the largest |z| over the 61 looks, 2.83; set on one batch of simulations, it gives 3.8% on a fresh batch. The outcome is treated as known the day a user joins; with a 30-day outcome the looks would start a month later, but the arithmetic of repeated looks is the same.

## The second layer

`advanced.py`. None of it reads the planted truth.

### Stopping early

- **O'Brien-Fleming boundaries.** Lan-DeMets alpha spending with α/2 on each side: by the share t of the final information, the test has spent α(t) = 4 − 4Φ(z₁₋α/4 / √t), which is α at t = 1. The boundary at each look makes the chance of first crossing there equal to that look's share of α. The crossing chances come from the density of the running score B(t) on a fine grid, carried from look to look by convolution, with the paths that already crossed taken out (the Armitage-McPherson-Rowe recursion). For five equally spaced looks this gives 4.877, 3.357, 2.680, 2.290 and 2.031, the published values; a test checks it.
- **The always-valid p-value (mSPRT).** For the difference d between the arms with variance V, the mixture likelihood ratio with a normal N(0, τ²) prior on the true effect is Λ = √(V/(V + τ²)) · exp(d² τ² / (2V(V + τ²))), with τ the planned smallest detectable lift (2.2 points). Under no effect, Λ passes 1/α with probability at most α however often it is checked, so 1 / (the largest Λ so far) is a p-value that can be read at any time.
- **The comparison.** 2,000 simulated tests with experiment 1's size, with no difference and with a lift of the planned size, run five ways: one look at the end; daily looks stopping at p < 0.05; daily looks with a constant boundary (set on a separate batch of simulations); weekly O'Brien-Fleming looks; daily mSPRT. As in the peeking simulation, outcomes are known the day a user joins.

| Rule | False alarms (no real difference) | Power (a real lift of the planned size) | Median day it stops | Average days run |
| --- | ---: | ---: | ---: | ---: |
| One look at the end | 5.4% | 79% | 61 | 61 |
| Check every day, stop at p < 0.05 | 35.6% | 90% | 14 | 23 |
| Check every day, constant |z| > 2.80 | 5.3% | 62% | 29 | 41 |
| Check weekly, O'Brien-Fleming | 5.7% | 78% | 42 | 47 |
| Check every day, always-valid p (mSPRT) | 1.1% | 52% | 36 | 48 |

- **The replay.** Each install's outcome (a first transaction within 30 days) is known 30 days after it installed, so experiment 1's results arrived from 1 October to 30 November. For each day, the comparison uses the installs whose outcome was known by then; O'Brien-Fleming looks every 7 days (10 looks) use the share of installs known at each look as the information share.

### A Bayesian reading of experiment 1

Uniform Beta(1, 1) priors and binomial outcomes give Beta(1 + x, 1 + n − x) posteriors for each arm's rate. From 200,000 draws of each: the chance that the treatment's activation rate is higher, the credible interval of the lift, and the chance that the fraud-flag rate among verified accounts rose by more than the margin. The value of shipping, per 10,000 installs, is the first transactions gained minus k times the fraud flags added (both per install), for k = 5, 10, 20 and 50; the expected loss of a decision is the average of what it gives up in the draws where the other decision was better.

| A fraud flag costs (first transactions) | Expected net per 10,000 installs | Chance shipping pays | Expected loss if shipped | Expected loss if not | Decision |
| ---: | ---: | ---: | ---: | ---: | --- |
| 5 | +178 | 96% | 2 | 179 | ship |
| 10 | +48 | 63% | 39 | 87 | ship |
| 20 | -211 | 21% | 243 | 32 | do not ship |
| 50 | -988 | 6% | 1,005 | 16 | do not ship |

### Who to remind

For each of experiment 2's users, from what was known before 1 October: bill payments and transactions in August and September (log of one plus the count), months since the first transaction, the share of those months with a transaction, the type of the first transaction, channel and gender. Two learners predict each user's uplift on October bill payments: one Poisson regression per arm, the prediction being the difference (a T-learner); and one Poisson regression for both arms with an arm term, so that the reminder multiplies each user's expected bill payments and the uplift is the expected payments times (e^γ − 1). Users are split into 2 folds and each is predicted by models fitted on the other, so no user grades their own prediction. The learner that keeps more of the observed extra bill payments when the top 30% are reminded, on held-out users, is the one reported. The kept share is the difference between the arms among the users reminded, times their number, over the same for everyone; it is noisy and can pass 100%.

### Regression adjustment and the delta method

- **Lin's estimator.** October bill payments on the arm, the centred pre-test covariates (bill payments and transactions in August and September, months since the first transaction, share of months active) and their interactions with the arm, by least squares with HC2 robust errors. The arm's coefficient estimates the average effect; in large samples it cannot do worse than the difference in means.
- **The delta method.** The share of transactions that are bill payments is a ratio of sums, R = ȳ / x̄ over users, but users were randomised. Its variance is (Var(y) − 2R Cov(y, x) + R² Var(x)) / (n x̄²); the difference between the arms adds the two. Treating transactions as independent (a two-proportion test on the transaction counts) ignores that one user makes many. 2,000 re-randomisations of the arms give the spread the correct standard error should match.

| Estimator | Covariates | Effect per user (95% CI) | Standard error | Variance cut | Worth this many times the users |
| --- | --- | ---: | ---: | ---: | ---: |
| Difference in means | none | +0.116 (+0.033 to +0.199) | 0.0423 | 0% | 1.00 |
| CUPED | September bill payments | +0.161 (+0.091 to +0.231) | 0.0357 | 29% | 1.41 |
| Regression adjustment (Lin) | bill payments and transactions in August and September, months since the first transaction, share of months active | +0.152 (+0.084 to +0.219) | 0.0344 | 34% | 1.51 |

| Standard error from | Difference in the bill share, points (95% CI) | Standard error, points |
| --- | ---: | ---: |
| Each transaction counted as independent | +1.17 (+0.58 to +1.76) | 0.30 |
| Delta method (users as the units) | +1.17 (+0.29 to +2.05) | 0.45 |
| Re-randomisation (2,000 shuffles of the arms) | +1.17 (+0.27 to +2.07) | 0.46 |

### Did it last?

- **Experiment 1's users.** Among users from experiment 1 who made a first transaction, a Poisson model of each month's churn (errors clustered by user) with the arm, the type of the first transaction, channel, gender and month since the first transaction; exp(arm coefficient) is the churn risk ratio of treatment against control. And the share of all the test's installs that transacted in December, by arm.
- **Experiment 2 after October.** Transactions in November and December per randomised user, by arm. The instrumental-variable estimate of what one extra October bill payment does to later transactions is the ratio of the two arms' differences (later transactions over October bill payments), with a delta-method standard error that includes their covariance. The first-stage F, the squared z of the October difference, is 7.5; under 10 is the usual sign of a weak instrument.

| Question | Measure | Estimate (95% CI) | Test |
| --- | --- | ---: | --- |
| Experiment 1: do the extra users leave faster? (monthly churn, treatment against control) | risk ratio | 1.00 (0.89 to 1.12) | p = 0.98 |
| Experiment 1: share of installs transacting in December | difference in shares | +2.5 (+1.1 to +3.9) | p < 0.001 |
| Experiment 2: transactions in November and December per user | difference in means | -0.15 (-0.69 to +0.40) | p = 0.59 |
| Experiment 2: later transactions per extra October bill payment (instrumental variable) | ratio | -1.28 (-6.44 to 3.87) | p = 0.63 |

### The Sindh launch

The More cash-in agents in Sindh started on 1 July without a randomised test. The sample is every account verified from January to November (41,821), each with 30 days to make a first cash-in before the data cut; the outcome is whether it did.

- **Difference-in-differences.** A linear probability model of cash-in with province and month-of-verification fixed effects, gender and channel, and one term for Sindh from July; robust (HC1) standard errors.
- **Event study.** The same model with a Sindh term for each month instead, against June; a joint Wald test that the months before July are all zero is the check on parallel trends.
- **Placebos.** Each other province treated as if it had launched in July (Sindh left out), and Sindh treated as if it had launched in April, using only the months before July. With one treated province, the standard errors assume no shocks shared by a province and a month; the placebos are the honest check on that.

| Accounts verified in | Period | Accounts | Made a first cash-in |
| --- | --- | ---: | ---: |
| Sindh | Before (Jan-Jun) | 4,188 | 73.8% |
| Sindh | After (Jul-Nov) | 4,379 | 80.6% |
| Other provinces | Before (Jan-Jun) | 15,973 | 74.8% |
| Other provinces | After (Jul-Nov) | 17,281 | 74.2% |

| Estimate | Accounts | Effect on cash-in, points (95% CI) | Test |
| --- | ---: | ---: | --- |
| Sindh after the launch | 41,821 | +7.5 (+5.5 to +9.5) | p < 0.001 |
| Placebo: Punjab from July | 25,419 | +1.1 (-1.1 to +3.4) | p = 0.33 |
| Placebo: KP from July | 5,543 | -0.3 (-2.9 to +2.2) | p = 0.79 |
| Placebo: Balochistan from July | 1,290 | +0.5 (-4.7 to +5.6) | p = 0.86 |
| Placebo: AJK from July | 783 | -4.9 (-11.2 to +1.5) | p = 0.13 |
| Placebo: GB from July | 219 | -9.0 (-21.9 to +3.8) | p = 0.17 |
| Placebo: Sindh from April (months before July only) | 20,161 | +3.4 (+0.4 to +6.4) | p = 0.03 |

## Checking the analysis

**Against the planted truth.** Every effect in the simulated app is known, so `recovery.py` asks whether each 95% interval covers the planted value: the 40 coefficients of the step models (with zero for a term the simulation does not use at that step), the 7 churn risk ratios, 9 quantities of experiment 1, the 2 estimates of experiment 2's effect, 4 second-layer follow-ups and adjustments, and the 7 Sindh launch estimates and placebos. About 95% should be covered by chance alone.

| Planted values | Covered by the 95% interval |
| --- | ---: |
| Funnel step models (log-odds) | 38 of 40 |
| Churn risk ratios | 7 of 7 |
| Experiment 1: simpler CNIC check | 7 of 9 |
| Experiment 2: bill-payment reminder | 2 of 2 |
| Second layer: follow-ups and adjustment | 4 of 4 |
| Sindh launch: difference-in-differences | 6 of 7 |
| **All** | **64 of 69** |

The misses:

| Group | Quantity | Planted | Estimate (95% CI) | Standard errors away |
| --- | --- | ---: | ---: | ---: |
| Funnel step models (log-odds) | Registered: Balochistan | 0 | 0.1591 (0.01338 to 0.3049) | +2.1 |
| Funnel step models (log-odds) | CNIC verified: Agent-assisted | 0.9 | 1.001 (0.9344 to 1.067) | +3.0 |
| Experiment 1: simpler CNIC check | Effect on the CNIC step for women | 0.1177 | 0.08599 (0.05898 to 0.113) | -2.3 |
| Experiment 1: simpler CNIC check | Extra log-odds effect on the CNIC step for women | 0.3 | 0.1193 (-0.05339 to 0.2921) | -2.0 |
| Sindh launch: difference-in-differences | Placebo: Sindh from April (months before July only) | 0 | 0.03391 (0.004215 to 0.0636) | +2.2 |

**On more simulated years.** One experiment is one draw. The experiment analysis was repeated on 20 more simulated years (seeds 1001 to 1020): the same app and planted effects, new random draws. Over those, an unbiased method should average the planted value, its standard error should match the spread of its estimates, and its interval should cover the truth about 95% of the time. How often each effect was found is the power the design really had.

| Quantity | Planted (average) | Average estimate | Spread across years | Average standard error | Interval covered the truth | Found |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Experiment 1: effect on activation within 30 days | 0.03938 | 0.0396 | 0.00528 | 0.00806 | 100% | significant: 100% |
| Experiment 1: effect on the CNIC step for women | 0.118 | 0.1182 | 0.0138 | 0.0139 | 100% | significant after Holm: 100% |
| Experiment 1: effect on the CNIC step for men | 0.05343 | 0.05336 | 0.00824 | 0.00955 | 100% | significant after Holm: 100% |
| Experiment 1: extra log-odds effect on the CNIC step for women | 0.3 | 0.3017 | 0.0944 | 0.0886 | 90% | gender difference significant after Holm: 80% |
| Experiment 1: rise in the fraud-flag rate | 0.002 | 0.001741 | 0.0016 | 0.00205 | 100% | guardrail passed: 45% |
| Experiment 2: effect on bill payments per user (raw) | 0.1759 | 0.1711 | 0.0413 | 0.0429 | 95% | significant: 100% |
| Experiment 2: effect on bill payments per user (CUPED) | 0.1759 | 0.1728 | 0.0326 | 0.0361 | 95% | significant: 100% |
| Experiment 2: effect on bill payments per user (regression-adjusted) | 0.1759 | 0.1709 | 0.0347 | 0.0346 | 95% | significant: 100% |
| Experiment 2: effect on November-December transactions | 0 | 0.02631 | 0.31 | 0.279 | 95% | significant (a false alarm): 5% |
| Sindh launch: effect on first cash-in (difference-in-differences) | 0.06785 | 0.07061 | 0.00899 | 0.01 | 95% | significant: 100% |

**The uplift model against the truth.** Checked against each user's planted uplift, reminding the top 30% by the proportional model keeps 62% of the true extra bill payments and by the two-model approach 49%, against 77% with perfect knowledge and 30% at random (rank correlations with the truth: 0.48 and 0.21). The held-out estimate of 86% was optimistic.

## Reproducibility

The simulation is seeded (20251231), so `python -m walletfunnel all` rebuilds the same users and the same tables. The tests check the statistics against statsmodels and textbook values, check the simulation's planted structure, and check that the committed tables, documents, dashboard and notebook match a fresh run.
