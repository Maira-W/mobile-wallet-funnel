# Recommendation memo: the wallet's sign-up funnel and two experiments

**For:** the product lead  ·  **Covers:** the simulated wallet app's 2025 (80,000 installs, 46,608 verified accounts, 29,869 users with a first transaction)  ·  **Data:** simulated, calibrated to State Bank of Pakistan and World Bank figures; see the last section

## The short version

1. **Ship the simpler CNIC check, with a fraud watch.** It brings about 298 more first transactions per 10,000 installs (95% CI 141 to 454). The fraud guardrail was not settled, so keep a tenth of new users on the old check for the next three months and compare fraud flags; stop the rollout if the gap passes 0.5 points.
2. **Send the bill-payment reminder to active users.** It adds +0.16 bill payments per user a month (+13%), with no clear change in other transactions.
3. **Work on the CNIC check and the first cash-in for women,** where 89% of the gender gap opens. The data cannot say why; the next tests could be women agents for cash-in and help with CNIC verification at home, with the 30-day first transaction as the metric and women's results planned for from the start (experiment 1 shows how easily a difference between groups goes undetected).
4. **Judge channels by users still active, not installs.** Agent-assisted gives 35 users still active three months on per 100 installs and Paid social 16; if their costs per install are close, the budget should move toward Agent-assisted. (The simulated app has no cost data.)
5. **Test a bill payment as the first transaction.** Users who began with one were still active at six months 55% of the time against 42% overall, but that is an association; an onboarding test would show whether nudging people to it keeps them.
6. **Decide experiment lengths in advance and do not stop at the first good day.** Daily peeking turned a 5% false-alarm rate into 33%; if the team must look early, use a boundary such as |z| > 2.89. Size guardrails as well as the main metric.

## Why

### 1. The simpler CNIC check works; its fraud cost is not yet known

The simpler CNIC check raised first transactions within 30 days of install from 38.1% to 41.1%: +3.0 percentage points (95% CI +1.4 to +4.5; p < 0.001), about 298 more first transactions per 10,000 installs. The lift starts where the change acts: CNIC verification rose by +5.8 points.

Accounts flagged for fraud went from 0.80% to 1.13% (+0.33 points, 95% CI -0.07 to +0.73). The one-sided upper bound, +0.67 points, is above the 0.5-point margin the team set, so the test cannot rule out a rise bigger than it accepts. It was too small to settle this: it had 4,618 verified accounts per arm, where about 3,926 would pass with 80% probability if the change added no fraud, and about 41,618 if it adds as much as this test saw.

On the CNIC step itself the change helped women by +8.6 points and men by +5.6. The gap between those effects is not significant once the three dimensions tested (gender, channel and province) are corrected for (Holm p = 0.53), so this test alone cannot show that the change helps women more.

The test ran for 61 days on every install from 1 September to 31 October (7,563 treatment, 7,487 control; a sample-ratio check gives p = 0.54, so the split worked). With 7,525 installs per arm and a 37.4% baseline, it could detect a lift of 2.2 percentage points with 80% power at the 5% level.

| Metric | Role | Control | Treatment | Difference, points (95% CI) | Test |
| --- | --- | ---: | ---: | ---: | --- |
| Registered within 30 days | secondary | 81.53% | 82.10% | +0.57 (-0.66 to +1.80) | p = 0.37 |
| CNIC verified within 30 days | secondary | 58.43% | 64.27% | +5.84 (+4.29 to +7.39) | p < 0.001 |
| First cash-in within 30 days | secondary | 43.62% | 47.03% | +3.41 (+1.82 to +5.00) | p < 0.001 |
| First transaction within 30 days | primary | 38.08% | 41.06% | +2.98 (+1.41 to +4.54) | p < 0.001 |
| Accounts flagged for fraud (of verified accounts) | guardrail | 0.80% | 1.13% | +0.33 (-0.07 to +0.73) | p = 0.11 |

### 2. The bill-payment reminder works

The reminder raised bill payments in October from 1.21 to 1.35 per user (+12%). Adjusting for each user's September bill payments (CUPED) gives +0.16 per user (95% CI +0.09 to +0.23; +13%), with an interval 16% narrower than the raw comparison's (+0.06 to +0.23). Other transactions did not move clearly (+0.12 per user, 95% CI -0.15 to +0.38).

