# The simulation and the data

## Why simulate

A funnel, retention and experiment analysis needs one row per user, and no Pakistani wallet provider publishes that. The World Bank's Findex survey has individual answers, but only for registered users and not for redistribution, and it has no app events. So this project simulates a wallet app's year and anchors it to the real figures that do exist. A simulation has one advantage over real data: every effect in it is known, so the analysis can be marked.

**Everything in the app is planted except four settings, which are solved so that the app matches real figures.** The planted values are plausible assumptions, chosen to make a realistic exercise. They are not estimates of any real wallet.

## The real data

`data/raw` holds the files as their sources published them; `MANIFEST.json` records each file's source, licence, retrieval time and SHA-256 checksum, and `python -m walletfunnel verify` checks them. They were first downloaded for portfolio project 1 ([pakistan-financial-inclusion](https://github.com/Maira-W/pakistan-financial-inclusion)) and copied here unchanged.

**State Bank of Pakistan, branchless-banking statistics** (five quarterly PDFs, Apr-Jun 2025 to Apr-Jun 2026). `calibrate.py` finds the national table, the province table and the accounts-by-gender table by their headings, since the layout moves between releases, and checks every quarter: the provinces must add up to the national total.

| Quarter | Accounts (million) | Active (million) | Active share | Women's share |
| --- | ---: | ---: | ---: | ---: |
| Apr-Jun 2025 | 135.9 | 62.1 | 45.7% | 31.2% |
| Jul-Sep 2025 | 141.6 | 64.9 | 45.8% | 31.8% |
| Oct-Dec 2025 | 150.8 | 66.6 | 44.2% | 31.2% |
| Jan-Mar 2026 | 157.9 | 72.1 | 45.7% | 30.4% |
| Apr-Jun 2026 | 159.4 | 74.7 | 46.9% | 31.8% |

