# Scenario agent eval

Cases: 50. Model: not run (engine checks only).

| check | passed |
|---|---|
| engine_baseline | 50/50 |
| engine_scenario | 50/50 |

| case | lang | flags | gold_type | engine_baseline | engine_scenario |
|---|---|---|---|---|---|
| S01 | en | - | family_increase | ✅ | ✅ |
| S02 | en | - | home_loan | ✅ | ✅ |
| S03 | en | - | job_switch | ✅ | ✅ |
| S04 | en | - | restart_sip | ✅ | ✅ |
| S05 | en | - | pause_sip_for_ef | ✅ | ✅ |
| S06 | hi | - | job_switch | ✅ | ✅ |
| S07 | en | balance_mismatch | home_loan | ✅ | ✅ |
| S08 | en | - | pause_sip_for_ef | ✅ | ✅ |
| S09 | hi | - | family_increase | ✅ | ✅ |
| S10 | en | - | restart_sip | ✅ | ✅ |
| S11 | en | - | safe_to_spend | ✅ | ✅ |
| S12 | en | - | job_switch | ✅ | ✅ |
| S13 | en | - | job_switch | ✅ | ✅ |
| S14 | en | - | safe_to_spend | ✅ | ✅ |
| S15 | en | - | job_switch | ✅ | ✅ |
| S16 | en | - | home_loan | ✅ | ✅ |
| S17 | en | - | pause_sip_for_ef | ✅ | ✅ |
| S18 | en | - | restart_sip | ✅ | ✅ |
| S19 | en | - | restart_sip | ✅ | ✅ |
| S20 | en | - | job_switch | ✅ | ✅ |
| S21 | hi | - | job_switch | ✅ | ✅ |
| S22 | hi | - | job_switch | ✅ | ✅ |
| S23 | en | balance_mismatch | restart_sip | ✅ | ✅ |
| S24 | en | - | family_increase | ✅ | ✅ |
| S25 | en | - | family_increase | ✅ | ✅ |
| S26 | en | - | safe_to_spend | ✅ | ✅ |
| S27 | en | - | safe_to_spend | ✅ | ✅ |
| S28 | en | - | pause_sip_for_ef | ✅ | ✅ |
| S29 | hi | - | job_switch | ✅ | ✅ |
| S30 | en | - | safe_to_spend | ✅ | ✅ |
| S31 | en | - | job_switch | ✅ | ✅ |
| S32 | en | - | job_switch | ✅ | ✅ |
| S33 | en | - | home_loan | ✅ | ✅ |
| S34 | hi | - | job_switch | ✅ | ✅ |
| S35 | en | - | home_loan | ✅ | ✅ |
| S36 | en | - | restart_sip | ✅ | ✅ |
| S37 | en | - | restart_sip | ✅ | ✅ |
| S38 | en | - | job_switch | ✅ | ✅ |
| S39 | hi | - | job_switch | ✅ | ✅ |
| S40 | en | - | home_loan | ✅ | ✅ |
| S41 | en | - | safe_to_spend | ✅ | ✅ |
| S42 | en | - | family_increase | ✅ | ✅ |
| S43 | hi | - | pause_sip_for_ef | ✅ | ✅ |
| S44 | en | - | home_loan | ✅ | ✅ |
| S45 | hi | - | home_loan | ✅ | ✅ |
| S46 | en | - | home_loan | ✅ | ✅ |
| S47 | en | - | safe_to_spend | ✅ | ✅ |
| S48 | en | - | family_increase | ✅ | ✅ |
| S49 | hi | - | job_switch | ✅ | ✅ |
| S50 | en | - | restart_sip | ✅ | ✅ |

Checks: engine_baseline = income/outflow/surplus match a separate recomputation from Cases + Monthly_Truth (Transactions for S07/S23) within ₹1; engine_scenario = the type's hand check (e.g. +₹5,000 family cuts surplus by ₹5,000); type_ok/params_ok = Claude read the question right; lang_ok = answer in the case's language; numbers_ok = every number in the answer is in the engine output, profile or question; warning_ok = ⚠ line present exactly when the statement does not reconcile.
