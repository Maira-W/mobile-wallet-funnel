# Recommendation memo: the wallet's sign-up funnel and two experiments

**For:** the product lead  ·  **Covers:** the simulated wallet app's 2025 (80,000 installs, 46,608 verified accounts, 30,197 users with a first transaction)  ·  **Data:** simulated, calibrated to State Bank of Pakistan and World Bank figures; see the last section

## The short version

1. **Ship the simpler CNIC check, with a fraud watch.** It brings about 307 more first transactions per 10,000 installs (95% CI 151 to 464). The fraud guardrail was not settled, so keep a tenth of new users on the old check for the next three months and compare fraud flags; stop the rollout if the gap passes 0.5 points. Read the Bayesian way, shipping pays as long as a fraud flag costs less than about 12 first transactions, so the team should put a number on that cost.
2. **Send the bill-payment reminder to active users.** It adds +0.16 bill payments per user a month (+14%), with no clear change in other transactions. If each reminder costs money, send it first to the top 30% of users by predicted usual bill payments, who carry most of the gain.
3. **Work on the CNIC check and the first cash-in for women,** where 88% of the gender gap opens. The data cannot say why; the next tests could be women agents for cash-in and help with CNIC verification at home, with the 30-day first transaction as the metric and women's results planned for from the start (experiment 1 shows how easily a difference between groups goes undetected).
4. **Judge channels by users still active, not installs.** Agent-assisted gives 36 users still active three months on per 100 installs and Paid social 16; if their costs per install are close, the budget should move toward Agent-assisted. (The simulated app has no cost data.)
5. **Test a bill payment as the first transaction.** Users who began with one were still active at six months 55% of the time against 42% overall, but that is an association; an onboarding test would show whether nudging people to it keeps them.
6. **Plan early stopping instead of peeking.** Daily peeking turned a 5% false-alarm rate into 33%. Weekly O'Brien-Fleming boundaries keep it near 5% (6% in simulation) and would have called the CNIC check on 5 November, 25 days early. Size guardrails as well as the main metric.
7. **Randomise the next agent launches.** By difference-in-differences the Sindh agent launch raised first cash-ins by about 7.5 points, but one treated province makes for fragile evidence (a placebo launch in Sindh in April was itself significant). Rolling the agents out to the other provinces in a random order (a stepped-wedge design) would settle it and spread the gain at the same time.
8. **Make regression adjustment and the delta method the defaults.** Adjusting for behaviour before the test cut the variance of experiment 2's estimate by 34%, as good as 1.5 times the users; and a metric counted per transaction needs the delta method (the naive standard error was 1.5 times too small).

## Why

### 1. The simpler CNIC check works; its fraud cost is not yet known

The simpler CNIC check raised first transactions within 30 days of install from 38.8% to 41.9%: +3.1 percentage points (95% CI +1.5 to +4.6; p < 0.001), about 307 more first transactions per 10,000 installs. The lift starts where the change acts: CNIC verification rose by +5.8 points.

Accounts flagged for fraud went from 0.80% to 1.13% (+0.33 points, 95% CI -0.07 to +0.73). The one-sided upper bound, +0.67 points, is above the 0.5-point margin the team set, so the test cannot rule out a rise bigger than it accepts. It was too small to settle this: it had 4,618 verified accounts per arm, where about 3,926 would pass with 80% probability if the change added no fraud, and about 41,618 if it adds as much as this test saw.

On the CNIC step itself the change helped women by +8.6 points and men by +5.6. The gap between those effects is not significant once the three dimensions tested (gender, channel and province) are corrected for (Holm p = 0.53), so this test alone cannot show that the change helps women more.

The test ran for 61 days on every install from 1 September to 31 October (7,563 treatment, 7,487 control; a sample-ratio check gives p = 0.54, so the split worked). With 7,525 installs per arm and a 37.6% baseline, it could detect a lift of 2.2 percentage points with 80% power at the 5% level.

| Metric | Role | Control | Treatment | Difference, points (95% CI) | Test |
| --- | --- | ---: | ---: | ---: | --- |
| Registered within 30 days | secondary | 81.53% | 82.10% | +0.57 (-0.66 to +1.80) | p = 0.37 |
| CNIC verified within 30 days | secondary | 58.43% | 64.27% | +5.84 (+4.29 to +7.39) | p < 0.001 |
| First cash-in within 30 days | secondary | 44.45% | 48.01% | +3.56 (+1.97 to +5.15) | p < 0.001 |
| First transaction within 30 days | primary | 38.84% | 41.91% | +3.07 (+1.51 to +4.64) | p < 0.001 |
| Accounts flagged for fraud (of verified accounts) | guardrail | 0.80% | 1.13% | +0.33 (-0.07 to +0.73) | p = 0.11 |

### 2. The bill-payment reminder works

The reminder raised bill payments in October from 1.18 to 1.29 per user (+10%). Adjusting for each user's September bill payments (CUPED) gives +0.16 per user (95% CI +0.09 to +0.23; +14%), with an interval 16% narrower than the raw comparison's (+0.03 to +0.20). Other transactions did not move clearly (+0.08 per user, 95% CI -0.18 to +0.34).

