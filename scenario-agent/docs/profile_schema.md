# Profile schema (Intake → Scenario hand-off)

One JSON object per user. `scenario/profile.py` builds it from the test workbook; the real Intake agent
should emit the same shape. Money is in rupees per month unless the name says otherwise. Names, PAN,
Aadhaar, account numbers, rent payee, family members' names and fund scheme names are left out: the
Scenario agent does not need them.

| field | type | meaning | source in the test set |
|---|---|---|---|
| `case_id` | str | test case id | Cases.case_id |
| `period.start` / `period.end` | "YYYY-MM" | first / last statement month | Monthly_Truth months (Transactions if missing) |
| `period.months` | int | months covered | count of months |
| `flags` | [str] | data problems, e.g. `balance_mismatch` (missing page) | Cases.flags |
| `reconciles` | bool | opening − debits + credits = closing | Cases.reconciles |
| `balances.opening` / `.closing` | number | account balance at start / end | Cases |
| `income.salary_monthly` | number | take-home salary | Cases.salary_monthly |
| `income.salary_employer` | str | employer | Cases.salary_employer |
| `income.other_income_monthly` | number | average other income (refunds excluded) | Monthly_Truth.other_income |
| `fixed.rent_monthly` | number | rent (0 if none) | Cases.rent_monthly |
| `fixed.emi_count` / `.emi_monthly_total` | int / number | loan EMIs | Cases |
| `fixed.emi_details` | str | loan type, lender, amount | Cases.emi_details |
| `fixed.family_monthly_total` | number | money sent to family | Cases.family_monthly_total |
| `fixed.credit_card_bill_monthly` | number | average card-bill payment | Monthly_Truth.credit_card_bill_payments |
| `spending.monthly_total` | number | average day-to-day spending | Monthly_Truth.total_spending |
| `spending.by_category` | {str: number} | the 12 spending categories, averaged | Monthly_Truth |
| `sip.status` | `active` \| `paused` \| `none` | SIP state at statement end | Cases.sip_status |
| `sip.monthly` | number | SIP amount (last amount if paused) | Cases.sip_monthly |
| `investments.mf_total_value` | number | mutual-fund value from the CAS | Cases.mf_total_value |
| `investments.holdings_count` | int | number of schemes held | Investments |
| `goals[]` | {name, target_amount, target_date} | the user's goals | Goals |
| `question` | str | the user's what-if question | Goals.question |
| `language` | `en` \| `hi` | language to answer in | Goals.language |

Averages use only rows that appear on the statement. For S07 and S23 (missing page) Monthly_Truth has no
rows, so averages come from the visible Transactions rows, and `flags` makes the agent warn the user.

## What the engine derives from it (`scenario/engine.py`)

- income = salary + other income
- outflow = rent + EMIs + family + card bill + spending
- surplus = income − outflow − SIP (only if the SIP is active)
- Goals are funded one at a time, earliest target date first, from the surplus, growing at the configured
  return. The emergency-fund goal starts from the closing bank balance; other goals start from zero. SIP
  money and existing mutual funds are not assigned to goals.
- Emergency-fund cover = closing balance ÷ outflow, in months.
