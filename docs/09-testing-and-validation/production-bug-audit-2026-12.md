# Production bug audit, December 2026

Reported from production: a salary the user never gave, arithmetic that didn't add up, family transfers in "Other",
a failed payment counted as spending, a reconciled statement shown as incomplete, the chat re-asking confirmed
figures, AI never running, and a product-selection question answered. Synthetic data only throughout.

## Root causes and fixes

| # | Symptom | Root cause | Fix |
|---|---|---|---|
| 1 | "You told me ₹29,000" (user never said it); panel ₹28,000 | The chat page reused the account's saved `field_meta` with no source or date, and saved a "yes" to a *statement* figure as `source: conversation`, which the conflict message then called "you told me". Saved values were keyed by field only, so a figure from an earlier statement or session came back as the user's. The facts parser also read "I paid 29000 for my laptop" as a salary, and "29000 credit card bill" as ₹29,000 crore. The profile's take-home pay was never compared. | Every value carries `v: 2`, source (statement / profile / manual / conversation), status, date and period. Entries without them are not reused (shown from the statement instead). A confirmed statement figure keeps source `statement`. "You told me" only for typed values, with the date. A profile take-home that differs from the statement is shown next to it and asked once. The salary cue needs the user's own pay ("my salary", "I earn"); units need a word boundary. The tab's uploaded snapshot carries its owner, so another account in the same tab never sees it. |
| 2 | Safe to spend ₹43,702 next to a hand-worked ₹43,701; "Left over ₹33,427" unexplained | Each total was rounded separately from unrounded inputs, and "safe to spend" and "left over" were never defined side by side. | `engine.breakdown` is the one chain: income − named fixed costs = left after fixed costs; − SIP − spending = left over. Safe to spend = left after fixed costs − SIP − goal saving. Every total is the sum of the rounded parts shown. The page, the fixed wording and the Explainer prompt use it. |
| 3 | "Rent and EMIs ₹24,500; left after all fixed payments ₹52,500" | The wording named rent and EMIs but the subtraction also took money sent home. | Every deduction is named: "Money in ₹85,000. Rent ₹18,000, loan EMI ₹6,500, money sent home ₹8,000, so ₹52,500 is left after fixed costs." |
| 4 | 3 × ₹8,000 to SHASHI SHAH/FAMILY in "Other"; money sent home ₹0 | No rule for person-to-person payments in capitals, and nothing looked across lines. | `categorize.recurring_groups`: repeated payments to one payee at a similar amount (±10%) become one question for all of them. The default is "money sent home" only when the narration names family. A different-sized payment to the same person is not grouped. Money in gets the same pattern ("Is this regular income?"). |
| 5 | Failed UPI payment counted as spending, reversal as a refund | Lines were categorised one at a time. | `categorize.link_reversals`: a payment and an opposite line of the same amount within 10 days, where either says failed / reversal / returned, become `reversed` (neither spending nor income), each naming the other. |
| 6 | Opening/closing "–", "Statement may be incomplete" though all 46 lines add up | The text reader only read balances from a heading row with the figures on the next line; "Opening Balance: Rs. …" on one line was missed. | The reader also reads the figure on the label's own line. If neither balance can be read but every row has a running balance, they come from the first and last rows, and the panel says so. One balance missing still means "incomplete": a page may be missing. |
| 7 | After Confirm, "8 to confirm" and "figures you haven't confirmed yet" | The chat page marked every statement figure "to confirm" even though the user had just confirmed the snapshot. | Figures from a confirmed snapshot are "From statement · confirmed (period)". Only a real disagreement is left to confirm, and it is asked once. |
| 8 | "Goals not on track: Emergency fund" next to "On track" | For safe to spend, the wording took goal statuses from the "spend exactly the safe amount" side; the table showed today's. | The wording uses the same side as the table, so there is one status. |
| 9 | Every answer "no AI draft, Guard NOT RUN" | `ANTHROPIC_API_KEY` (or `ANTHROPIC_AUTH_TOKEN`) is not available to the finsight-intake-scenario project's production functions. Other variables are (`/api/config` returns the Supabase settings). | Configuration only, outside the code. The trace now shows exactly what ran: "No AI draft → AI review not run · Rule check passed · Fixed wording, no AI". |
| 10 | "Should I put my savings in a small cap mutual fund?" answered | The product-question patterns covered "which/best fund" but not "should I invest/put … in <product>", "is <product> right for me", "where should I put my savings", "which SIP", or Hinglish/Hindi forms. | Added those patterns (English, Hinglish, Hindi). Education ("What is a small cap fund?") and the user's own plan ("What if I stop my SIP?") still pass. |
| 11 | English left in Hindi; ISO dates; wording; mobile | The dictionary translation can't match sentences that contain numbers; dates were printed raw; the phone CSS hid every `.ghost` link (including Log in); the table had no cue that it scrolls. | Built sentences carry their own Hindi. `FS.fdate` shows 30 Nov 2026 / December 2027 (data stays ISO). The explanation is asked again in the new language without a reload. Log in stays visible. The table has edge shadows and a swipe hint. The requested wording changes are made. |

## Tests

- `tests/test_audit_2026_12.py`: scenarios B, C, D, A (parser), J, E, G, H in Python (19 tests).
- `tests/audit_journey.test.js`: scenarios A, B, C, E, F, I, J and mobile in the browser (6 tests).
- Synthetic statement: `01 Intake Agent/tests/data/audit_2026_12/family_transfers_reversal.pdf`, made by `01 Intake Agent/tools/make_audit_statement.py`.
- Guard: `04 Compliance Guard/tests/test_guard.py::test_product_selection_questions_escalate`.

Existing expectations changed because they encoded a reported bug, each with a comment:

- `test_chat.py`: a "yes" to the statement's salary is recorded as source `statement`, not `conversation`. A typed value is still `conversation`.
- Two date strings in `test_chat.py`.
- `chat_journey.test.js`: the welcome no longer re-asks a confirmed salary, the badges carry source and date, and the welcome dates read "1 Oct 2026".