| Metric | Method | Role | Control | Treatment | Difference (95% CI) | Test |
| --- | --- | --- | ---: | ---: | ---: | --- |
| Bill payments in October per user | difference in means | primary | 1.176 | 1.292 | +0.116 (+0.033 to +0.199) | p = 0.006 |
| Bill payments in October per user | CUPED (September bill payments) | primary | 1.176 | 1.292 | +0.161 (+0.091 to +0.231) | p < 0.001 |
| Non-bill transactions in October per user | difference in means | guardrail | 5.657 | 5.736 | +0.079 (-0.184 to +0.343) | p = 0.56 |
| Bill payments in September per user (before the split) | difference in means | balance check | 1.562 | 1.474 | -0.088 (-0.174 to -0.002) | p = 0.04 |
| Paid at least one bill in October | difference in shares | secondary | 47.0% | 47.6% | +0.5 pts (-1.5 to +2.6) | p = 0.60 |
| Transacted in October | difference in shares | guardrail | 77.1% | 76.7% | -0.4 pts (-2.1 to +1.3) | p = 0.66 |

### 3. Women fall behind mostly at the CNIC check and the first cash-in

Women made a first transaction 0.82 times as often as men (33.0% against 40.4%). Most of the gap opens at two steps: the CNIC check (52% of it) and the first cash-in (37%).

The real-world anchor is the Findex gap: roughly, among Pakistanis with a phone, women own an account 0.887 times as often as men (account ownership over phone ownership, women against men). How that gap splits across the app's steps is an assumption of the simulation, so the step-by-step split shows the method rather than a fact about Pakistan.

### 4. Judge channels by the users they leave you with

Agent-assisted installs reach a first transaction most often (57%) and Paid social installs least often (27%). Counting only users still active three months after their first transaction, Agent-assisted keeps the lead: 36 per 100 installs, against 16 for Paid social, even though its users leave faster afterwards (a monthly churn 1.16 times that of organic users).

### 5. Who stays

64% of new users are still using the wallet three months after their first transaction and 42% after six. Users whose first transaction was a bill payment stay longest (55% at six months); those who began with a mobile top-up leave fastest (32%). Against a man who came in organically and began with a P2P transfer, the monthly chance of leaving is 0.68 times as high for users who began with a bill payment, 1.26 for a top-up, 0.93 for a merchant payment, 1.23 for paid-social users, 0.93 for referred users and 1.16 for users who signed up with an agent. These are associations: the model cannot say that steering new users to a bill payment would keep them.

### 6. How the team runs experiments

In 2,000 simulated A/A tests the size of experiment 1, checking the result every day and stopping at the first p < 0.05 declared a winner 33% of the time instead of 5%; weekly checks gave 19%. A constant boundary of |z| > 2.83 brings daily checking back to 3.8%, at a price: a real lift of 2.2 points is then found 60% of the time, against 79% with one look at the end.

In a replay of experiment 1 as its 30-day results arrived (1 October to 30 November), a team stopping at the first p < 0.05 would have stopped on 5 October, 56 days early, by a rule that in simulation declares a winner in 36% of tests with no real difference. Weekly O'Brien-Fleming boundaries were crossed on 5 November, 25 days before the last results came in, and the always-valid p-value fell below 0.05 on 12 October. In 2,000 simulated tests of this size, weekly O'Brien-Fleming looks kept false alarms at 6% and found a lift of the planned size 78% of the time, close to one look at the end (79%); the always-valid p-value is stricter (1% false alarms, 52% power) but may be checked at any time.

| Rule | False alarms (no real difference) | Power (a real lift of the planned size) | Median day it stops | Average days run |
| --- | ---: | ---: | ---: | ---: |
| One look at the end | 5.4% | 79% | 61 | 61 |
| Check every day, stop at p < 0.05 | 35.6% | 90% | 14 | 23 |
| Check every day, constant |z| > 2.80 | 5.3% | 62% | 29 | 41 |
| Check weekly, O'Brien-Fleming | 5.7% | 78% | 42 | 47 |
| Check every day, always-valid p (mSPRT) | 1.1% | 52% | 36 | 48 |

Repeating both experiments on 20 more simulated years shows how far one test can be trusted. The main effects were found in every year. The women's extra effect on the CNIC step, which this project's year missed, was found in 80% of them, and the fraud guardrail passed in 45% although the planted rise (0.2 points) is inside the margin: the design was underpowered for both. The second layer held up too: the Sindh difference-in-differences interval covered the planted effect in 95% of the years, and the reminder's effect on November and December, which is zero, came out significant in 5% of them, the false-alarm rate a 5% test should have.

### 7. The fraud trade-off, put in numbers

With flat priors, the chance that the simpler check raises first transactions is 99.99% (95% credible interval +1.5 to +4.6 points), and the chance that fraud flags rose by more than the 0.5-point margin is 20%. Weighing the two, shipping pays in expectation as long as a fraud flag costs less than about 12 first transactions.

