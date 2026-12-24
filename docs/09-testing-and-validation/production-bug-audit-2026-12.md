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

## Follow-up fixes (same branch, before merge)

| # | Symptom | Root cause | Fix |
|---|---|---|---|
| 12 | The chat's replies were English with Hindi selected | Only the page and the "explained month" wording had Hindi. The chat assistant (`scenario/assistant.py`) wrote every sentence in English and forced the data explanations to `language: "en"`. Hindi typed questions only routed correctly when the optional Sarvam translation key was set; Hinglish never did. | Each sentence the assistant writes has its Hindi beside it (`T(en, hi)`), chosen once per turn from `profile.language`. Both versions are built from the same computed figures, so the numbers can't differ, and both go through the same Guard rule check. Common Hindi and Hinglish phrasings ("अक्टूबर में खाने पर कितना खर्च किया?", "mera kiraya 18000 hai") are mapped to the English the rules read (`assistant.HINGLISH`); the Guard still checks the original words. The salary-conflict message and buttons on the chat page are in Hindi too. |
| 13 | "Your statement covers 1 Aug 2026 to 29 Oct 2026" for a statement printed 1 Aug to 31 Oct | `ledger.coverage` took the first and last transaction dates. The printed period (`period.first_day/last_day`) was in the snapshot, but the chat page didn't send it and the API dropped it. | `coverage(lines, stated)` uses the printed period when it holds every transaction, else the transaction dates. The page sends it and the API keeps it (valid ISO dates only). October is then a whole month, not "only part of October". |
| 14 | Emergency fund: the user's ₹45,000 goal shown as "6 months would be ₹45,000"; savings taken from the bank balance without asking | The chat called the target "6 months" whatever its source, and the card labelled a goal target "6 months × costs" (6 × costs was really ₹2,70,684). The current amount silently defaulted to the statement's closing balance (₹1,12,499), which can hold money meant for other things, so the goal could look reached on a guess. | Two figures, two sources. **Target**: the user's goal is never replaced; the card says "Your goal · guide: 6 months × ₹45,114 = ₹2,70,684" (the guide now multiplies the rounded monthly cost shown, so the parts multiply exactly). **Savings**: a new "Emergency savings, all accounts" figure in Numbers I'm using, only ever from the user (upload page, the panel, or the chat). It shows "Not found yet" until given, and the chat asks once ("How much do you have set aside for emergencies…?"). Until then the closing balance is used and labelled "Assumed: this statement's closing balance, not confirmed". "My emergency fund target is 45000" is not read as savings. |
| 15 | The explained month ignored the user's confirmed numbers | "Explain my month" ran on the raw uploaded statement, so a salary chosen from the profile, emergency savings or edits in the panel were not used. | It runs on the statement with the panel's confirmed figures on top, the same numbers the chat uses. |
| 16 | After choosing between profile and statement salary, a later "no" was read as "that's not my salary" | The welcome's pending salary question stayed open after the user answered it with the buttons. | Choosing a button closes that question. |
| 17 | A page error in Hindi when a chat message was replaced right after being added | The shared translator read the parent of a text node that had already been removed. | The translator skips nodes with no parent. |

## Still unresolved

- **AI Explainer and AI Guard review in production** are not running: the finsight-intake-scenario project has no `ANTHROPIC_API_KEY` in Production. Not verified as working; see "Turning the AI on in production" below. Until it is set, every answer is the engine's fixed wording, checked by the Guard's rules.
- **Sarvam translation** (optional, for Hindi questions the word list doesn't cover): not verified. The key saved for testing was rejected (HTTP 403, invalid key), and whether `SARVAM_API_KEY` is set in production is unknown.
- **Hindi and Hinglish coverage** is a word list: the phrasings in the tests work; others may get "could you put it another way". Suggestion chips in the chat stay English.
- **The emergency-fund default** still uses the closing balance until the user answers (labelled as an assumption). Removing the default would change every goal timeline, so it is left for a product decision.
- Preview deployments can't be opened from the test environment (network policy), so the preview was not checked in a browser.

## Turning the AI on in production

The Explainer and the Guard's AI review read `ANTHROPIC_API_KEY` (or `ANTHROPIC_AUTH_TOKEN`) from the server's environment
(`scenario/agent.py`, `guard/agent.py`). Set it in Vercel only, never in the repository, chat or logs.

1. In the Vercel dashboard, open the team that owns the project, then the project **finsight-intake-scenario**. It serves
   https://finsight-intake-scenario.vercel.app; **finsight-marketing-website** is a different project and needs no key.
2. Open **Settings → Environment Variables**.
3. Add a variable: key `ANTHROPIC_API_KEY`, value the key from the Anthropic Console. Set **Environments** to
   **Production** only, and mark it **Sensitive** if offered. Save.
4. Variables only reach new deployments: open **Deployments**, find the latest **Production** deployment, open its menu
   and choose **Redeploy**.
5. Check it: open /future, upload the synthetic audit statement, confirm, and press **Explain my month**. The answer trace
   should read "Explainer wrote 1 draft → Compliance Guard Approved · AI explanation", not "No AI draft → AI review not run
   · Fixed wording, no AI".

## Tests

- `tests/test_audit_2026_12.py`: scenarios B, C, D, A (parser), J, E, G, H, plus coverage dates, emergency fund and Hindi/Hinglish chat (51 tests).
- `tests/audit_journey.test.js`: scenarios A, B, C, E, F, I, J, coverage + emergency fund, Hindi chat, and mobile in the browser (8 tests).
- Synthetic statement: `01 Intake Agent/tests/data/audit_2026_12/family_transfers_reversal.pdf`, made by `01 Intake Agent/tools/make_audit_statement.py`.
- Guard: `04 Compliance Guard/tests/test_guard.py::test_product_selection_questions_escalate`.

Existing expectations changed because they encoded a reported bug, each with a comment:

- `test_chat.py`: a "yes" to the statement's salary is recorded as source `statement`, not `conversation`. A typed value is still `conversation`.
- Two date strings in `test_chat.py`.
- `chat_journey.test.js`: the welcome no longer re-asks a confirmed salary, the badges carry source and date, and the welcome dates read "1 Oct 2026".
- `test_chat.py::test_B_emergency_fund_says_what_it_assumed`: the assumption is now named exactly ("counted this statement's closing balance as emergency savings") instead of "counted your whole bank balance". The test still checks the reply admits the assumption.
