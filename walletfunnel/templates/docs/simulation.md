# The simulation and the data

## Why simulate

A funnel, retention and experiment analysis needs one row per user, and no Pakistani wallet provider publishes that. The World Bank's Findex survey has individual answers, but only for registered users and not for redistribution, and it has no app events. So this project simulates a wallet app's year and anchors it to the real figures that do exist. A simulation has one advantage over real data: every effect in it is known, so the analysis can be marked.

**Everything in the app is planted except four settings, which are solved so that the app matches real figures.** The planted values are plausible assumptions, chosen to make a realistic exercise. They are not estimates of any real wallet.

## The real data

`data/raw` holds the files as their sources published them; `MANIFEST.json` records each file's source, licence, retrieval time and SHA-256 checksum, and `python -m walletfunnel verify` checks them. They were first downloaded for portfolio project 1 ([pakistan-financial-inclusion](https://github.com/Maira-W/pakistan-financial-inclusion)) and copied here unchanged.

**State Bank of Pakistan, branchless-banking statistics** (five quarterly PDFs, Apr-Jun 2025 to Apr-Jun 2026). `calibrate.py` finds the national table, the province table and the accounts-by-gender table by their headings, since the layout moves between releases, and checks every quarter: the provinces must add up to the national total.

{{sbp_table}}

**World Bank, Global Findex** (an extract from the World Bank's API, CC BY 4.0), Pakistan, {{findex_year}}:

{{findex_table}}

## The calibration targets

| What the app must match | Real figure | Setting solved to meet it |
|---|---|---|
| Women's share of accounts | State Bank, {{quarter_label}}: {{real_female_share}} | women's share of installs: {{female_share_installs}} |
| Accounts, women relative to men, among people with a phone | Findex: (women's account ownership ÷ women's phone ownership) ÷ (the same for men) = {{real_ratio}} | women's log-odds at the CNIC step: {{step2_female}} |
| Province mix of accounts | State Bank, {{quarter_label}} | the province mix of installs |
| Active share of accounts more than six months old | State Bank, adjusted (below): {{real_active_mature}} | base monthly churn of active users: {{base_churn}} |

{{calibration_table}}

**The active-share adjustment.** The State Bank counts an account as active if it was opened or used in the last 180 days, so every account opened in that time is active by definition. In {{quarter_label}}, {{real_active}} of {{real_accounts}} accounts were active. Accounts grew by {{real_new_6m}} since the end of {{growth_since}} ({{real_new_share}} of the total); taking those out of both the active count and the total leaves {{real_active_mature}} active among older accounts. The simulated app is matched on its accounts opened at least 180 days before its data cut, counting those with a transaction in the last six months: {{sim_active_mature}}. If some accounts were also closed, more were opened than the growth shows and the true share would be a little lower.

**The gender ratio** is a stretch worth naming. Findex measures account and phone ownership separately, so dividing one by the other approximates account ownership among phone owners (it would be exact if everyone with an account had a phone). The app applies that ratio to the people who install it: among installs, women end with a verified account {{real_ratio}} times as often as men.

## How the app is simulated

`simulate.py`, seeded with {{seed}}. Every number below is in `config.py`.

1. **Installs.** {{installs:,}} over 2025, rising through the year (the last day {{growth}} times the first), {{weekend}} times as many on Saturdays and Sundays, and {{eid_lift}} more in the week before each Eid (31 March and 7 June 2025).
2. **Who installs.** Gender and province as calibrated; acquisition channel {{channel_mix}}.
3. **The funnel.** Four steps, each a logistic model given the step before: registering with a phone number, CNIC verification (an account), a first cash-in, and a first transaction. The log-odds are planted, except women's at the CNIC step (in bold), which is solved by the calibration. A blank means the simulation does not use that term at that step: its true value is zero, which the analysis is not told.

{{steps_table}}

   Each step that happens follows the one before after a log-normal delay cut off at 30 days (median and spread on the log scale: {{delays}}).
4. **After the first transaction.** The type of the first transaction is drawn ({{first_type_mix}}). Each month after that, a user may churn for good, with a chance equal to the base churn ({{base_churn}}) multiplied by planted factors: first transaction ({{churn_first}}), channel ({{churn_channel}}) and women ({{churn_female}}). Until they churn, a user transacts in a month with chance {{active_engaged}} (always in the month of their first transaction), and then makes a Poisson number of transactions (at least one) around their own usual rate, which varies between users (gamma, mean {{txn_mean}} a month, shape {{txn_shape}}). Each user has their own mix of types around {{type_mix}}.
5. **Experiment 1.** Installs from 1 September to 31 October are split 50/50. The simpler check adds {{exp1_effect}} to the log-odds of CNIC verification for men and {{exp1_extra}} more for women. New accounts are flagged for fraud {{fraud_control}} of the time on the old check and {{fraud_treated}} on the new one. The effect this implies on activation within 30 days, averaged over the people in the test, is {{true_exp1_ate}} percentage points.
6. **Experiment 2.** Users who started before September and transacted in September are split 50/50 on 1 October. In October, a treated user who transacts makes {{exp2_effect}} more bill payments than their usual rate gives: {{true_exp2_ate}} per randomised user on average. Each user's own expected gain is saved for the uplift check. Nothing changes in November or December, and the arm plays no part in anyone's churn.
7. **The Sindh launch.** From {{launch_start}}, accounts verified in Sindh have {{launch_logit}} added to the log-odds of a first cash-in (more agents to cash in with). Over the {{launch_accounts}} accounts verified in Sindh from then to the end of November, that is {{launch_true_att}} percentage points on average. Nothing about it is randomised: the analysis has to compare Sindh with the other provinces.

The analysis reads only the users and their monthly transactions. The planted values are saved separately for the checks.

## Limits of the simulation

- **Four anchors, many assumptions.** The real figures fix the app's gender mix, province mix, gender gap in accounts and the activity of older accounts. The size of every step, every effect and every experiment result is an assumption.
- **Effects are as simple as they were planted:** constant over the year, the same in every province except where planted (the Sindh launch), no novelty effects, and no influence of one user on another.
- **The data are clean:** no duplicate installs, no logging gaps, no users switching phones. Real data would need that cleaning first.
- **One year, one cut.** Users who joined late in 2025 are followed for a short time, which the definitions handle (complete installs, censoring), but long-run retention is not observed.
