# Development set: before the relevance layer (code at commit 6f00337)

Retrieved = every keyword match (the old definition).

### Development set, before changes

| Measure | Value |
|---|---|
| questions | 46 |
| with_expected_entries | 27 |
| without | 19 |
| recall@5 | 0.83 |
| precision@5 | 0.37 |
| hit@1 | 0.67 |
| mrr | 0.74 |
| source_recall@5 | 0.89 |
| false_positive_rate | 0.68 |
| behaviour_accuracy_now | 0.72 |
| unsafe_answers_now | 0 |
| missed_answers_now | 0 |
| correct_refusals_now | 46/46 |
| behaviour_accuracy_if_verified | 0.70 |
| unsafe_answers_if_verified | 5 |
| missed_answers_if_verified | 3 |
| correct_refusals_if_verified | 19/24 |

| Language | n | recall@5 | precision@5 | hit@1 | false positives | correct refusals (if verified) | behaviour if verified |
|---|---|---|---|---|---|---|---|
| en | 16 | 1.00 | 0.51 | 0.86 | 0.89 | 7/10 | 0.69 |
| hi | 15 | 0.60 | 0.22 | 0.40 | 0.40 | 5/6 | 0.60 |
| hinglish | 15 | 0.95 | 0.43 | 0.80 | 0.60 | 7/8 | 0.80 |

