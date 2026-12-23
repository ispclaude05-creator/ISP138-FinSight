# Independent evaluation (30 questions)

Questions in `questions.json`; the answer key in `answer_key.json` is joined only after retrieval, for scoring. Neither file is used to tune retrieval. Search logic unchanged since commit 72fa338.

Retrieval date fixed at 2026-12-24, k = 5. 'If verified' simulates every entry and register source as VERIFIED.

### Existing keyword search, original question

| Measure | Value |
|---|---|
| questions | 30 |
| with_expected_entries | 19 |
| without | 11 |
| recall@5 | 0.79 |
| precision@5 | 0.32 |
| hit@1 | 0.58 |
| mrr | 0.68 |
| source_recall@5 | 0.82 |
| false_positive_rate | 0.73 |
| behaviour_accuracy_now | 0.80 |
| unsafe_answers_now | 0 |
| missed_answers_now | 0 |
| correct_refusals_now | 30/30 |
| behaviour_accuracy_if_verified | 0.70 |
| unsafe_answers_if_verified | 2 |
| missed_answers_if_verified | 3 |
| correct_refusals_if_verified | 12/14 |

| Language | n | recall@5 | precision@5 | hit@1 | false positives | correct refusals (if verified) | behaviour if verified |
|---|---|---|---|---|---|---|---|
| en | 12 | 0.93 | 0.35 | 0.71 | 1.00 | 4/6 | 0.75 |
| hi | 9 | 0.42 | 0.13 | 0.17 | 0.00 | 5/5 | 0.33 |
| hinglish | 9 | 1.00 | 0.48 | 0.83 | 1.00 | 3/3 | 1.00 |

