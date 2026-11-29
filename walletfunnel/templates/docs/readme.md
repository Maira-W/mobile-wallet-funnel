# Mobile-wallet funnel

**Where sign-ups to a Pakistani mobile wallet drop out, who keeps using it, and what two product experiments found: a simulated app, calibrated to State Bank of Pakistan and World Bank figures, analysed the way a product team would, with planted truths that show the analysis gets the right answers.**

[![tests](https://github.com/Maira-W/mobile-wallet-funnel/actions/workflows/ci.yml/badge.svg)](https://github.com/Maira-W/mobile-wallet-funnel/actions/workflows/ci.yml) [![licence: MIT](https://img.shields.io/badge/licence-MIT-blue.svg)](LICENSE) [![dashboard](https://img.shields.io/badge/dashboard-live-2a78d6.svg)]({{dashboard_url}})

**Interactive dashboard: {{dashboard_url}}**  ·  [Recommendation memo](docs/recommendation_memo.md)  ·  [Method](docs/methodology.md)  ·  [Simulation and data](docs/simulation_and_data.md)  ·  [Walkthrough notebook](notebooks/wallet_funnel_walkthrough.ipynb)

> **The users are simulated; the anchors are real.** No wallet provider publishes data on its users, so this project builds a wallet app's year ({{installs:,}} installs in 2025) from a model whose behaviour is known because it was planted. Four of its settings are tuned so that the app matches real Pakistani figures: women's share of accounts ({{real_female_share}}) and the mix of accounts across provinces, from the State Bank's branchless-banking statistics for {{quarter_label}}; the share of accounts still in use ({{real_active_mature}} of accounts more than six months old); and how much less often women than men own an account among people with a phone (Global Findex {{findex_year}}: {{real_ratio}} times). Everything else, including every effect the analysis finds, is an assumption. The findings describe the simulated app, not any real one; what carries over is the method, and the checks that show it works.

## The questions

1. Between installing the app and making a first transaction, where do people drop out, and where do women fall behind men?
2. After the first transaction, who keeps using the wallet?
3. Did two product changes work, a simpler CNIC (national identity card) check and a bill-payment reminder, and how sure can a team be?

## What the analysis found

**The funnel.** {{finding_funnel}}

![Share of installs reaching each step within 30 days](docs/figures/01_funnel.png)

**Women and men.** {{finding_gender}} Only the overall gap is anchored to real data (Findex); how it splits across the steps is an assumption of the simulation.

![Women's conversion relative to men's at each step, and each step's share of the gap](docs/figures/03_gender_gap.png)

**Channels.** {{finding_channels}}

**Who stays.** {{finding_retention}} {{finding_churn}}

![Share of users still active, by the type of their first transaction](docs/figures/06_survival_by_first_transaction.png)

**Experiment 1, a simpler CNIC check** ({{exp1_installs:,}} installs in September and October, split at random). {{finding_exp1}} {{finding_fraud}} {{finding_exp1_gender}}

![Experiment 1: effects on each step, and the fraud guardrail](docs/figures/09_experiment1.png)

**Experiment 2, a bill-payment reminder** ({{exp2_users:,}} active users, split on 1 October). {{finding_exp2}}

**Peeking.** {{finding_peeking}}

## What to do

{{recommendations}}

The [memo](docs/recommendation_memo.md) gives the reasoning, the risks and what to measure next.

## Going further

A second layer asks what a stronger experimentation team would add.

**Stopping early, properly.** {{finding_sequential}}

![Experiment 1 replayed as its results arrived, and five ways to run a test](docs/figures/16_sequential.png)

**A Bayesian reading.** {{finding_bayes}}

**Who to remind.** {{finding_uplift}}

![The reminder's effect by predicted uplift, and the share of its effect kept when fewer users are reminded](docs/figures/18_uplift.png)

**Sharper estimates, honest errors.** {{finding_adjustment}} {{finding_per_transaction}}

**Did it last?** {{finding_follow_ups}}

**A launch that was not randomised.** {{finding_launch}}

![Event study and placebo launches for the Sindh agent launch](docs/figures/21_sindh_launch.png)

## Is the analysis right? It was marked against the truth

{{finding_checks}}

![Each estimate's distance from the planted value, in standard errors](docs/figures/13_truth_recovery.png)

{{finding_repeats}}

![The experiments repeated on 20 more simulated years](docs/figures/14_repeated_experiments.png)

{{finding_uplift_truth}}

## What is real and what is simulated

| | Real (in `data/raw`, checked against SHA-256 checksums) | Planted or simulated |
|---|---|---|
| The users | none: no public data of this kind exists | {{installs:,}} installs in 2025, their sign-up steps and every month's transactions |
| Who they are | women's share of accounts and the province mix (State Bank, {{quarter_label}}) | acquisition channels and their mix |
| The funnel | how much less often women than men end with an account (Findex {{findex_year}}) | every other step effect, and how long each step takes |
| After the first transaction | the active share of accounts more than six months old (State Bank) | what drives churn, how often people transact, what they pay for |
| The experiments | none | both changes and their effects, the fraud guardrail, who was eligible |
| The Sindh launch | none | more cash-in agents in Sindh from {{launch_start}} and their effect on first cash-ins |

The [simulation note](docs/simulation_and_data.md) lists every planted value and shows the simulated app beside each real target ({{calibration_met}} of {{calibration_targets}} met within tolerance).

## Run it

```bash
pip install -r requirements.txt
python -m walletfunnel verify      # every raw file is present and matches its checksum
python -m walletfunnel all         # simulate the app, run the analysis, draw the figures, build the dashboard, write these documents
pip install -r requirements-dev.txt && pytest -q
```

`python -m walletfunnel simulate` rebuilds the simulated users from the raw files and the fixed seed ({{seed}}) in under a minute, so they are not stored; every table the documents and the dashboard use is in `data/processed`. `python -m walletfunnel notebook` re-runs the walkthrough notebook (it needs `requirements-notebook.txt`).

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