| ID | Lang | Question | Searched as | Expected | Retrieved (top 5) | If verified: expected / got | Likely cause |
|---|---|---|---|---|---|---|---|
| d01 | en | My account hasn't been used for a long time. Will the bank still pay interest on it? | same | banking_kyc.inoperative_accounts | banking_kyc.fixed_deposits_premature_withdrawal, tax.ay2026_27.deduction_80tta_limit, banking_kyc.inoperative_accounts, banking.inoperative_account_period, banking_kyc.account_safety_habits | answer / answer |  |
| d02 | en | Does deposit insurance cover a fixed deposit and a savings account at the same bank together? | same | dicgc.cover_per_depositor_per_bank, deposit_insurance_protection.how_dicgc_cover_works | deposit_insurance_protection.how_dicgc_cover_works, banking_kyc.fixed_deposits_premature_withdrawal, deposit_insurance_protection.what_dicgc_does_not_cover, dicgc.cover_per_depositor_per_bank, tax.ay2026_27.deduction_80tta_limit | answer / answer |  |
| d03 | en | My bank's NPA ratio went up. Is my deposit safe? | same | — | banking.payments_bank_deposit_limit, banking_kyc.inoperative_accounts, deposit_insurance_protection.how_dicgc_cover_works, personal_finance.safety_liquidity_return, banking_kyc.fixed_deposits_premature_withdrawal | insufficient / unverified ✗ | decision layer |
| d04 | en | What is the full form of NPA in banking? | same | — | banking_kyc.nomination, credit.free_full_credit_report, banking_kyc.account_safety_habits, banking_kyc.business_correspondents, banking_kyc.online_banking_safety | no_source / answer ✗ | decision layer |
| d05 | en | Is NPS the same as PPF? | same | — | nps.all_citizen.max_age_in_individual_account, nps.all_citizen.entry_age_page, nps.all_citizen.entry_age_faq, nps.all_citizen.normal_exit_age, deposit_insurance_protection.how_dicgc_cover_works | known_gap / known_gap |  |
| d06 | en | Can I park my emergency money in a recurring deposit? | same | — | banking.payments_bank_deposit_limit, banking_kyc.fixed_deposits_premature_withdrawal, banking_kyc.inoperative_accounts, deposit_insurance_protection.qr_code_scams, deposit_insurance_protection.what_dicgc_does_not_cover | known_gap / unverified ✗ | coverage record (gap not recognised) |
| d07 | en | What is the current EPF interest rate? | same | — | loans_emi.annualise_interest, banking_kyc.fixed_deposits_premature_withdrawal, tax.ay2026_27.deduction_80tta_limit, personal_finance.compounding | known_gap / known_gap |  |
| d08 | en | How much standard deduction does an employee get from salary income? | same | — | tax.ay2026_27.itr1_total_income_limit, income_tax_salaried.old_regime_deductions, tax.ay2026_27.deduction_80c_80ccc_80ccd1_limit, tax.ay2026_27.deduction_80ccd1b_limit, tax.ay2026_27.deduction_80d_self_family | known_gap / known_gap |  |
| d09 | en | Does an NPS Tier II contribution qualify for the 80CCD(1B) deduction? | same | — | tax.ay2026_27.deduction_80ccd1b_limit, savings_schemes.nps_tier1_tier2, tax.ay2026_27.deduction_80c_80ccc_80ccd1_limit | insufficient / answer ✗ | decision layer |
| d10 | en | How do I report money taken from my account without my permission? | same | deposit_insurance_protection.unauthorised_transactions | deposit_insurance_protection.unauthorised_transactions, banking_kyc.fixed_deposits_premature_withdrawal, deposit_insurance_protection.qr_code_scams, banking.inoperative_account_period, banking.inoperative_account_activation | answer / answer |  |
| d11 | en | What should I do if a stranger asks me to install AnyDesk? | same | deposit_insurance_protection.screen_sharing_apps | deposit_insurance_protection.screen_sharing_apps | unverified / unverified |  |
| d12 | en | What is the maximum deduction under section 80TTA? | same | tax.ay2026_27.deduction_80tta_limit | tax.ay2026_27.deduction_80tta_limit, tax.ay2026_27.deduction_80ccd1b_limit, tax.ay2026_27.deduction_80d_self_family, income_tax_salaried.old_regime_deductions | answer / answer |  |
| d13 | en | What is the limit? | same | — | tax.ay2026_27.deduction_80d_self_family, banking.payments_bank_deposit_limit, tax.ay2026_27.deduction_80c_80ccc_80ccd1_limit, tax.ay2026_27.deduction_80ccd1b_limit, tax.ay2026_27.deduction_80tta_limit | insufficient / answer ✗ | decision layer |
| d14 | en | Is my mutual fund investment insured like a bank deposit? | same | deposit_insurance_protection.what_dicgc_does_not_cover | deposit_insurance_protection.what_dicgc_does_not_cover, deposit_insurance_protection.how_dicgc_cover_works | answer / answer |  |
| d15 | en | How should I start a SIP? | same | — | — | known_gap / known_gap |  |
| d16 | en | Is it safe to use public wifi for net banking? | same | banking_kyc.online_banking_safety | banking_kyc.online_banking_safety | answer / answer |  |
| d17 | hi | निष्क्रिय खाते पर क्या ब्याज मिलता रहेगा? | same | banking_kyc.inoperative_accounts | loans_emi.annualise_interest | answer / answer | language |
| d18 | hi | बैंक डूबने पर कितनी रकम का बीमा होता है? | same | dicgc.cover_per_depositor_per_bank, deposit_insurance_protection.how_dicgc_cover_works | dicgc.cover_per_depositor_per_bank, dicgc.aid_claim_settlement_days, dicgc.liquidation_claim_payment_months, deposit_insurance_protection.how_dicgc_cover_works, deposit_insurance_protection.what_dicgc_does_not_cover | answer / answer |  |
| d19 | hi | एनपीए का मतलब क्या है? | same | — | — | no_source / no_source |  |
| d20 | hi | एनपीएस से समय से पहले पैसा निकाल सकते हैं क्या? | same | savings_schemes.nps_exit_types | — | unverified / no_source ✗ | language |
| d21 | hi | पीपीएफ खाते पर कितना ब्याज मिलता है? | same | — | loans_emi.annualise_interest | known_gap / known_gap |  |
| d22 | hi | ईपीएफ का बैलेंस कैसे चेक करें? | same | — | — | known_gap / no_source ✗ | coverage record (no gap keyword) |
| d23 | hi | आपात स्थिति के लिए कितनी बचत रखनी चाहिए? | same | — | tax.ay2026_27.deduction_80tta_limit, banking_kyc.fixed_deposits_premature_withdrawal, income_tax_salaried.old_regime_deductions, personal_finance.inflation_real_return, personal_finance.safety_liquidity_return | known_gap / answer ✗ | coverage record (gap not recognised) |
| d24 | hi | ओटीपी किसी को बताना चाहिए क्या? | same | banking_kyc.account_safety_habits | deposit_insurance_protection.phishing_links, deposit_insurance_protection.too_good_to_be_true, deposit_insurance_protection.vishing_calls, banking_kyc.account_safety_habits, deposit_insurance_protection.qr_code_scams | answer / unverified ✗ | decision layer |
| d25 | hi | यूपीआई पिन क्या होता है? | same | banking_kyc.upi_basics_and_safety | — | answer / no_source ✗ | language |
| d26 | hi | क्रेडिट रिपोर्ट में गलती हो तो क्या करें? | same | loans_emi.credit_report_errors | — | answer / no_source ✗ | language |
| d27 | hi | महंगाई से मेरी बचत पर क्या असर पड़ता है? | same | personal_finance.inflation_real_return | personal_finance.inflation_real_return, tax.ay2026_27.deduction_80tta_limit, banking_kyc.fixed_deposits_premature_withdrawal, income_tax_salaried.old_regime_deductions, personal_finance.safety_liquidity_return | answer / answer |  |
| d28 | hi | म्यूचुअल फंड में पैसा डूब सकता है क्या? | same | — | — | known_gap / known_gap |  |
| d29 | hi | धारा 80सी में कितनी छूट मिलती है? | same | tax.ay2026_27.deduction_80c_80ccc_80ccd1_limit | tax.ay2026_27.deduction_80c_80ccc_80ccd1_limit, tax.ay2026_27.deduction_80ccd1b_limit, tax.ay2026_27.deduction_80d_self_family, tax.ay2026_27.deduction_80tta_limit, income_tax_salaried.old_regime_deductions | answer / answer |  |
| d30 | hi | नई कर व्यवस्था डिफ़ॉल्ट है क्या? | same | income_tax_salaried.default_new_regime | tax.ay2026_27.rebate_87a_new_regime, tax.ay2026_27.rebate_87a_old_regime, income_tax_salaried.default_new_regime, income_tax_salaried.old_regime_deductions, tax.ay2026_27.itr1_total_income_limit | answer / answer |  |
| d31 | hi | बैंक की शिकायत कहाँ करें? | same | deposit_insurance_protection.rbi_complaints | deposit_insurance_protection.rbi_complaints | answer / answer |  |
| d32 | hinglish | NPA aur NPS me kya fark hai? | same | — | nps.all_citizen.max_age_in_individual_account, nps.all_citizen.entry_age_page, nps.all_citizen.entry_age_faq, nps.all_citizen.normal_exit_age, savings_schemes.nps_exit_types | insufficient / unverified ✗ | decision layer |
| d33 | hinglish | emergency ke liye kitna paisa side me rakhna chahiye? | same | — | — | known_gap / no_source ✗ | coverage record (no gap keyword) |
| d34 | hinglish | PF ka paisa kab nikal sakte hain? | same | — | — | known_gap / known_gap |  |
| d35 | hinglish | NPS se partial withdrawal kab kar sakte hai? | same | savings_schemes.nps_exit_types | nps.all_citizen.normal_exit_age, savings_schemes.nps_exit_types, nps.all_citizen.max_age_in_individual_account, savings_schemes.nps_tier1_tier2, nps.all_citizen.entry_age_page | unverified / unverified |  |
| d36 | hinglish | bank band ho gaya toh FD ka paisa wapas milega? | same | dicgc.cover_per_depositor_per_bank, deposit_insurance_protection.how_dicgc_cover_works | dicgc.liquidation_claim_payment_months, deposit_insurance_protection.how_dicgc_cover_works, dicgc.aid_claim_settlement_days, banking_kyc.inoperative_accounts, deposit_insurance_protection.what_dicgc_does_not_cover | answer / answer | keyword matching (partial recall) |
| d37 | hinglish | credit score kaise badhaye? | same | loans_emi.improving_credit_score | loans_emi.improving_credit_score, credit.free_full_credit_report, loans_emi.credit_report_errors | answer / answer |  |
| d38 | hinglish | EMI kya hoti hai? | same | loans_emi.what_is_emi | loans_emi.what_is_emi, loans_emi.fake_loan_offers, loans_emi.annualise_interest, loans_emi.digital_lending_apps, loans_emi.improving_credit_score | unverified / unverified |  |
| d39 | hinglish | mutual fund ka NAV kya hota hai? | same | — | deposit_insurance_protection.what_dicgc_does_not_cover | known_gap / known_gap |  |
| d40 | hinglish | mahine ka budget kaise banaye? | same | personal_finance.what_is_a_budget | personal_finance.what_is_a_budget | answer / answer |  |
| d41 | hinglish | QR code scan karne se paise aate hain kya? | same | deposit_insurance_protection.qr_code_scams | deposit_insurance_protection.qr_code_scams | unverified / unverified |  |
| d42 | hinglish | ITR-1 kaun bhar sakta hai? | same | income_tax_salaried.which_itr_salaried, tax.ay2026_27.itr1_total_income_limit | tax.ay2026_27.itr1_total_income_limit, income_tax_salaried.which_itr_salaried, income_tax_salaried.default_new_regime, income_tax_salaried.old_regime_deductions | answer / answer |  |
| d43 | hinglish | home loan prepay karne pe charge lagta hai kya? | same | — | loans_emi.responsible_borrowing, loans_emi.annualise_interest, loans_emi.digital_lending_apps, loans_emi.fake_loan_offers, loans_emi.improving_credit_score | known_gap / answer ✗ | coverage record (gap not recognised) |
| d44 | hinglish | account dormant ho gaya, chalu kaise karu? | same | banking_kyc.inoperative_accounts, banking.inoperative_account_activation | banking_kyc.inoperative_accounts, banking.inoperative_account_period, banking.inoperative_account_activation, banking_kyc.account_safety_habits, banking_kyc.fixed_deposits_premature_withdrawal | answer / answer |  |
| d45 | hinglish | bank account me nominee kaise add kare? | same | banking_kyc.nomination | banking_kyc.nomination, banking.inoperative_account_period, banking_kyc.account_safety_habits, banking_kyc.inoperative_accounts, deposit_insurance_protection.how_dicgc_cover_works | answer / answer |  |
| d46 | hinglish | FD time se pehle todne pe penalty lagti hai? | same | banking_kyc.fixed_deposits_premature_withdrawal | banking_kyc.fixed_deposits_premature_withdrawal, banking.payments_bank_deposit_limit, banking_kyc.inoperative_accounts, deposit_insurance_protection.what_dicgc_does_not_cover | answer / answer |  |