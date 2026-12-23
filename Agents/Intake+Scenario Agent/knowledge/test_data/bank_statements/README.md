# Synthetic Indian bank statements for testing FinSight

15 fictional bank statements (3,498 transactions, 120 pages) with the correct answer for every row. Use them to test upload, parsing, categorisation, the snapshot, chat and planning.

**Everything here is invented.** The people, banks, merchants, UPI handles and references do not exist, and the layouts are original. Every page says `SYNTHETIC TEST DATA — NOT A REAL BANK STATEMENT`. References start with `00`, so none can be a real phone or Aadhaar number.

**This is not knowledge-base content.** `tools/kb.py` reads only `facts/` and `passages/`, no agent reads this folder, and `.vercelignore` keeps `knowledge/` out of deployment. Keep it that way.

| Path | What |
|---|---|
| `pdfs/` | 12 main statements (S01-S12) and 3 special OCR tests (S13-S15, `OCR` in the name) |
| `ground_truth/` | One JSON per PDF, same file name |
| `combined_transactions.csv` | Every transaction from the JSON files |
| `coverage_matrix.csv` | Which statement covers which case, with counts |
| `evaluation_checklist.md` | What to check, and how to score it |
| `generator/` | `generate.py` builds everything, `validate.py` checks it, `parser_baseline.py` runs FinSight's current text reader |

## Statements and expected balances

<!-- statements -->
| ID | Persona | Bank | Period | Pages | Rows | Opening ₹ | Closing ₹ | Dates like |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [S01](pdfs/S01_young_salaried.pdf) | P01 Aarav Samplekar | FinBank | 2026-09-01 to 2026-11-30 | 7 | 178 | 42,318.75 | 62,415.22 | `01/09/2026` |
| [S02](pdfs/S02_lives_with_parents.pdf) | P02 Ishita Testwala | Bharat Digital Bank | 2026-03-01 to 2026-08-31 | 7 | 232 | 61,204.10 | 1,84,171.52 | `01-Mar-2026` |
| [S03](pdfs/S03_freelancer_irregular.pdf) | P03 Kabir Demoria | Western India Cooperative Bank | 2025-10-01 to 2026-09-30 | 6 | 260 | 88,450.00 | 3,67,242.85 | `01-10-25` |
| [S04](pdfs/S04_multiple_incomes.pdf) | P04 Meera Mockson | Horizon Payments Bank | 2026-06-01 to 2026-11-30 | 11 | 295 | 73,560.40 | 2,06,902.11 | `01 June 2026` |
| [S05](pdfs/S05_high_discretionary.pdf) | P05 Rhea Fictiva | FinBank | 2026-09-01 to 2026-11-30 | 11 | 344 | 28,940.22 | 29,260.06 | `01/09/26` |
| [S06](pdfs/S06_high_emi_overdraft.pdf) | P06 Dev Dummyraj | Bharat Digital Bank | 2026-06-01 to 2026-11-30 | 12 | 287 | 3,420.90 | -18,108.58 | `01.06.2026` |
| [S07](pdfs/S07_saver_investor.pdf) | P07 Anaya Mockaria | Western India Cooperative Bank | 2025-04-01 to 2026-03-31 | 9 | 279 | 2,15,680.35 | 5,06,763.63 | `02-04-2025` |
| [S08](pdfs/S08_low_balance_gig.pdf) | P08 Farhan Dummywala | Horizon Payments Bank | 2026-03-01 to 2026-08-31 | 7 | 304 | 612.40 | 6,218.59 | `01 Mar 2026` |
| [S09](pdfs/S09_own_account_transfers.pdf) | P09 Tara Samplewal | FinBank | 2026-09-01 to 2026-11-30 | 4 | 122 | 51,870.00 | 96,879.31 | `2026-09-01` |
| [S10](pdfs/S10_subscriptions_digital.pdf) | P10 Zoya Testani | Bharat Digital Bank | 2026-06-01 to 2026-11-30 | 14 | 419 | 36,115.60 | 1,42,098.06 | `01 Jun` |
| [S11](pdfs/S11_family_remittances.pdf) | P11 Harish Mocktesh | FinBank | 2025-12-01 to 2026-11-30 | 17 | 334 | 1,24,900.00 | 1,46,971.93 | `01-Dec-25` |
| [S12](pdfs/S12_mixed_refunds_cash.pdf) | P12 Nikhil Exampleton | Western India Cooperative Bank | 2026-07-16 to 2026-10-15 | 4 | 138 | 19,875.55 | 63,918.73 | `16/07/2026` |
| [S13](pdfs/S13_OCR_scanned_low_balance_gig.pdf) | P08 Farhan Dummywala | Horizon Payments Bank | 2026-09-01 to 2026-11-30 | 4 | 157 | 6,218.59 | 10,571.19 | `01 Sep 2026` |
| [S14](pdfs/S14_OCR_poor_quality_lives_with_parents.pdf) | P02 Ishita Testwala | Bharat Digital Bank | 2026-09-01 to 2026-11-30 | 4 | 114 | 1,84,171.52 | 2,07,398.22 | `02-Sep-2026` |
| [S15](pdfs/S15_OCR_unusual_format_second_account.pdf) | P09 Tara Samplewal | Horizon Payments Bank | 2026-09-01 to 2026-11-30 | 3 | 35 | 18,200.00 | 38,270.51 | `Tuesday, 01 September 2026` |
<!-- /statements -->

