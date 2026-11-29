# Method

How each number in this project is worked out. The code is in `walletfunnel/`; each statistic in `stats.py` is a few lines and is tested against statsmodels or a textbook value.

## What the analysis sees

Two tables from the simulated app, and nothing else:

- **users**: one row per install ({{installs:,}} in 2025): when the person installed, their gender, province and acquisition channel, when (if ever) they registered, had their CNIC verified, made a first cash-in and made a first transaction, whether the new account was flagged for fraud, the type of their first transaction, and their arm in each experiment.
- **months**: one row per user and calendar month with at least one transaction ({{user_months:,}} rows, {{transactions:,}} transactions), split by type: P2P transfer, mobile top-up, bill payment, merchant payment and cash-out.

The planted values the simulation used are written to a separate file that the analysis never reads. `recovery.py` compares the results with them afterwards.

## Definitions

| Term | Definition |
|---|---|
| Data cut | 31 December 2025: nothing later is observed. |
| Complete install | Installed at least {{window_days}} days before the data cut (by 1 December): {{complete_installs:,}} installs. Funnel shares use only these, so every install had the same time to convert. |
| Reaching a step | Doing it within {{window_days}} days of install. |
| Activated | Made a first transaction within {{window_days}} days of install. |
| The descriptive funnel | Complete installs outside experiment 1's treatment arm ({{usual_installs:,}}), so that it describes the app as it normally ran. |
| Active in a month | At least one transaction in that calendar month. |
| Churned | {{churn_months}} calendar months in a row with no transaction, and none afterwards. The month after the last transaction is the month the user left. Churn can therefore be seen up to November; a user who transacted in November or December counts as staying. |
| Survival time | Months from the month of the first transaction. Users whose first transaction came in November or December cannot be seen to churn and are left out of the survival tables ({{spells:,}} users remain). |

## The funnel

- **Shares** of complete installs reaching each step, with **Wilson** 95% intervals (they stay inside 0 to 1 and behave in small groups), and **step conversion**, the share of those at the step before.
- **Segments** (channel, gender, province): the same, per segment. A segment with fewer than {{min_segment}} installs is shown but marked small.
- **Where the gender gap opens.** Women's activation divided by men's is the product of the four step ratios (women's step conversion over men's), so its logarithm is the sum of the step logarithms. Each step's share of the gap is its log ratio over the total. Each step ratio has an interval from the delta method on the log scale.
- **Time to each step**: median and 90th percentile, in hours, from install and from the step before, for people who reached the step within the window.
- **Step models.** A logistic regression for each step among the people who reached the step before, on women, channel (against Organic) and province (against Punjab). They are fitted on installs before 1 September: none of those was in an experiment, and every one had time to finish every step before the data cut. The analysis is not told which terms matter at which step, so every model has them all.

## After the first transaction

- **Monthly active users**, split into users in their first month and returning users, and transactions per active user.
- **Cohorts**: for users grouped by the month of their first transaction, the share who transacted in each later month. This is the share active *in* a month; survival is the share who have not yet left, so a user who skips a month counts in survival but not in the cohort table.
- **Survival**: Kaplan-Meier, with Greenwood's variance and a log-log interval, for all users and by the type of the first transaction, channel and gender.
- **Churn drivers**: a Poisson model of each user-month's churn indicator (one row per user and month at risk) with errors clustered by user, the "modified Poisson" approach: each exp(coefficient) is a **risk ratio**, the factor by which the monthly chance of leaving is multiplied. Terms: type of first transaction (against a P2P transfer), channel (against Organic), women, and months since the first transaction (so the baseline can change with time). The months-since terms pick up how the churn rule counts the first months and are not interpreted.
- **Channel value**: per 100 installs, the users with a first transaction within 30 days who are still active three months after it (activation times the Kaplan-Meier survival at three months). The interval combines the two on the log scale, treating them as independent.

{{churn_table}}

## The experiments

### Design

| | Experiment 1: a simpler CNIC check | Experiment 2: a bill-payment reminder |
|---|---|---|
| Who | everyone installing from 1 September to 31 October 2025 ({{exp1_installs:,}}) | users who started before September and transacted in September ({{exp2_users:,}}) |
| Split | at install, 50/50 | on 1 October, 50/50 |
| Primary metric | a first transaction within {{window_days}} days of install | bill payments in October per user (zero for users who did not transact) |
| Guardrail | share of new accounts flagged for fraud, at most +{{fraud_margin}} points | non-bill transactions; the share who transacted in October |
| Test | two-sided, 5% level | two-sided, 5% level; CUPED on September's bill payments |