**World Bank, Global Findex** (an extract from the World Bank's API, CC BY 4.0), Pakistan, 2024:

| Indicator (adults 15+) | Findex code | Pakistan, 2024 |
| --- | --- | ---: |
| Account | account.t.d | 27.3% |
| Account, women | account.t.d.1 | 11.9% |
| Account, men | account.t.d.2 | 42.3% |
| Own a mobile phone | con1 | 62.9% |
| Own a mobile phone, women | con1.1 | 30.1% |
| Own a mobile phone, men | con1.2 | 94.9% |
| Mobile money account | mobileaccount.t.d | 18.4% |
| Made a digital payment | g20.made | 20.2% |
| Main mobile phone is a smartphone | con9a | 32.4% |

## The calibration targets

| What the app must match | Real figure | Setting solved to meet it |
|---|---|---|
| Women's share of accounts | State Bank, Apr-Jun 2026: 31.8% | women's share of installs: 34.5% |
| Accounts, women relative to men, among people with a phone | Findex: (women's account ownership ÷ women's phone ownership) ÷ (the same for men) = 0.887 | women's log-odds at the CNIC step: -0.376 |
| Province mix of accounts | State Bank, Apr-Jun 2026 | the province mix of installs |
| Active share of accounts more than six months old | State Bank, adjusted (below): 43.8% | base monthly churn of active users: 12.3% |

| Target | Real | Simulated | Within tolerance | Set by | Source |
| --- | ---: | ---: | --- | --- | --- |
| Women's share of accounts | 31.8% | 32.1% | yes | women's share of installs (34.5%) | State Bank of Pakistan, branchless banking, Apr-Jun 2026 |
| Accounts, women relative to men, among people with a phone | 0.887 | 0.899 | yes | women's coefficient at the CNIC step (-0.376) | World Bank Global Findex 2024 |
| Share of accounts in Punjab | 61.0% | 60.8% | yes | province mix of installs | State Bank of Pakistan, branchless banking, Apr-Jun 2026 |
| Share of accounts in Sindh | 20.7% | 20.5% | yes | province mix of installs | State Bank of Pakistan, branchless banking, Apr-Jun 2026 |
| Share of accounts in KP | 13.2% | 13.3% | yes | province mix of installs | State Bank of Pakistan, branchless banking, Apr-Jun 2026 |
| Share of accounts in Balochistan | 3.0% | 3.1% | yes | province mix of installs | State Bank of Pakistan, branchless banking, Apr-Jun 2026 |
| Share of accounts in AJK | 1.7% | 1.9% | yes | province mix of installs | State Bank of Pakistan, branchless banking, Apr-Jun 2026 |
| Share of accounts in GB | 0.5% | 0.5% | yes | province mix of installs | State Bank of Pakistan, branchless banking, Apr-Jun 2026 |
| Active share of accounts more than six months old | 43.8% | 43.8% | yes | base monthly churn (12.3%) | State Bank of Pakistan, branchless banking, Apr-Jun 2026: 46.9% of all accounts active, less those opened since Oct-Dec 2025 |

**The active-share adjustment.** The State Bank counts an account as active if it was opened or used in the last 180 days, so every account opened in that time is active by definition. In Apr-Jun 2026, 46.9% of 159.4 million accounts were active. Accounts grew by 8.6 million since the end of Oct-Dec 2025 (5.4% of the total); taking those out of both the active count and the total leaves 43.8% active among older accounts. The simulated app is matched on its accounts opened at least 180 days before its data cut, counting those with a transaction in the last six months: 43.8%. If some accounts were also closed, more were opened than the growth shows and the true share would be a little lower.

**The gender ratio** is a stretch worth naming. Findex measures account and phone ownership separately, so dividing one by the other approximates account ownership among phone owners (it would be exact if everyone with an account had a phone). The app applies that ratio to the people who install it: among installs, women end with a verified account 0.887 times as often as men.

## How the app is simulated

`simulate.py`, seeded with 20251231. Every number below is in `config.py`.

1. **Installs.** 80,000 over 2025, rising through the year (the last day 1.6 times the first), 0.85 times as many on Saturdays and Sundays, and 35% more in the week before each Eid (31 March and 7 June 2025).
2. **Who installs.** Gender and province as calibrated; acquisition channel Organic 35%, Paid social 25%, Referral 20% and Agent-assisted 20%.
3. **The funnel.** Four steps, each a logistic model given the step before: registering with a phone number, CNIC verification (an account), a first cash-in, and a first transaction. The log-odds are planted, except women's at the CNIC step (in bold), which is solved by the calibration. A blank means the simulation does not use that term at that step: its true value is zero, which the analysis is not told.

| Log-odds term | Registered | CNIC verified | First cash-in | First transaction |
| --- | ---: | ---: | ---: | ---: |
| Intercept | +1.45 | +0.85 | +1.05 | +2.20 |
| Women | -0.05 | **-0.376** | -0.30 | -0.10 |
| Paid social | -0.55 | -0.15 | -0.20 | -0.10 |
| Referral | +0.30 | +0.10 | +0.15 | +0.10 |
| Agent-assisted | +1.60 | +0.90 | +0.70 | -0.30 |
| Sindh |  |  | -0.05 |  |
| KP |  |  | -0.15 |  |
| Balochistan |  |  | -0.55 |  |
| AJK |  |  | -0.20 |  |
| GB |  |  | -0.60 |  |

   Each step that happens follows the one before after a log-normal delay cut off at 30 days (median and spread on the log scale: registering 0.05 days, spread 1.2, CNIC verification 0.8 days, spread 1.3, first cash-in 3 days, spread 1.1 and first transaction 1.5 days, spread 1.2).
4. **After the first transaction.** The type of the first transaction is drawn (P2P transfer 40%, mobile top-up 28%, bill payment 20% and merchant payment 12%). Each month after that, a user may churn for good, with a chance equal to the base churn (12.3%) multiplied by planted factors: first transaction (P2P transfer 1, mobile top-up 1.25, bill payment 0.7 and merchant payment 0.9), channel (Organic 1, Paid social 1.2, Referral 0.9 and Agent-assisted 1.15) and women (1.05). Until they churn, a user transacts in a month with chance 88% (always in the month of their first transaction), and then makes a Poisson number of transactions (at least one) around their own usual rate, which varies between users (gamma, mean 9.0 a month, shape 1.6). Each user has their own mix of types around P2P transfer 38%, mobile top-up 27%, bill payment 17%, merchant payment 8% and cash-out 10%.
5. **Experiment 1.** Installs from 1 September to 31 October are split 50/50. The simpler check adds +0.30 to the log-odds of CNIC verification for men and +0.30 more for women. New accounts are flagged for fraud 0.8% of the time on the old check and 1.0% on the new one. The effect this implies on activation within 30 days, averaged over the people in the test, is +3.93 percentage points.
6. **Experiment 2.** Users who started before September and transacted in September are split 50/50 on 1 October. In October, a treated user who transacts makes 15% more bill payments than their usual rate gives: +0.173 per randomised user on average. Each user's own expected gain is saved for the uplift check. Nothing changes in November or December, and the arm plays no part in anyone's churn.
7. **The Sindh launch.** From 1 July, accounts verified in Sindh have +0.40 added to the log-odds of a first cash-in (more agents to cash in with). Over the 4,379 accounts verified in Sindh from then to the end of November, that is +6.8 percentage points on average. Nothing about it is randomised: the analysis has to compare Sindh with the other provinces.

The analysis reads only the users and their monthly transactions. The planted values are saved separately for the checks.

## Limits of the simulation

- **Four anchors, many assumptions.** The real figures fix the app's gender mix, province mix, gender gap in accounts and the activity of older accounts. The size of every step, every effect and every experiment result is an assumption.
- **Effects are as simple as they were planted:** constant over the year, the same in every province except where planted (the Sindh launch), no novelty effects, and no influence of one user on another.
- **The data are clean:** no duplicate installs, no logging gaps, no users switching phones. Real data would need that cleaning first.
- **One year, one cut.** Users who joined late in 2025 are followed for a short time, which the definitions handle (complete installs, censoring), but long-run retention is not observed.