| Metric | Method | Role | Control | Treatment | Difference (95% CI) | Test |
| --- | --- | --- | ---: | ---: | ---: | --- |
| Bill payments in October per user | difference in means | primary | 1.211 | 1.355 | +0.144 (+0.058 to +0.230) | p = 0.001 |
| Bill payments in October per user | CUPED (September bill payments) | primary | 1.211 | 1.355 | +0.160 (+0.088 to +0.232) | p < 0.001 |
| Non-bill transactions in October per user | difference in means | guardrail | 5.641 | 5.757 | +0.116 (-0.147 to +0.379) | p = 0.39 |
| Bill payments in September per user (before the split) | difference in means | balance check | 1.542 | 1.513 | -0.029 (-0.113 to +0.054) | p = 0.49 |
| Paid at least one bill in October | difference in shares | secondary | 47.2% | 49.2% | +2.0 pts (-0.1 to +4.0) | p = 0.06 |
| Transacted in October | difference in shares | guardrail | 76.6% | 77.3% | +0.7 pts (-1.0 to +2.4) | p = 0.42 |

### 3. Women fall behind mostly at the CNIC check and the first cash-in

Women made a first transaction 0.81 times as often as men (32.6% against 40.1%). Most of the gap opens at two steps: the CNIC check (51% of it) and the first cash-in (37%).

The real-world anchor is the Findex gap: roughly, among Pakistanis with a phone, women own an account 0.887 times as often as men (account ownership over phone ownership, women against men). How that gap splits across the app's steps is an assumption of the simulation, so the step-by-step split shows the method rather than a fact about Pakistan.

### 4. Judge channels by the users they leave you with

Agent-assisted installs reach a first transaction most often (57%) and Paid social installs least often (26%). Counting only users still active three months after their first transaction, Agent-assisted keeps the lead: 35 per 100 installs, against 16 for Paid social, even though its users leave faster afterwards (a monthly churn 1.16 times that of organic users).

### 5. Who stays

64% of new users are still using the wallet three months after their first transaction and 42% after six. Users whose first transaction was a bill payment stay longest (55% at six months); those who began with a mobile top-up leave fastest (32%). Against a man who came in organically and began with a P2P transfer, the monthly chance of leaving is 0.69 times as high for users who began with a bill payment, 1.26 for a top-up, 0.93 for a merchant payment, 1.22 for paid-social users, 0.92 for referred users and 1.16 for users who signed up with an agent. These are associations: the model cannot say that steering new users to a bill payment would keep them.

### 6. How the team runs experiments

In 2,000 simulated A/A tests the size of experiment 1, checking the result every day and stopping at the first p < 0.05 declared a winner 33% of the time instead of 5%; weekly checks gave 18%. A constant boundary of |z| > 2.89 brings daily checking back to 4.2%, at a price: a real lift of 2.2 points is then found 58% of the time, against 80% with one look at the end.

Repeating both experiments on 20 more simulated years shows how far one test can be trusted. The main effects were found in every year. The women's extra effect on the CNIC step, which this project's year missed, was found in 80% of them, and the fraud guardrail passed in 45% although the planted rise (0.2 points) is inside the margin: the design was underpowered for both.

## Risks, and what would change the advice

- **Fraud.** The guardrail is the open question. If the holdout shows the fraud-flag gap above 0.5 points, roll the CNIC change back or pair it with a second check for accounts that look risky.
- **The effects may fade.** Two months is long enough to see the sign-up effect but not whether the extra users stay; follow the treated cohort's three-month survival against the control cohort's.
- **Women's results.** Experiment 1 could not separate the effect for women from the effect for men, although the estimates differ (+8.6 against +5.6 points on the CNIC step). A test built to answer that question needs about four times the sample of one that only checks the average effect.
- **Channel costs.** The channel advice assumes similar cost per install; with real costs, compare the cost per user still active after three months.

## What to measure next

1. The fraud-flag rate in the 10% holdout, every month, against the 0.5-point margin.
2. Three-month survival of experiment 1's treated cohort against its control cohort.
3. An onboarding test that suggests a bill payment as the first transaction, measured on six-month survival.
4. Tests aimed at women's verification and cash-in, sized from the start to detect a difference between women and men.

## About the data

The users in this memo are simulated. Their year was built from a model with planted behaviour and four settings tuned to real figures: women's share of accounts and the province mix from the State Bank's branchless-banking statistics (Apr-Jun 2026), the active share of accounts more than six months old (also the State Bank), and the women-to-men account ratio among phone owners (Global Findex 2024). Because every effect was planted, the analysis could be marked: its 95% intervals covered 54 of 58 planted values. The numbers here are a worked example of the decisions, not facts about a real wallet. The [simulation note](simulation_and_data.md) has the details.