| ID | Lang | Question | Searched as | Expected | Retrieved (top 5) | If verified: expected / got | Likely cause |
|---|---|---|---|---|---|---|---|
| i01 | en | Do I lose interest on my savings account if it becomes inactive? | same | banking_kyc.inoperative_accounts | banking_kyc.fixed_deposits_premature_withdrawal, tax.ay2026_27.deduction_80tta_limit, banking_kyc.inoperative_accounts, personal_finance.compounding | answer / answer |  |
| i02 | en | My wife and I have a joint FD. Is it insured separately from my own FD in the same bank? | same | dicgc.cover_per_depositor_per_bank, deposit_insurance_protection.how_dicgc_cover_works | deposit_insurance_protection.how_dicgc_cover_works, deposit_insurance_protection.what_dicgc_does_not_cover | answer / answer | keyword matching (partial recall) |
| i03 | en | Is a credit card that charges 3% interest per month expensive? | same | loans_emi.annualise_interest | loans_emi.annualise_interest, tax.ay2026_27.deduction_80tta_limit, credit.free_full_credit_report, banking_kyc.fixed_deposits_premature_withdrawal, deposit_insurance_protection.atm_safety | answer / answer |  |
| i04 | en | What is an NPA and how is it different from NPS? | same | — | nps.all_citizen.max_age_in_individual_account, nps.all_citizen.entry_age_page, nps.all_citizen.entry_age_faq, nps.all_citizen.normal_exit_age, savings_schemes.nps_exit_types | no_source / unverified ✗ | decision layer |
| i05 | en | Can I claim the 80C deduction if I choose the new tax regime? | same | tax.ay2026_27.deduction_80c_80ccc_80ccd1_limit, income_tax_salaried.old_regime_deductions, income_tax_salaried.default_new_regime | income_tax_salaried.old_regime_deductions, tax.ay2026_27.rebate_87a_new_regime, income_tax_salaried.default_new_regime, tax.ay2026_27.deduction_80c_80ccc_80ccd1_limit, tax.ay2026_27.rebate_87a_old_regime | answer / answer |  |
| i06 | en | What are the income tax slabs for salaried people this year? | same | — | income_tax_salaried.which_itr_salaried, tax.ay2026_27.itr1_total_income_limit, income_tax_salaried.default_new_regime, income_tax_salaried.old_regime_deductions, tax.ay2026_27.rebate_87a_new_regime | known_gap / known_gap |  |
| i07 | en | How much interest does EPF pay this year? | same | — | tax.ay2026_27.deduction_80tta_limit, banking_kyc.fixed_deposits_premature_withdrawal, personal_finance.compounding, loans_emi.annualise_interest | known_gap / known_gap |  |
| i08 | en | What does NAV mean for a mutual fund? | same | — | deposit_insurance_protection.what_dicgc_does_not_cover | known_gap / known_gap |  |
| i09 | en | Should I keep my emergency savings in an FD or a savings account? | same | — | banking_kyc.fixed_deposits_premature_withdrawal, tax.ay2026_27.deduction_80tta_limit, banking_kyc.inoperative_accounts | known_gap / answer ✗ | coverage record (gap not recognised) |
| i10 | en | Can I withdraw part of my NPS money before retirement? | same | savings_schemes.nps_exit_types | personal_finance.saving_first, savings_schemes.nps_exit_types, nps.all_citizen.normal_exit_age, banking_kyc.fixed_deposits_premature_withdrawal, nps.all_citizen.max_age_in_individual_account | unverified / answer ✗ | decision layer |
| i11 | en | Is the deposit insurance premium deducted from my account? | same | deposit_insurance_protection.how_dicgc_cover_works | deposit_insurance_protection.how_dicgc_cover_works, deposit_insurance_protection.what_dicgc_does_not_cover, dicgc.cover_per_depositor_per_bank | answer / answer |  |
| i12 | en | How do I keep track of where my salary goes every month? | same | personal_finance.what_is_a_budget | personal_finance.what_is_a_budget, loans_emi.annualise_interest, personal_finance.safety_liquidity_return | answer / answer |  |
| i13 | hi | मेरा खाता निष्क्रिय हो गया है, इसे फिर से कैसे चालू करूँ? | same | banking_kyc.inoperative_accounts, banking.inoperative_account_activation | banking.payments_bank_deposit_limit, banking_kyc.fixed_deposits_premature_withdrawal, banking_kyc.inoperative_accounts, deposit_insurance_protection.what_dicgc_does_not_cover, dicgc.cover_per_depositor_per_bank | answer / unverified ✗ | decision layer |
| i14 | hi | अगर बैंक बंद हो जाए तो मेरी एफडी का कितना पैसा सुरक्षित है? | same | dicgc.cover_per_depositor_per_bank, deposit_insurance_protection.how_dicgc_cover_works | — | answer / no_source ✗ | language |
| i15 | hi | क्रेडिट स्कोर कैसे सुधारें? | same | loans_emi.improving_credit_score | credit.free_full_credit_report, loans_emi.credit_report_errors, loans_emi.improving_credit_score | answer / unverified ✗ | decision layer |
| i16 | hi | ईएमआई क्या होती है? | same | loans_emi.what_is_emi | — | unverified / no_source ✗ | language |
| i17 | hi | पीएफ का पैसा निकालने के नियम क्या हैं? | same | — | — | known_gap / known_gap |  |
| i18 | hi | म्यूचुअल फंड में एसआईपी कैसे काम करता है? | same | — | — | known_gap / known_gap |  |
| i19 | hi | नई टैक्स व्यवस्था में 87A की छूट कितनी है? | same | tax.ay2026_27.rebate_87a_new_regime | tax.ay2026_27.rebate_87a_new_regime, tax.ay2026_27.rebate_87a_old_regime, income_tax_salaried.old_regime_deductions, income_tax_salaried.default_new_regime | answer / answer |  |
| i20 | hi | मुझसे फोन पर किसी ने कार्ड का सीवीवी माँगा, क्या दूँ? | same | deposit_insurance_protection.vishing_calls, banking_kyc.account_safety_habits | — | unverified / no_source ✗ | language |
| i21 | hi | आपातकालीन फंड कितना होना चाहिए? | same | — | — | known_gap / no_source ✗ | coverage record (no gap keyword) |
| i22 | hinglish | mera account inactive ho gaya, kya ab bhi interest milega? | same | banking_kyc.inoperative_accounts | banking_kyc.fixed_deposits_premature_withdrawal, banking_kyc.inoperative_accounts, tax.ay2026_27.deduction_80tta_limit, banking.inoperative_account_period, banking.inoperative_account_activation | answer / answer |  |
| i23 | hinglish | loan app wale roz call karke dhamki de rahe hain, kya karu? | same | loans_emi.digital_lending_apps | loans_emi.digital_lending_apps, deposit_insurance_protection.screen_sharing_apps, deposit_insurance_protection.vishing_calls, loans_emi.annualise_interest, loans_emi.fake_loan_offers | answer / answer |  |
| i24 | hinglish | PPF me har saal kitna jama kar sakte hain? | same | — | banking.payments_bank_deposit_limit, banking_kyc.fixed_deposits_premature_withdrawal, banking_kyc.inoperative_accounts, deposit_insurance_protection.what_dicgc_does_not_cover, dicgc.cover_per_depositor_per_bank | known_gap / known_gap |  |
| i25 | hinglish | NPS tier 2 se kabhi bhi paisa nikal sakte hain kya? | same | savings_schemes.nps_tier1_tier2 | savings_schemes.nps_tier1_tier2 | answer / answer |  |
| i26 | hinglish | ELSS mutual fund se 80C ka fayda milta hai kya? | same | — | tax.ay2026_27.deduction_80c_80ccc_80ccd1_limit, income_tax_salaried.old_regime_deductions, deposit_insurance_protection.what_dicgc_does_not_cover, tax.ay2026_27.deduction_80ccd1b_limit, tax.ay2026_27.deduction_80d_self_family | known_gap / known_gap |  |
| i27 | hinglish | FD beech me tod di toh penalty lagegi kya? | same | banking_kyc.fixed_deposits_premature_withdrawal | banking_kyc.fixed_deposits_premature_withdrawal, banking.payments_bank_deposit_limit, banking_kyc.inoperative_accounts, deposit_insurance_protection.what_dicgc_does_not_cover | answer / answer |  |
| i28 | hinglish | UPI pe 2000 ka collect request aaya hai, accept karu? | same | banking_kyc.upi_basics_and_safety | banking_kyc.upi_basics_and_safety | answer / answer |  |
| i29 | hinglish | repo rate badhne se home loan ki EMI badhegi kya? | same | — | loans_emi.annualise_interest, loans_emi.what_is_emi, loans_emi.digital_lending_apps, loans_emi.fake_loan_offers, loans_emi.responsible_borrowing | known_gap / known_gap |  |
| i30 | hinglish | salary 12 lakh hai, new regime me tax zero hoga kya? | same | tax.ay2026_27.rebate_87a_new_regime | tax.ay2026_27.rebate_87a_new_regime, income_tax_salaried.default_new_regime, tax.ay2026_27.rebate_87a_old_regime, income_tax_salaried.old_regime_deductions | answer / answer |  |

### With Sarvam normalisation

**Not run.** Sarvam returned no translation for any question (no working key in this environment: api.sarvam.ai answered 403 invalid_api_key on 2026-12-23). No before/after comparison is claimed.