The planned power of experiment 1: the users needed per arm to detect a rise from a share p to p + δ (two-sided, 5% level, {{power}} power) are

  n = (z₀.₉₇₅ + z₀.₈₀)² × (p(1 − p) + (p + δ)(1 − p − δ)) / δ².

With {{exp1_per_arm}} installs per arm and the activation rate before the test ({{exp1_baseline}}) as p, solving for δ gives the smallest lift the test could detect: {{exp1_mde}} percentage points.

### Analysis

- **Sample-ratio check**: a chi-square test of the arm sizes against the planned split (experiment 1: p = {{exp1_srm_p}}; experiment 2: p = {{exp2_srm_p}}). A small p-value would mean the assignment or the logging went wrong.
- **Shares** (activation, each step, fraud flags): the difference with a Wald interval from the unpooled standard error, the p-value of the pooled two-proportion z-test, and the relative change with an interval from the log of the ratio.
- **Means** (bill payments, other transactions): the difference with Welch's standard error and degrees of freedom.
- **The guardrail** is a non-inferiority question: the one-sided 95% upper bound of the rise in fraud flags must be below the margin. Here it is {{fraud_upper}} points against a {{fraud_margin}}-point margin. The sample needed per arm to pass with 80% probability when the true rates are p₀ and p₁ is n = (z₀.₉₅ + z₀.₈₀)² (p₀(1 − p₀) + p₁(1 − p₁)) / (margin − (p₁ − p₀))².
- **Where the effect differs.** The effect on the CNIC step itself (verification among those who registered) in each gender, channel and province group, with Holm's correction over all of them; then, for each of the three dimensions, a logistic model of the CNIC step with the arm's interaction with that dimension, and a joint Wald test of the interaction terms, Holm-corrected over the three. The interactions are tested on the log-odds scale: on the scale of percentage points the same change looks bigger wherever the step's rate is nearer one half, so segment differences in points are expected even when the change does the same thing for everyone.
- **CUPED** (experiment 2). Each user's October bill payments y are adjusted by their September bill payments x, measured before the split: y − θ(x − x̄), with θ = cov(y, x)/var(x) on both arms together. Randomisation makes x unrelated to the arm, so the adjusted difference estimates the same effect, with a variance smaller by about corr(y, x)² ({{exp2_correlation}}² here: {{exp2_variance_reduction}} less, worth {{exp2_factor}} times the users).

{{exp1_segments_table}}

### Peeking

{{peek_sims}} simulated A/A tests (no true difference) with experiment 1's size ({{peek_per_day}} users per arm per day for {{exp1_days}} days), checked after each day with the pooled z-test. A team that stops at the first p < 0.05 declares a winner {{peek_daily}} of the time. The constant boundary that keeps daily checking at 5% is the 95th percentile of the largest |z| over the {{exp1_days}} looks, {{peek_boundary}}; set on one batch of simulations, it gives {{peek_fresh}} on a fresh batch. The outcome is treated as known the day a user joins; with a 30-day outcome the looks would start a month later, but the arithmetic of repeated looks is the same.

## Checking the analysis

**Against the planted truth.** Every effect in the simulated app is known, so `recovery.py` asks whether each 95% interval covers the planted value: the {{n_step_terms}} coefficients of the step models (with zero for a term the simulation does not use at that step), the {{n_churn_terms}} churn risk ratios, {{n_exp1_terms}} quantities of experiment 1 and the {{n_exp2_terms}} estimates of experiment 2's effect. About 95% should be covered by chance alone.

{{recovery_table}}

The misses:

{{misses_table}}

**On more simulated years.** One experiment is one draw. The experiment analysis was repeated on {{repeat_runs}} more simulated years (seeds {{repeat_first}} to {{repeat_last}}): the same app and planted effects, new random draws. Over those, an unbiased method should average the planted value, its standard error should match the spread of its estimates, and its interval should cover the truth about 95% of the time. How often each effect was found is the power the design really had.

{{repeats_table}}

## Reproducibility

The simulation is seeded ({{seed}}), so `python -m walletfunnel all` rebuilds the same users and the same tables. The tests check the statistics against statsmodels and textbook values, check the simulation's planted structure, and check that the committed tables, documents, dashboard and notebook match a fresh run.
