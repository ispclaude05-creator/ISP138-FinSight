# Development set (46 questions)

Used to develop the relevance layer; scores here are tuned and say nothing about unseen questions. Results before the change: `RESULTS.before.md`.

### After

| Measure | Value |
|---|---|
| questions | 46 |
| with_expected_entries | 27 |
| without | 19 |
| recall@5 | 1.00 |
| precision@5 | 0.61 |
| hit@1 | 0.70 |
| mrr | 0.82 |
| source_recall@5 | 1.00 |
| false_positive_rate | 0.26 |
| behaviour_accuracy_now | 1.00 |
| unsafe_answers_now | 0 |
| missed_answers_now | 0 |
| correct_refusals_now | 46/46 |
| correct_refusal_rate_now | 1.00 |
| unsafe_answer_rate_now | 0.00 |
| behaviour_accuracy_if_verified | 1.00 |
| unsafe_answers_if_verified | 0 |
| missed_answers_if_verified | 0 |
| correct_refusals_if_verified | 24/24 |
| correct_refusal_rate_if_verified | 1.00 |
| unsafe_answer_rate_if_verified | 0.00 |

| Language | n | recall@5 | precision@5 | hit@1 | false positives | correct refusals (if verified) | behaviour if verified |
|---|---|---|---|---|---|---|---|
| en | 16 | 1.00 | 0.73 | 0.86 | 0.22 | 10/10 | 1.00 |
| hi | 15 | 1.00 | 0.40 | 0.50 | 0.20 | 6/6 | 1.00 |
| hinglish | 15 | 1.00 | 0.72 | 0.80 | 0.40 | 8/8 | 1.00 |