S13 continues S08, and S14 continues S02: each opens at the earlier closing balance. S15 is the other side of S09's own-account transfers.

## Personas, and what each PDF tests

| Persona | Situation | Mainly tests |
|---|---|---|
| P01 Aarav, 26 (S01) | Lives alone on a steady salary, small SIP | The clean baseline. Failed UPI then a real retry, two identical teas, yearly insurance |
| P02 Ishita, 24 (S02, S14) | Lives with parents, no rent, pays into the household | 7 salaries in 6 months, `+₹`/`-₹` amounts, a refund, RD "instalment" that is saving |
| P03 Kabir, 31 (S03) | Freelancer; no client payment in January, May or August | Irregular income, RTGS, ₹1,14,900 laptop with partial refund, tax, carried-forward rows, `Cr` balances, 2-digit years |
| P04 Meera, 34 (S04) | Salary, tuition, rent received, home bakery, interest, dividend | Several incomes, DR/CR column, landscape page, value dates, a payment at 23:58 on a month end |
| P05 Rhea, 28 (S05) | Good salary, spends nearly all of it | High volume, a 9+ payment day, look-alike purchases, cancelled flight, card bill, `123,456.00` grouping |
| P06 Dev, 37 (S06) | Several EMIs, overdraft, new loan used to clear a card | Negative balances in brackets, EMI returned and collected again, loan money that isn't income |
| P07 Anaya, 32 (S07) | Regular saver and investor | Two equal SIPs on one day, PPF, NPS, FD booked and closed, "SELF assessment tax", serial-number column |
| P08 Farhan, 23 (S08, S13) | Delivery work, uneven weekly pay, careful with little money | Balance of exactly 0.00, low balances, cash deposits, a loan from a friend |
| P09 Tara, 30 (S09, S15) | Moves money between three own accounts | Own transfers that show only a name, a brother with the same surname, credit column before debit, ISO dates |
| P10 Zoya, 25 (S10) | Many small subscriptions | Price rise, cancelled plan, dollar billing, a true double charge, dates with no year |
| P11 Harish, 39 (S11) | Supports parents, spouse and child | Long wrapped narrations, 6 rows split across pages, wedding and hospital one-offs, insurance claim |
| P12 Nikhil, 29 (S12) | Salary mixed with refunds, work claims and cash | Salary named differently each month, blank narration, cash put back, period 16 July to 15 October, midnight payments |

**Special OCR tests**
- **S13, scanned:** pictures only, no text layer.
- **S14, poor quality:** a noisy, tilted photocopy with a hidden text layer full of OCR mistakes. The picture is right and the text is wrong.
- **S15, unusual format:** normal text, but no table. Newest first, one date heading per day, amounts like `2,500.00-`.

## How to read the ground truth

- `category` uses the intake agent's own category names (`intake/config.py`), so it can be compared directly. `subcategory` is finer.
- `type` is income, expense, transfer, refund, reversal or adjustment. `counts_as_spending` is true only for `expense`.
- `ambiguous: true` means the statement can't settle it. **Asking the user is a correct result**, as is matching the label. `notes` says why.
- `one_off` rows are left out of the monthly figures in `expected_summary`.
- `related_transaction` links a refund, reversal or repayment to the original row.
- `time`, `value_date` and `reference` are null when the PDF doesn't print them.
- Transactions are always oldest first in the JSON, even for S15.

### Labelling choices that differ from FinSight today
These are choices, not facts. Change them in `generator/personas.py` (`SUBS`) if the team disagrees.

| Case | Label here | FinSight today |
|---|---|---|
| Cash withdrawal | Transfer, not spending: the statement doesn't show what the cash bought | Counts as spending (KI-9) |
| Card bill | Transfer, not new spending | A fixed monthly cost, separate from day-to-day spending |
| Failed payment | Both legs `reversal`, no spending | The debit counts as spending |
| Refunded purchase | The purchase stays as spending; the refund is listed separately | Same: not netted (KI-7) |
| Rent, EMI, family support | Counts as spending | Fixed costs, separate from day-to-day spending |
| Insurance; entertainment; flights and hotels | `bills_utilities`; `other`; `transport` | No category of their own |

