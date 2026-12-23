# Independent evaluation (30 questions)

Questions in `questions.json`; the answer key in `answer_key.json` is joined only after retrieval, for scoring. Neither file is used to tune retrieval. **No longer a clean held-out test:** the relevance layer (kb.relevant) was written to fix failures this set exposed (i04, i09, i10). Results before that change: `before-2026-12-23/RESULTS.md`.

Retrieval date fixed at 2026-12-24, k = 5. 'If verified' simulates every entry and register source as VERIFIED.

### Existing keyword search, original question

| Measure | Value |
|---|---|
| questions | 30 |
| with_expected_entries | 19 |
| without | 11 |
| recall@5 | 0.68 |
| precision@5 | 0.44 |
| hit@1 | 0.68 |
| mrr | 0.70 |
| source_recall@5 | 0.71 |
| false_positive_rate | 0.36 |
| behaviour_accuracy_now | 0.80 |
| unsafe_answers_now | 0 |
| missed_answers_now | 0 |
| correct_refusals_now | 30/30 |
| correct_refusal_rate_now | 1.00 |
| unsafe_answer_rate_now | 0.00 |
| behaviour_accuracy_if_verified | 0.80 |
| unsafe_answers_if_verified | 0 |
| missed_answers_if_verified | 4 |
| correct_refusals_if_verified | 14/14 |
| correct_refusal_rate_if_verified | 1.00 |
| unsafe_answer_rate_if_verified | 0.00 |

| Language | n | recall@5 | precision@5 | hit@1 | false positives | correct refusals (if verified) | behaviour if verified |
|---|---|---|---|---|---|---|---|
| en | 12 | 0.69 | 0.52 | 0.86 | 0.40 | 6/6 | 0.83 |
| hi | 9 | 0.50 | 0.33 | 0.33 | 0.33 | 5/5 | 0.67 |
| hinglish | 9 | 0.83 | 0.46 | 0.83 | 0.33 | 3/3 | 0.89 |

