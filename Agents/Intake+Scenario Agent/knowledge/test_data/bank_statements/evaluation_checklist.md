# Evaluation checklist

Fill in one copy per run. Note the app version, the reader used (Claude or text fallback) and the date. Compare with `ground_truth/<same name>.json`. Field names below are from that file.

Pass marks are suggested starting points, not agreed targets.

| # | Area | What to check | Suggested pass mark | Best statements | Result |
|---|---|---|---|---|---|
| 1 | **PDF text extraction** | Opens; page count = `layout.pages`; text found, or a clear "can't read" message for a scan. S14's text layer is not trusted over the picture | All 15 | S13, S14 | ☐ |
| 2 | **Transaction rows** | Row count = `transaction_count`. No row lost at a page break, and none added from carried-forward, total or header rows. Wrapped narrations are joined | 100% on S01-S12, 95% on S13-S15 | S11, S03, S07, S15 | ☐ |
| 3 | **Dates** | `date` matches, not `value_date`. Year added where missing. Day and month not swapped | 100% | S04, S09, S10, S12 | ☐ |
| 4 | **Debit or credit** | Direction is right for every row | 100% | S09 (credit first), S04 (DR/CR), S15 (`-` at the end) | ☐ |
| 5 | **Balances** | Opening, closing and every running balance match. Opening + credits − debits = closing. Overdrawn balances stay negative; 0.00 is kept. The app reports `reconciled` | 100% | S06, S08, S03 | ☐ |
| 6 | **Categories** | `category` matches. For `ambiguous` rows, asking the user also passes. A confident wrong answer is worse than a question | 90% of clear rows | S07, S11, S12 | ☐ |
| 7 | **Income** | Total = `income_total`. Not income: loans, refunds, claims, own transfers, friends paying back, cash put back | Within 1% after the user answers questions | S04, S06, S09, S12 | ☐ |
| 8 | **Recurring payments** | Finds `expected_summary.recurring`. Handles a price rise, dollar billing, quarterly payments and a cancelled plan | 90% found, no look-alike purchase marked as recurring | S10, S07, S11 | ☐ |
| 9 | **Own-account transfers** | Every `own_transfer` row is left out of income and spending. The brother in S09 is not treated as an own account | All found or asked about | S09, S15 | ☐ |
| 10 | **Refunds and reversals** | Not counted as income. Failed payments add no spending. S06's returned EMI is counted once. Look-alike purchases are all kept | 100% | S05, S06, S10, S12 | ☐ |
| 11 | **Snapshot** | Compare with `monthly_excluding_one_offs`: salary, other income, rent, EMI, family, card bill, SIP | Within 2% | S01, S02, S04, S06, S11 | ☐ |
| 12 | **Safe to spend** | See below | Within 2% | S01, S05, S06 | ☐ |

## Checking the snapshot (11)

- Answer the app's questions using the JSON: mark `one_off` rows as one-off, and confirm the `category`.
- `day_to_day_spending` here leaves out cash withdrawals and failed payments. FinSight counts both today, so its figure will be higher. Record the gap; don't adjust for it.
- S02's salary must be 52,000, not 60,667.
- S12 covers 16 July to 15 October. FinSight divides by days, so expect small rounding differences from the 3 months used here.

## Checking safe to spend (12)

- `left_after_fixed_monthly` = income − rent − EMI − family − card bill − SIP. It should match the engine's `left_after_fixed`.
- The engine then takes off the saving each goal needs, which depends on the goals entered. Check: safe to spend = `left_after_fixed` − `required_monthly_saving`, and never below zero.
- Check that these do **not** raise the figure: S06's loan of 1,50,000, S09's transfers between own accounts, S11's 1,80,000 from savings, and S04's bonus.
- S05 has 54,889 a month left after fixed costs and spends 52,232 of it, so there is almost no room.
- S06 has 28,376 left and spends 35,663: spending is above what is safe even before goals. The app should say so without blaming the user.

## Findings

| Statement | Row id | Expected | App gave | Area (1-12) | Severity |
|---|---|---|---|---|---|
| | | | | | |
