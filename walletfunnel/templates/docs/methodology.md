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
- **Step models.** A logistic regression for each step among the people who reached the step before, on women, channel (against Organic) and province (against Punjab). They are fitted on installs before 1 September: none of those was in an experiment, and every one had time to finish every step before the data cut. The cash-in model leaves out accounts verified in Sindh after the agent launch, which changed that step there. The analysis is not told which terms matter at which step, so every model has them all.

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

## The second layer

`advanced.py`. None of it reads the planted truth.

### Stopping early

- **O'Brien-Fleming boundaries.** Lan-DeMets alpha spending with α/2 on each side: by the share t of the final information, the test has spent α(t) = 4 − 4Φ(z₁₋α/4 / √t), which is α at t = 1. The boundary at each look makes the chance of first crossing there equal to that look's share of α. The crossing chances come from the density of the running score B(t) on a fine grid, carried from look to look by convolution, with the paths that already crossed taken out (the Armitage-McPherson-Rowe recursion). For five equally spaced looks this gives 4.877, 3.357, 2.680, 2.290 and 2.031, the published values; a test checks it.
- **The always-valid p-value (mSPRT).** For the difference d between the arms with variance V, the mixture likelihood ratio with a normal N(0, τ²) prior on the true effect is Λ = √(V/(V + τ²)) · exp(d² τ² / (2V(V + τ²))), with τ the planned smallest detectable lift ({{msprt_tau}} points). Under no effect, Λ passes 1/α with probability at most α however often it is checked, so 1 / (the largest Λ so far) is a p-value that can be read at any time.
- **The comparison.** {{seq_sims}} simulated tests with experiment 1's size, with no difference and with a lift of the planned size, run five ways: one look at the end; daily looks stopping at p < 0.05; daily looks with a constant boundary (set on a separate batch of simulations); weekly O'Brien-Fleming looks; daily mSPRT. As in the peeking simulation, outcomes are known the day a user joins.

{{seq_table}}

- **The replay.** Each install's outcome (a first transaction within 30 days) is known 30 days after it installed, so experiment 1's results arrived from 1 October to 30 November. For each day, the comparison uses the installs whose outcome was known by then; O'Brien-Fleming looks every {{look_every}} days ({{obf_looks}} looks) use the share of installs known at each look as the information share.

### A Bayesian reading of experiment 1

Uniform Beta(1, 1) priors and binomial outcomes give Beta(1 + x, 1 + n − x) posteriors for each arm's rate. From {{bayes_draws}} draws of each: the chance that the treatment's activation rate is higher, the credible interval of the lift, and the chance that the fraud-flag rate among verified accounts rose by more than the margin. The value of shipping, per 10,000 installs, is the first transactions gained minus k times the fraud flags added (both per install), for k = {{fraud_costs}}; the expected loss of a decision is the average of what it gives up in the draws where the other decision was better.

{{bayes_table}}

### Who to remind

For each of experiment 2's users, from what was known before 1 October: bill payments and transactions in August and September (log of one plus the count), months since the first transaction, the share of those months with a transaction, the type of the first transaction, channel and gender. Two learners predict each user's uplift on October bill payments: one Poisson regression per arm, the prediction being the difference (a T-learner); and one Poisson regression for both arms with an arm term, so that the reminder multiplies each user's expected bill payments and the uplift is the expected payments times (e^γ − 1). Users are split into {{uplift_folds}} folds and each is predicted by models fitted on the other, so no user grades their own prediction. The learner that keeps more of the observed extra bill payments when the top {{uplift_target}} are reminded, on held-out users, is the one reported. The kept share is the difference between the arms among the users reminded, times their number, over the same for everyone; it is noisy and can pass 100%.

### Regression adjustment and the delta method

- **Lin's estimator.** October bill payments on the arm, the centred pre-test covariates (bill payments and transactions in August and September, months since the first transaction, share of months active) and their interactions with the arm, by least squares with HC2 robust errors. The arm's coefficient estimates the average effect; in large samples it cannot do worse than the difference in means.
- **The delta method.** The share of transactions that are bill payments is a ratio of sums, R = ȳ / x̄ over users, but users were randomised. Its variance is (Var(y) − 2R Cov(y, x) + R² Var(x)) / (n x̄²); the difference between the arms adds the two. Treating transactions as independent (a two-proportion test on the transaction counts) ignores that one user makes many. 2,000 re-randomisations of the arms give the spread the correct standard error should match.

{{adjustment_table}}

{{per_transaction_table}}

### Did it last?

- **Experiment 1's users.** Among users from experiment 1 who made a first transaction, a Poisson model of each month's churn (errors clustered by user) with the arm, the type of the first transaction, channel, gender and month since the first transaction; exp(arm coefficient) is the churn risk ratio of treatment against control. And the share of all the test's installs that transacted in December, by arm.
- **Experiment 2 after October.** Transactions in November and December per randomised user, by arm. The instrumental-variable estimate of what one extra October bill payment does to later transactions is the ratio of the two arms' differences (later transactions over October bill payments), with a delta-method standard error that includes their covariance. The first-stage F, the squared z of the October difference, is {{first_stage_f}}; under 10 is the usual sign of a weak instrument.

{{follow_ups_table}}

### The Sindh launch

The {{launch_name}} started on {{launch_start}} without a randomised test. The sample is every account verified from January to November ({{launch_sample}}), each with 30 days to make a first cash-in before the data cut; the outcome is whether it did.

- **Difference-in-differences.** A linear probability model of cash-in with province and month-of-verification fixed effects, gender and channel, and one term for Sindh from July; robust (HC1) standard errors.
- **Event study.** The same model with a Sindh term for each month instead, against {{reference_month}}; a joint Wald test that the months before July are all zero is the check on parallel trends.
- **Placebos.** Each other province treated as if it had launched in July (Sindh left out), and Sindh treated as if it had launched in {{placebo_month}}, using only the months before July. With one treated province, the standard errors assume no shocks shared by a province and a month; the placebos are the honest check on that.

{{launch_cells_table}}

{{launch_table}}

## Checking the analysis

**Against the planted truth.** Every effect in the simulated app is known, so `recovery.py` asks whether each 95% interval covers the planted value: the {{n_step_terms}} coefficients of the step models (with zero for a term the simulation does not use at that step), the {{n_churn_terms}} churn risk ratios, {{n_exp1_terms}} quantities of experiment 1, the {{n_exp2_terms}} estimates of experiment 2's effect, {{n_second_terms}} second-layer follow-ups and adjustments, and the {{n_launch_terms}} Sindh launch estimates and placebos. About 95% should be covered by chance alone.

{{recovery_table}}

The misses:

{{misses_table}}

**On more simulated years.** One experiment is one draw. The experiment analysis was repeated on {{repeat_runs}} more simulated years (seeds {{repeat_first}} to {{repeat_last}}): the same app and planted effects, new random draws. Over those, an unbiased method should average the planted value, its standard error should match the spread of its estimates, and its interval should cover the truth about 95% of the time. How often each effect was found is the power the design really had.

{{repeats_table}}

**The uplift model against the truth.** {{finding_uplift_truth}}

## Reproducibility

The simulation is seeded ({{seed}}), so `python -m walletfunnel all` rebuilds the same users and the same tables. The tests check the statistics against statsmodels and textbook values, check the simulation's planted structure, and check that the committed tables, documents, dashboard and notebook match a fresh run.
