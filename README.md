# Mobile-wallet funnel

**Where sign-ups to a Pakistani mobile wallet drop out, who keeps using it, and what two product experiments found: a simulated app, calibrated to State Bank of Pakistan and World Bank figures, analysed the way a product team would, with planted truths that show the analysis gets the right answers.**

[![tests](https://github.com/Maira-W/mobile-wallet-funnel/actions/workflows/ci.yml/badge.svg)](https://github.com/Maira-W/mobile-wallet-funnel/actions/workflows/ci.yml) [![licence: MIT](https://img.shields.io/badge/licence-MIT-blue.svg)](LICENSE) [![dashboard](https://img.shields.io/badge/dashboard-live-2a78d6.svg)](https://maira-w.github.io/mobile-wallet-funnel/)

**Interactive dashboard: https://maira-w.github.io/mobile-wallet-funnel/**  ·  [Recommendation memo](docs/recommendation_memo.md)  ·  [Method](docs/methodology.md)  ·  [Simulation and data](docs/simulation_and_data.md)  ·  [Walkthrough notebook](notebooks/wallet_funnel_walkthrough.ipynb)

> **The users are simulated; the anchors are real.** No wallet provider publishes data on its users, so this project builds a wallet app's year (80,000 installs in 2025) from a model whose behaviour is known because it was planted. Four of its settings are tuned so that the app matches real Pakistani figures: women's share of accounts (31.8%) and the mix of accounts across provinces, from the State Bank's branchless-banking statistics for Apr-Jun 2026; the share of accounts still in use (43.8% of accounts more than six months old); and how much less often women than men own an account among people with a phone (Global Findex 2024: 0.887 times). Everything else, including every effect the analysis finds, is an assumption. The findings describe the simulated app, not any real one; what carries over is the method, and the checks that show it works.

## The questions

1. Between installing the app and making a first transaction, where do people drop out, and where do women fall behind men?
2. After the first transaction, who keeps using the wallet?
3. Did two product changes work, a simpler CNIC (national identity card) check and a bill-payment reminder, and how sure can a team be?

## What the analysis found

**The funnel.** Of 64,546 installs up to 1 December, 37.9% made a first transaction within 30 days. The biggest loss is at the CNIC check: 15,386 people, 24% of all installs, got to the step before it and went no further. A first transaction comes a median of 7.2 days after install; the longest wait is before the first cash-in (a median of 2.9 days).

![Share of installs reaching each step within 30 days](docs/figures/01_funnel.png)

**Women and men.** Women made a first transaction 0.82 times as often as men (33.0% against 40.4%). Most of the gap opens at two steps: the CNIC check (52% of it) and the first cash-in (37%). Only the overall gap is anchored to real data (Findex); how it splits across the steps is an assumption of the simulation.

![Women's conversion relative to men's at each step, and each step's share of the gap](docs/figures/03_gender_gap.png)

**Channels.** Agent-assisted installs reach a first transaction most often (57%) and Paid social installs least often (27%). Counting only users still active three months after their first transaction, Agent-assisted keeps the lead: 36 per 100 installs, against 16 for Paid social, even though its users leave faster afterwards (a monthly churn 1.16 times that of organic users).

**Who stays.** 64% of new users are still using the wallet three months after their first transaction and 42% after six. Users whose first transaction was a bill payment stay longest (55% at six months); those who began with a mobile top-up leave fastest (32%). Against a man who came in organically and began with a P2P transfer, the monthly chance of leaving is 0.68 times as high for users who began with a bill payment, 1.26 for a top-up, 0.93 for a merchant payment, 1.23 for paid-social users, 0.93 for referred users and 1.16 for users who signed up with an agent. These are associations: the model cannot say that steering new users to a bill payment would keep them.

![Share of users still active, by the type of their first transaction](docs/figures/06_survival_by_first_transaction.png)

**Experiment 1, a simpler CNIC check** (15,050 installs in September and October, split at random). The simpler CNIC check raised first transactions within 30 days of install from 38.8% to 41.9%: +3.1 percentage points (95% CI +1.5 to +4.6; p < 0.001), about 307 more first transactions per 10,000 installs. The lift starts where the change acts: CNIC verification rose by +5.8 points. Accounts flagged for fraud went from 0.80% to 1.13% (+0.33 points, 95% CI -0.07 to +0.73). The one-sided upper bound, +0.67 points, is above the 0.5-point margin the team set, so the test cannot rule out a rise bigger than it accepts. It was too small to settle this: it had 4,618 verified accounts per arm, where about 3,926 would pass with 80% probability if the change added no fraud, and about 41,618 if it adds as much as this test saw. On the CNIC step itself the change helped women by +8.6 points and men by +5.6. The gap between those effects is not significant once the three dimensions tested (gender, channel and province) are corrected for (Holm p = 0.53), so this test alone cannot show that the change helps women more.

![Experiment 1: effects on each step, and the fraud guardrail](docs/figures/09_experiment1.png)

**Experiment 2, a bill-payment reminder** (9,297 active users, split on 1 October). The reminder raised bill payments in October from 1.18 to 1.29 per user (+10%). Adjusting for each user's September bill payments (CUPED) gives +0.16 per user (95% CI +0.09 to +0.23; +14%), with an interval 16% narrower than the raw comparison's (+0.03 to +0.20). Other transactions did not move clearly (+0.08 per user, 95% CI -0.18 to +0.34).

**Peeking.** In 2,000 simulated A/A tests the size of experiment 1, checking the result every day and stopping at the first p < 0.05 declared a winner 33% of the time instead of 5%; weekly checks gave 19%. A constant boundary of |z| > 2.83 brings daily checking back to 3.8%, at a price: a real lift of 2.2 points is then found 60% of the time, against 79% with one look at the end.

## What to do

1. **Ship the simpler CNIC check, with a fraud watch.** It brings about 307 more first transactions per 10,000 installs (95% CI 151 to 464). The fraud guardrail was not settled, so keep a tenth of new users on the old check for the next three months and compare fraud flags; stop the rollout if the gap passes 0.5 points. Read the Bayesian way, shipping pays as long as a fraud flag costs less than about 12 first transactions, so the team should put a number on that cost.
2. **Send the bill-payment reminder to active users.** It adds +0.16 bill payments per user a month (+14%), with no clear change in other transactions. If each reminder costs money, send it first to the top 30% of users by predicted usual bill payments, who carry most of the gain.
3. **Work on the CNIC check and the first cash-in for women,** where 88% of the gender gap opens. The data cannot say why; the next tests could be women agents for cash-in and help with CNIC verification at home, with the 30-day first transaction as the metric and women's results planned for from the start (experiment 1 shows how easily a difference between groups goes undetected).
4. **Judge channels by users still active, not installs.** Agent-assisted gives 36 users still active three months on per 100 installs and Paid social 16; if their costs per install are close, the budget should move toward Agent-assisted. (The simulated app has no cost data.)
5. **Test a bill payment as the first transaction.** Users who began with one were still active at six months 55% of the time against 42% overall, but that is an association; an onboarding test would show whether nudging people to it keeps them.
6. **Plan early stopping instead of peeking.** Daily peeking turned a 5% false-alarm rate into 33%. Weekly O'Brien-Fleming boundaries keep it near 5% (6% in simulation) and would have called the CNIC check on 5 November, 25 days early. Size guardrails as well as the main metric.
7. **Randomise the next agent launches.** By difference-in-differences the Sindh agent launch raised first cash-ins by about 7.5 points, but one treated province makes for fragile evidence (a placebo launch in Sindh in April was itself significant). Rolling the agents out to the other provinces in a random order (a stepped-wedge design) would settle it and spread the gain at the same time.
8. **Make regression adjustment and the delta method the defaults.** Adjusting for behaviour before the test cut the variance of experiment 2's estimate by 34%, as good as 1.5 times the users; and a metric counted per transaction needs the delta method (the naive standard error was 1.5 times too small).

The [memo](docs/recommendation_memo.md) gives the reasoning, the risks and what to measure next.

## Going further

A second layer asks what a stronger experimentation team would add.

**Stopping early, properly.** In a replay of experiment 1 as its 30-day results arrived (1 October to 30 November), a team stopping at the first p < 0.05 would have stopped on 5 October, 56 days early, by a rule that in simulation declares a winner in 36% of tests with no real difference. Weekly O'Brien-Fleming boundaries were crossed on 5 November, 25 days before the last results came in, and the always-valid p-value fell below 0.05 on 12 October. In 2,000 simulated tests of this size, weekly O'Brien-Fleming looks kept false alarms at 6% and found a lift of the planned size 78% of the time, close to one look at the end (79%); the always-valid p-value is stricter (1% false alarms, 52% power) but may be checked at any time.

![Experiment 1 replayed as its results arrived, and five ways to run a test](docs/figures/16_sequential.png)

**A Bayesian reading.** With flat priors, the chance that the simpler check raises first transactions is 99.99% (95% credible interval +1.5 to +4.6 points), and the chance that fraud flags rose by more than the 0.5-point margin is 20%. Weighing the two, shipping pays in expectation as long as a fraud flag costs less than about 12 first transactions.

**Who to remind.** Two uplift models were fitted on half of the reminder's users and judged on the other half. The model in which the reminder multiplies each user's usual bill payments did better: reminding the top 30% of users by its prediction kept an estimated 86% of the extra bill payments, against 48% for the two-model approach (one model per arm). Held-out estimates like these are noisy, and picking the better of two flatters the winner.

![The reminder's effect by predicted uplift, and the share of its effect kept when fewer users are reminded](docs/figures/18_uplift.png)

**Sharper estimates, honest errors.** Regression adjustment on everything known before the split (Lin's estimator) cut the variance of the reminder's estimated effect by 34%, against 29% for CUPED on September's bill payments alone: the same precision as 1.51 times the users (+0.152 bill payments per user, 95% CI +0.084 to +0.219). Counting each October transaction as an independent observation makes the standard error of the share of transactions that are bill payments 1.5 times too small (0.30 points, against 0.45 with the delta method and 0.46 from 2,000 re-randomisations of the arms): users were randomised, so users are the units.

**Did it last?** Users brought in by the simpler check leave no faster than the others (monthly churn risk ratio 1.00, 95% CI 0.89 to 1.12), so its extra first transactions carry through: +2.5 points more of the test's installs transacted in December. The reminder changed October and nothing after (November-December transactions -0.15 per user, 95% CI -0.69 to +0.40). Its effect on October bill payments is too weak an instrument (first-stage F = 7.5, under the usual 10) to say what one more bill payment does to later activity, so the bill-first association with retention still needs its own test.

**A launch that was not randomised.** The share of new accounts making a first cash-in in Sindh rose from 73.8% before the July agent launch to 80.6% after, while in the other provinces it went from 74.8% to 74.2%. Difference-in-differences with month and province effects puts the launch's effect at +7.5 points (95% CI +5.5 to +9.5). The months before July only narrowly pass the test of not drifting apart (joint test p = 0.06), and none of the 5 placebo launches in the other provinces is significant. But a placebo launch in Sindh in April, using only the months before July, also comes out significant (+3.4 points, p = 0.03): with one treated province, its own month-to-month swings can pass for an effect, so the evidence is weaker than the narrow interval suggests.

![Event study and placebo launches for the Sindh agent launch](docs/figures/21_sindh_launch.png)

## Is the analysis right? It was marked against the truth

Every effect in the simulation was planted, so the analysis can be marked. Its 95% intervals covered 64 of the 69 planted values (93%), close to the 95% that chance allows. The misses are 2 of the 40 funnel-model coefficients, 2 of the 9 experiment-1 quantities and 1 of the 7 Sindh launch estimates, none more than 3.0 standard errors out.

![Each estimate's distance from the planted value, in standard errors](docs/figures/13_truth_recovery.png)

Repeating both experiments on 20 more simulated years shows how far one test can be trusted. The main effects were found in every year. The women's extra effect on the CNIC step, which this project's year missed, was found in 80% of them, and the fraud guardrail passed in 45% although the planted rise (0.2 points) is inside the margin: the design was underpowered for both. The second layer held up too: the Sindh difference-in-differences interval covered the planted effect in 95% of the years, and the reminder's effect on November and December, which is zero, came out significant in 5% of them, the false-alarm rate a 5% test should have.

![The experiments repeated on 20 more simulated years](docs/figures/14_repeated_experiments.png)

Checked against each user's planted uplift, reminding the top 30% by the proportional model keeps 62% of the true extra bill payments and by the two-model approach 49%, against 77% with perfect knowledge and 30% at random (rank correlations with the truth: 0.48 and 0.21). The held-out estimate of 86% was optimistic.

## What is real and what is simulated

| | Real (in `data/raw`, checked against SHA-256 checksums) | Planted or simulated |
|---|---|---|
| The users | none: no public data of this kind exists | 80,000 installs in 2025, their sign-up steps and every month's transactions |
| Who they are | women's share of accounts and the province mix (State Bank, Apr-Jun 2026) | acquisition channels and their mix |
| The funnel | how much less often women than men end with an account (Findex 2024) | every other step effect, and how long each step takes |
| After the first transaction | the active share of accounts more than six months old (State Bank) | what drives churn, how often people transact, what they pay for |
| The experiments | none | both changes and their effects, the fraud guardrail, who was eligible |
| The Sindh launch | none | more cash-in agents in Sindh from 1 July and their effect on first cash-ins |

The [simulation note](docs/simulation_and_data.md) lists every planted value and shows the simulated app beside each real target (9 of 9 met within tolerance).

## Run it

```bash
pip install -r requirements.txt
python -m walletfunnel verify      # every raw file is present and matches its checksum
python -m walletfunnel all         # simulate the app, run the analysis, draw the figures, build the dashboard, write these documents
pip install -r requirements-dev.txt && pytest -q
```

`python -m walletfunnel simulate` rebuilds the simulated users from the raw files and the fixed seed (20251231) in under a minute, so they are not stored; every table the documents and the dashboard use is in `data/processed`. `python -m walletfunnel notebook` re-runs the walkthrough notebook (it needs `requirements-notebook.txt`).

## What is in the repository

```
walletfunnel/              the package: python -m walletfunnel {ingest|verify|simulate|analyze|report|notebook|all}
  config.py                every setting: paths, planted parameters, experiment designs
  calibrate.py             reads the State Bank PDFs and the Findex extract; the calibration targets
  simulate.py              the simulated app: installs, the funnel, monthly use, both experiments
  funnel.py                funnel, segments, the gender gap, time to each step, step models
  retention.py             monthly actives, cohorts, Kaplan-Meier survival, churn drivers
  experiments.py           experiment 1 and 2: sample-ratio check, effects, guardrails, CUPED, Holm, peeking
  advanced.py              the second layer: O'Brien-Fleming and mSPRT, Bayesian decision, uplift, Lin and the delta method,
                           follow-ups, difference-in-differences
  stats.py                 the statistics, each a few lines and tested against statsmodels or a textbook value
  recovery.py              the analysis against the planted truth, and the experiments on 20 more simulated years
  charts.py, dashboard.py, docs.py, notebook.py    the figures, the dashboard, these documents, the notebook
data/raw/                  State Bank branchless-banking PDFs and a Findex extract, with MANIFEST.json (sources, checksums)
data/processed/            every result table and summary.json
docs/                      the memo, the method, the simulation note and the figures
dashboard/dashboard.html   the interactive dashboard (one file, no server)
notebooks/                 the walkthrough notebook, with its outputs
tests/                     unit tests, planted-truth checks and checks that the results and documents are up to date
```

## Limits

- **The users are simulated.** The findings show what the analysis does with data that behave the way the simulation says; a real app would differ in every effect size, and probably in which effects exist.
- **The calibration is coarse.** Four settings match four kinds of real figure. The State Bank does not publish funnels, churn or experiments, and its "active" count includes every account opened in the last 180 days, which the calibration adjusts for with the growth in accounts (see the simulation note).
- **The churn drivers are associations,** even though the simulation planted them as causes: a real team would need an experiment to know whether steering users to a bill payment keeps them.
- **The experiments are clean by construction:** no novelty effects, no interference between users, no logging bugs (the sample-ratio check would catch the last).
- **One treated province.** The launch analysis has a single treated region, so its standard errors assume no shocks shared by a province and month; the placebo tests are the honest check on that.

---

Code under the MIT licence. State Bank of Pakistan statistics are public (cite the source); World Bank Global Findex data are CC BY 4.0.