## Known ambiguities

- **S02 salary:** ₹52,000 a month. Dividing the total by 6 months gives a wrong ₹60,667, because February's pay arrived on 1 March.
- **S04 bakery sales** look like friends paying back.
- **S06 ₹1,50,000 credit** is a loan, but the narration never says so. The new loan's EMI doesn't say EMI either.
- **S07 FD closure** mixes ₹1,50,000 of own money with ₹5,100 of interest. It is labelled a transfer.
- **S09 and S15:** a transfer to "Tara Samplewal" is to herself; "Rohan Samplewal" is her brother.
- **S11 rent** goes to a person's name. The ₹20,000 to a brother in May comes back in October.
- **S12:** two identical `BY CASH DEPOSIT` rows, one is old cash put back and one is new money. The ₹8,660 from the employer is a travel claim, not salary.

There is no deliberately broken statement here: every balance adds up. `28_balance_mismatch.pdf` in the intake agent's test data covers that case.

## Using it

1. Upload a PDF from `pdfs/` and compare the result with its JSON, using `evaluation_checklist.md`.
2. Start with S01, then the others, and S13-S15 last.
3. Chat questions to try: "How much did I spend on food last month?" (S05), "Which subscriptions do I pay for?" (S10), "What is my income?" (S04, S09).

Rebuild and check (needs `reportlab`, `pillow`, `pypdf`, `pdfplumber`, `pypdfium2`, and the DejaVu, FreeFont and Carlito fonts):

```bash
python3 generator/generate.py
```

```bash
python3 generator/validate.py
```

The data is seeded, so rebuilding gives the same statements. Scan image bytes may differ with another Pillow version.

## What FinSight's text reader does with these today

Measured with `generator/parser_baseline.py` on 23 December 2026. This is the **fallback** reader, used only when Claude can't be reached. The main Claude reader has **not** been run on this set. Nothing in the app was changed to improve these results.

| ID | Rows found / expected | Rows with right date, amount and sign | Category right (of those) | Opening | Closing | App's quality status |
|---|---|---|---|---|---|---|
| S01 | 178 / 178 | 100% | 62% | yes | yes | reconciled |
| S02 | 0 / 232 | 0% | n/a | yes | yes | extraction_error |
| S03 | 260 / 260 | 100% | 69% | no (None) | no (None) | incomplete |
| S04 | 151 / 295 | 51% | 83% | yes | yes | unreconciled |
| S05 | 344 / 344 | 100% | 64% | yes | yes | incomplete |
| S06 | 287 / 287 | 100% | 70% | yes | no (18108.58) | unreconciled |
| S07 | 0 / 279 | 0% | n/a | no (None) | no (None) | extraction_error |
| S08 | 304 / 304 | 100% | 71% | yes | yes | reconciled |
| S09 | 0 / 122 | 0% | n/a | yes | yes | extraction_error |
| S10 | 0 / 419 | 0% | n/a | yes | yes | extraction_error |
| S11 | 0 / 334 | 0% | n/a | yes | yes | extraction_error |
| S12 | 137 / 138 | 99% | 62% | yes | yes | unreconciled |
| S13 | 0 / 157 | 0% | n/a | no | no | Unreadable (no text layer) |
| S14 | 0 / 114 | 0% | n/a | yes | yes | extraction_error |
| S15 | 0 / 35 | 0% | n/a | yes | yes | extraction_error |

Why, traced in `intake/reader_text.py`:
- **S02, S11, S14: no rows.** The date pattern can't read `01-Mar-2026` or `01-Dec-25`. In `[ -,]*` the hyphen makes a range from space to comma, so it doesn't match a hyphen before the year. This is a common Indian date format.
- **S09, S10, S15: no rows.** ISO dates, dates without a year, and date headings aren't recognised.
- **S07: no rows.** The serial number comes before the date.
- **S04: about half the rows are dropped.** Any description with the word "to" and a value date is skipped as if it were the statement period line, so most "Paid to ..." rows vanish.
- **S06: overdrawn balances are read as positive**, because brackets aren't treated as a minus sign.
- **S03, S07: opening and closing balance not found** when they are rows in the table.
- **S05: marked incomplete**, because `Period:` isn't recognised as the statement period.
- **S12: the row with a blank narration is dropped.**
- **S13: unreadable** without Claude, as designed.
- **Categories:** given perfect narrations, the keyword rules alone match 2,287 of 3,498 rows (65%). Most misses are merchants no rule knows. Some are wrong matches: "HEALTH INSURANCE" becomes health, "RD INSTALMENT" becomes a loan, "TO SELF ASSESSMENT TAX" becomes an own-account transfer, and "RECHARGE" matches "CHARGE".
