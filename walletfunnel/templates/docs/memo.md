# Recommendation memo: the wallet's sign-up funnel and two experiments

**For:** the product lead  ·  **Covers:** the simulated wallet app's 2025 ({{installs:,}} installs, {{verified:,}} verified accounts, {{activated:,}} users with a first transaction)  ·  **Data:** simulated, calibrated to State Bank of Pakistan and World Bank figures; see the last section

## The short version

{{recommendations}}

## Why

### 1. {{exp1_heading}}

{{finding_exp1}}

{{finding_fraud}}

{{finding_exp1_gender}}

The test ran for {{exp1_days}} days on every install from 1 September to 31 October ({{exp1_treatment:,}} treatment, {{exp1_control:,}} control; a sample-ratio check gives p = {{exp1_srm_p}}, so the split worked). With {{exp1_per_arm}} installs per arm and a {{exp1_baseline}} baseline, it could detect a lift of {{exp1_mde}} percentage points with {{power}} power at the 5% level.

{{exp1_table}}

### 2. {{exp2_heading}}

{{finding_exp2}}

{{exp2_table}}

### 3. {{gender_heading}}

{{finding_gender}}

The real-world anchor is the Findex gap: roughly, among Pakistanis with a phone, women own an account {{real_ratio}} times as often as men (account ownership over phone ownership, women against men). How that gap splits across the app's steps is an assumption of the simulation, so the step-by-step split shows the method rather than a fact about Pakistan.

### 4. Judge channels by the users they leave you with

{{finding_channels}}

### 5. Who stays

{{finding_retention}} {{finding_churn}}

### 6. How the team runs experiments

{{finding_peeking}}

{{finding_sequential}}

{{seq_table}}

{{finding_repeats}}

### 7. The fraud trade-off, put in numbers

{{finding_bayes}}

{{bayes_table}}

### 8. Who should get the reminder, and did either change last?

{{finding_uplift}}

{{finding_follow_ups}}

### 9. The Sindh agent launch

{{finding_launch}}

{{launch_table}}

### 10. Analysis defaults

{{finding_adjustment}} {{finding_per_transaction}}

## Risks, and what would change the advice

- {{risk_fraud}}
- **The effects may fade.** Two months is long enough to see the sign-up effect but not whether the extra users stay; follow the treated cohort's three-month survival against the control cohort's.
- {{risk_women}}
- **Channel costs.** The channel advice assumes similar cost per install; with real costs, compare the cost per user still active after three months.
- **The Sindh estimate rests on one province.** Something else that changed in Sindh in July would be counted as the agents' effect; a randomised order of rollout removes that doubt.

## What to measure next

{{measure_next}}

## About the data

The users in this memo are simulated, and so are both experiments and the Sindh launch. Their year was built from a model with planted behaviour and four settings tuned to real figures: women's share of accounts and the province mix from the State Bank's branchless-banking statistics ({{quarter_label}}), the active share of accounts more than six months old (also the State Bank), and the women-to-men account ratio among phone owners (Global Findex {{findex_year}}). Because every effect was planted, the analysis could be marked: its 95% intervals covered {{recovered}} of {{quantities}} planted values. The numbers here are a worked example of the decisions, not facts about a real wallet. The [simulation note](simulation_and_data.md) has the details.