| A fraud flag costs (first transactions) | Expected net per 10,000 installs | Chance shipping pays | Expected loss if shipped | Expected loss if not | Decision |
| ---: | ---: | ---: | ---: | ---: | --- |
| 5 | +178 | 96% | 2 | 179 | ship |
| 10 | +48 | 63% | 39 | 87 | ship |
| 20 | -211 | 21% | 243 | 32 | do not ship |
| 50 | -988 | 6% | 1,005 | 16 | do not ship |

### 8. Who should get the reminder, and did either change last?

Two uplift models were fitted on half of the reminder's users and judged on the other half. The model in which the reminder multiplies each user's usual bill payments did better: reminding the top 30% of users by its prediction kept an estimated 86% of the extra bill payments, against 48% for the two-model approach (one model per arm). Held-out estimates like these are noisy, and picking the better of two flatters the winner.

Users brought in by the simpler check leave no faster than the others (monthly churn risk ratio 1.00, 95% CI 0.89 to 1.12), so its extra first transactions carry through: +2.5 points more of the test's installs transacted in December. The reminder changed October and nothing after (November-December transactions -0.15 per user, 95% CI -0.69 to +0.40). Its effect on October bill payments is too weak an instrument (first-stage F = 7.5, under the usual 10) to say what one more bill payment does to later activity, so the bill-first association with retention still needs its own test.

### 9. The Sindh agent launch

The share of new accounts making a first cash-in in Sindh rose from 73.8% before the July agent launch to 80.6% after, while in the other provinces it went from 74.8% to 74.2%. Difference-in-differences with month and province effects puts the launch's effect at +7.5 points (95% CI +5.5 to +9.5). The months before July only narrowly pass the test of not drifting apart (joint test p = 0.06), and none of the 5 placebo launches in the other provinces is significant. But a placebo launch in Sindh in April, using only the months before July, also comes out significant (+3.4 points, p = 0.03): with one treated province, its own month-to-month swings can pass for an effect, so the evidence is weaker than the narrow interval suggests.

| Estimate | Accounts | Effect on cash-in, points (95% CI) | Test |
| --- | ---: | ---: | --- |
| Sindh after the launch | 41,821 | +7.5 (+5.5 to +9.5) | p < 0.001 |
| Placebo: Punjab from July | 25,419 | +1.1 (-1.1 to +3.4) | p = 0.33 |
| Placebo: KP from July | 5,543 | -0.3 (-2.9 to +2.2) | p = 0.79 |
| Placebo: Balochistan from July | 1,290 | +0.5 (-4.7 to +5.6) | p = 0.86 |
| Placebo: AJK from July | 783 | -4.9 (-11.2 to +1.5) | p = 0.13 |
| Placebo: GB from July | 219 | -9.0 (-21.9 to +3.8) | p = 0.17 |
| Placebo: Sindh from April (months before July only) | 20,161 | +3.4 (+0.4 to +6.4) | p = 0.03 |

### 10. Analysis defaults

Regression adjustment on everything known before the split (Lin's estimator) cut the variance of the reminder's estimated effect by 34%, against 29% for CUPED on September's bill payments alone: the same precision as 1.51 times the users (+0.152 bill payments per user, 95% CI +0.084 to +0.219). Counting each October transaction as an independent observation makes the standard error of the share of transactions that are bill payments 1.5 times too small (0.30 points, against 0.45 with the delta method and 0.46 from 2,000 re-randomisations of the arms): users were randomised, so users are the units.

## Risks, and what would change the advice

- **Fraud.** The guardrail is the open question. If the holdout shows the fraud-flag gap above 0.5 points, roll the CNIC change back or pair it with a second check for accounts that look risky.
- **The effects may fade.** Two months is long enough to see the sign-up effect but not whether the extra users stay; follow the treated cohort's three-month survival against the control cohort's.
- **Women's results.** Experiment 1 could not separate the effect for women from the effect for men, although the estimates differ (+8.6 against +5.6 points on the CNIC step). A test built to answer that question needs about four times the sample of one that only checks the average effect.
- **Channel costs.** The channel advice assumes similar cost per install; with real costs, compare the cost per user still active after three months.
- **The Sindh estimate rests on one province.** Something else that changed in Sindh in July would be counted as the agents' effect; a randomised order of rollout removes that doubt.

## What to measure next

1. The fraud-flag rate in the 10% holdout, every month, against the 0.5-point margin.
2. Three-month survival of experiment 1's treated cohort against its control cohort.
3. An onboarding test that suggests a bill payment as the first transaction, measured on six-month survival.
4. Tests aimed at women's verification and cash-in, sized from the start to detect a difference between women and men.

## About the data

The users in this memo are simulated, and so are both experiments and the Sindh launch. Their year was built from a model with planted behaviour and four settings tuned to real figures: women's share of accounts and the province mix from the State Bank's branchless-banking statistics (Apr-Jun 2026), the active share of accounts more than six months old (also the State Bank), and the women-to-men account ratio among phone owners (Global Findex 2024). Because every effect was planted, the analysis could be marked: its 95% intervals covered 64 of 69 planted values. The numbers here are a worked example of the decisions, not facts about a real wallet. The [simulation note](simulation_and_data.md) has the details.