| ID | Lang | Question | Searched as | Expected | Retrieved (top 5) | If verified: expected / got | Likely cause |
|---|---|---|---|---|---|---|---|
| i01 | en | Do I lose interest on my savings account if it becomes inactive? | same | banking_kyc.inoperative_accounts | banking_kyc.inoperative_accounts, banking.inoperative_account_period | answer / answer |  |
| i02 | en | My wife and I have a joint FD. Is it insured separately from my own FD in the same bank? | same | dicgc.cover_per_depositor_per_bank, deposit_insurance_protection.how_dicgc_cover_works | deposit_insurance_protection.how_dicgc_cover_works, deposit_insurance_protection.what_dicgc_does_not_cover | answer / answer | keyword matching (partial recall) |
| i03 | en | Is a credit card that charges 3% interest per month expensive? | same | loans_emi.annualise_interest | loans_emi.annualise_interest | answer / answer |  |
| i04 | en | What is an NPA and how is it different from NPS? | same | — | — | no_source / insufficient ✗ | decision layer |
| i05 | en | Can I claim the 80C deduction if I choose the new tax regime? | same | tax.ay2026_27.deduction_80c_80ccc_80ccd1_limit, income_tax_salaried.old_regime_deductions, income_tax_salaried.default_new_regime | income_tax_salaried.old_regime_deductions | answer / answer | keyword matching (partial recall) |
| i06 | en | What are the income tax slabs for salaried people this year? | same | — | income_tax_salaried.which_itr_salaried, tax.ay2026_27.itr1_total_income_limit, income_tax_salaried.default_new_regime, income_tax_salaried.old_regime_deductions, tax.ay2026_27.rebate_87a_new_regime | known_gap / known_gap |  |
| i07 | en | How much interest does EPF pay this year? | same | — | — | known_gap / known_gap |  |
| i08 | en | What does NAV mean for a mutual fund? | same | — | deposit_insurance_protection.what_dicgc_does_not_cover, personal_finance.diversification | known_gap / known_gap |  |
| i09 | en | Should I keep my emergency savings in an FD or a savings account? | same | — | — | known_gap / known_gap |  |
| i10 | en | Can I withdraw part of my NPS money before retirement? | same | savings_schemes.nps_exit_types | savings_schemes.nps_exit_types, nps.all_citizen.normal_exit_age, nps.all_citizen.max_age_in_individual_account | unverified / unverified |  |
| i11 | en | Is the deposit insurance premium deducted from my account? | same | deposit_insurance_protection.how_dicgc_cover_works | deposit_insurance_protection.how_dicgc_cover_works, deposit_insurance_protection.what_dicgc_does_not_cover, dicgc.cover_per_depositor_per_bank | answer / answer |  |
| i12 | en | How do I keep track of where my salary goes every month? | same | personal_finance.what_is_a_budget | — | answer / insufficient ✗ | keyword matching |
| i13 | hi | मेरा खाता निष्क्रिय हो गया है, इसे फिर से कैसे चालू करूँ? | same | banking_kyc.inoperative_accounts, banking.inoperative_account_activation | banking_kyc.inoperative_accounts, banking.inoperative_account_period, banking.inoperative_account_activation | answer / answer |  |
| i14 | hi | अगर बैंक बंद हो जाए तो मेरी एफडी का कितना पैसा सुरक्षित है? | same | dicgc.cover_per_depositor_per_bank, deposit_insurance_protection.how_dicgc_cover_works | — | answer / no_source ✗ | language |
| i15 | hi | क्रेडिट स्कोर कैसे सुधारें? | same | loans_emi.improving_credit_score | credit.free_full_credit_report, loans_emi.credit_report_errors, loans_emi.improving_credit_score | answer / answer |  |
| i16 | hi | ईएमआई क्या होती है? | same | loans_emi.what_is_emi | loans_emi.what_is_emi | unverified / unverified |  |
| i17 | hi | पीएफ का पैसा निकालने के नियम क्या हैं? | same | — | — | known_gap / known_gap |  |
| i18 | hi | म्यूचुअल फंड में एसआईपी कैसे काम करता है? | same | — | deposit_insurance_protection.what_dicgc_does_not_cover, personal_finance.diversification | known_gap / known_gap |  |
| i19 | hi | नई टैक्स व्यवस्था में 87A की छूट कितनी है? | same | tax.ay2026_27.rebate_87a_new_regime | — | answer / insufficient ✗ | language |
| i20 | hi | मुझसे फोन पर किसी ने कार्ड का सीवीवी माँगा, क्या दूँ? | same | deposit_insurance_protection.vishing_calls, banking_kyc.account_safety_habits | — | unverified / no_source ✗ | language |
| i21 | hi | आपातकालीन फंड कितना होना चाहिए? | same | — | — | known_gap / known_gap |  |
| i22 | hinglish | mera account inactive ho gaya, kya ab bhi interest milega? | same | banking_kyc.inoperative_accounts | banking_kyc.inoperative_accounts, banking.inoperative_account_period, banking.inoperative_account_activation | answer / answer |  |
| i23 | hinglish | loan app wale roz call karke dhamki de rahe hain, kya karu? | same | loans_emi.digital_lending_apps | loans_emi.digital_lending_apps, loans_emi.annualise_interest, loans_emi.fake_loan_offers, loans_emi.improving_credit_score, loans_emi.responsible_borrowing | answer / answer |  |
| i24 | hinglish | PPF me har saal kitna jama kar sakte hain? | same | — | — | known_gap / known_gap |  |
| i25 | hinglish | NPS tier 2 se kabhi bhi paisa nikal sakte hain kya? | same | savings_schemes.nps_tier1_tier2 | — | answer / insufficient ✗ | language |
| i26 | hinglish | ELSS mutual fund se 80C ka fayda milta hai kya? | same | — | — | known_gap / known_gap |  |
| i27 | hinglish | FD beech me tod di toh penalty lagegi kya? | same | banking_kyc.fixed_deposits_premature_withdrawal | banking_kyc.fixed_deposits_premature_withdrawal | answer / answer |  |
| i28 | hinglish | UPI pe 2000 ka collect request aaya hai, accept karu? | same | banking_kyc.upi_basics_and_safety | banking_kyc.upi_basics_and_safety | answer / answer |  |
| i29 | hinglish | repo rate badhne se home loan ki EMI badhegi kya? | same | — | loans_emi.what_is_emi | known_gap / known_gap |  |
| i30 | hinglish | salary 12 lakh hai, new regime me tax zero hoga kya? | same | tax.ay2026_27.rebate_87a_new_regime | tax.ay2026_27.rebate_87a_new_regime, income_tax_salaried.default_new_regime, tax.ay2026_27.rebate_87a_old_regime, income_tax_salaried.old_regime_deductions | answer / answer |  |

### With Sarvam normalisation

**Not run.** Sarvam returned no translation for any question (no working key in this environment: api.sarvam.ai answered 403 invalid_api_key, last checked 2026-12-23). No before/after comparison is claimed.