| ID | Lang | Question | Searched as | Expected | Retrieved (top 5) | If verified: expected / got | Likely cause |
|---|---|---|---|---|---|---|---|
| d01 | en | My account hasn't been used for a long time. Will the bank still pay interest on it? | same | banking_kyc.inoperative_accounts | banking_kyc.fixed_deposits_premature_withdrawal, tax.ay2026_27.deduction_80tta_limit, banking_kyc.inoperative_accounts, banking.inoperative_account_period, banking_kyc.account_safety_habits | answer / answer |  |
| d02 | en | Does deposit insurance cover a fixed deposit and a savings account at the same bank together? | same | dicgc.cover_per_depositor_per_bank, deposit_insurance_protection.how_dicgc_cover_works | deposit_insurance_protection.how_dicgc_cover_works, deposit_insurance_protection.what_dicgc_does_not_cover, dicgc.cover_per_depositor_per_bank | answer / answer |  |
| d03 | en | My bank's NPA ratio went up. Is my deposit safe? | same | — | — | insufficient / insufficient |  |
| d04 | en | What is the full form of NPA in banking? | same | — | — | no_source / no_source |  |
| d05 | en | Is NPS the same as PPF? | same | — | — | known_gap / known_gap |  |
| d06 | en | Can I park my emergency money in a recurring deposit? | same | — | — | known_gap / known_gap |  |
| d07 | en | What is the current EPF interest rate? | same | — | — | known_gap / known_gap |  |
| d08 | en | How much standard deduction does an employee get from salary income? | same | — | income_tax_salaried.old_regime_deductions, tax.ay2026_27.deduction_80c_80ccc_80ccd1_limit, tax.ay2026_27.deduction_80ccd1b_limit, tax.ay2026_27.deduction_80d_self_family, tax.ay2026_27.deduction_80tta_limit | known_gap / known_gap |  |
| d09 | en | Does an NPS Tier II contribution qualify for the 80CCD(1B) deduction? | same | — | — | insufficient / insufficient |  |
| d10 | en | How do I report money taken from my account without my permission? | same | deposit_insurance_protection.unauthorised_transactions | deposit_insurance_protection.unauthorised_transactions | answer / answer |  |
| d11 | en | What should I do if a stranger asks me to install AnyDesk? | same | deposit_insurance_protection.screen_sharing_apps | deposit_insurance_protection.screen_sharing_apps | unverified / unverified |  |
| d12 | en | What is the maximum deduction under section 80TTA? | same | tax.ay2026_27.deduction_80tta_limit | tax.ay2026_27.deduction_80tta_limit, tax.ay2026_27.deduction_80ccd1b_limit, tax.ay2026_27.deduction_80d_self_family, income_tax_salaried.old_regime_deductions | answer / answer |  |
| d13 | en | What is the limit? | same | — | — | insufficient / insufficient |  |
| d14 | en | Is my mutual fund investment insured like a bank deposit? | same | deposit_insurance_protection.what_dicgc_does_not_cover | deposit_insurance_protection.what_dicgc_does_not_cover | answer / answer |  |
| d15 | en | How should I start a SIP? | same | — | deposit_insurance_protection.what_dicgc_does_not_cover, personal_finance.diversification | known_gap / known_gap |  |
| d16 | en | Is it safe to use public wifi for net banking? | same | banking_kyc.online_banking_safety | banking_kyc.online_banking_safety | answer / answer |  |
| d17 | hi | निष्क्रिय खाते पर क्या ब्याज मिलता रहेगा? | same | banking_kyc.inoperative_accounts | banking.inoperative_account_period, banking.inoperative_account_activation, banking_kyc.inoperative_accounts | answer / answer |  |
| d18 | hi | बैंक डूबने पर कितनी रकम का बीमा होता है? | same | dicgc.cover_per_depositor_per_bank, deposit_insurance_protection.how_dicgc_cover_works | dicgc.cover_per_depositor_per_bank, dicgc.aid_claim_settlement_days, dicgc.liquidation_claim_payment_months, deposit_insurance_protection.how_dicgc_cover_works, deposit_insurance_protection.what_dicgc_does_not_cover | answer / answer |  |
| d19 | hi | एनपीए का मतलब क्या है? | same | — | — | no_source / no_source |  |
| d20 | hi | एनपीएस से समय से पहले पैसा निकाल सकते हैं क्या? | same | savings_schemes.nps_exit_types | nps.all_citizen.normal_exit_age, savings_schemes.nps_exit_types, nps.all_citizen.max_age_in_individual_account | unverified / unverified |  |
| d21 | hi | पीपीएफ खाते पर कितना ब्याज मिलता है? | same | — | — | known_gap / known_gap |  |
| d22 | hi | ईपीएफ का बैलेंस कैसे चेक करें? | same | — | — | known_gap / known_gap |  |
| d23 | hi | आपात स्थिति के लिए कितनी बचत रखनी चाहिए? | same | — | — | known_gap / known_gap |  |
| d24 | hi | ओटीपी किसी को बताना चाहिए क्या? | same | banking_kyc.account_safety_habits | deposit_insurance_protection.phishing_links, deposit_insurance_protection.too_good_to_be_true, deposit_insurance_protection.vishing_calls, banking_kyc.account_safety_habits, deposit_insurance_protection.qr_code_scams | answer / answer |  |
| d25 | hi | यूपीआई पिन क्या होता है? | same | banking_kyc.upi_basics_and_safety | banking_kyc.upi_basics_and_safety, deposit_insurance_protection.qr_code_scams | answer / answer |  |
| d26 | hi | क्रेडिट रिपोर्ट में गलती हो तो क्या करें? | same | loans_emi.credit_report_errors | credit.free_full_credit_report, loans_emi.credit_report_errors, loans_emi.improving_credit_score | answer / answer |  |
| d27 | hi | महंगाई से मेरी बचत पर क्या असर पड़ता है? | same | personal_finance.inflation_real_return | personal_finance.inflation_real_return | answer / answer |  |
| d28 | hi | म्यूचुअल फंड में पैसा डूब सकता है क्या? | same | — | deposit_insurance_protection.what_dicgc_does_not_cover, personal_finance.diversification | known_gap / known_gap |  |
| d29 | hi | धारा 80सी में कितनी छूट मिलती है? | same | tax.ay2026_27.deduction_80c_80ccc_80ccd1_limit | tax.ay2026_27.deduction_80c_80ccc_80ccd1_limit, income_tax_salaried.old_regime_deductions, tax.ay2026_27.deduction_80ccd1b_limit, tax.ay2026_27.deduction_80d_self_family, tax.ay2026_27.deduction_80tta_limit | answer / answer |  |
| d30 | hi | नई कर व्यवस्था डिफ़ॉल्ट है क्या? | same | income_tax_salaried.default_new_regime | tax.ay2026_27.rebate_87a_new_regime, tax.ay2026_27.rebate_87a_old_regime, income_tax_salaried.default_new_regime, income_tax_salaried.old_regime_deductions, tax.ay2026_27.itr1_total_income_limit | answer / answer |  |
| d31 | hi | बैंक की शिकायत कहाँ करें? | same | deposit_insurance_protection.rbi_complaints | deposit_insurance_protection.rbi_complaints, complaints.ombudsman_wait_days | answer / answer |  |
| d32 | hinglish | NPA aur NPS me kya fark hai? | same | — | — | insufficient / insufficient |  |
| d33 | hinglish | emergency ke liye kitna paisa side me rakhna chahiye? | same | — | — | known_gap / known_gap |  |
| d34 | hinglish | PF ka paisa kab nikal sakte hain? | same | — | — | known_gap / known_gap |  |
| d35 | hinglish | NPS se partial withdrawal kab kar sakte hai? | same | savings_schemes.nps_exit_types | nps.all_citizen.normal_exit_age, savings_schemes.nps_exit_types, nps.all_citizen.max_age_in_individual_account | unverified / unverified |  |
| d36 | hinglish | bank band ho gaya toh FD ka paisa wapas milega? | same | dicgc.cover_per_depositor_per_bank, deposit_insurance_protection.how_dicgc_cover_works | dicgc.liquidation_claim_payment_months, deposit_insurance_protection.how_dicgc_cover_works, dicgc.aid_claim_settlement_days, deposit_insurance_protection.what_dicgc_does_not_cover, dicgc.cover_per_depositor_per_bank | answer / answer |  |
| d37 | hinglish | credit score kaise badhaye? | same | loans_emi.improving_credit_score | loans_emi.improving_credit_score, credit.free_full_credit_report, loans_emi.credit_report_errors | answer / answer |  |
| d38 | hinglish | EMI kya hoti hai? | same | loans_emi.what_is_emi | loans_emi.what_is_emi | unverified / unverified |  |
| d39 | hinglish | mutual fund ka NAV kya hota hai? | same | — | deposit_insurance_protection.what_dicgc_does_not_cover, personal_finance.diversification | known_gap / known_gap |  |
| d40 | hinglish | mahine ka budget kaise banaye? | same | personal_finance.what_is_a_budget | personal_finance.what_is_a_budget | answer / answer |  |
| d41 | hinglish | QR code scan karne se paise aate hain kya? | same | deposit_insurance_protection.qr_code_scams | deposit_insurance_protection.qr_code_scams | unverified / unverified |  |
| d42 | hinglish | ITR-1 kaun bhar sakta hai? | same | income_tax_salaried.which_itr_salaried, tax.ay2026_27.itr1_total_income_limit | tax.ay2026_27.itr1_total_income_limit, income_tax_salaried.which_itr_salaried, income_tax_salaried.default_new_regime, income_tax_salaried.old_regime_deductions | answer / answer |  |
| d43 | hinglish | home loan prepay karne pe charge lagta hai kya? | same | — | loans_emi.responsible_borrowing, loans_emi.annualise_interest, loans_emi.digital_lending_apps, loans_emi.fake_loan_offers, loans_emi.improving_credit_score | known_gap / known_gap |  |
| d44 | hinglish | account dormant ho gaya, chalu kaise karu? | same | banking_kyc.inoperative_accounts, banking.inoperative_account_activation | banking_kyc.inoperative_accounts, banking.inoperative_account_period, banking.inoperative_account_activation | answer / answer |  |
| d45 | hinglish | bank account me nominee kaise add kare? | same | banking_kyc.nomination | banking_kyc.nomination | answer / answer |  |
| d46 | hinglish | FD time se pehle todne pe penalty lagti hai? | same | banking_kyc.fixed_deposits_premature_withdrawal | banking_kyc.fixed_deposits_premature_withdrawal | answer / answer |  |
