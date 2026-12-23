# Context-aware finance chat: build and test record (December 2026)

The what-if page (`/scenario`) is now one conversation. It answers questions about the uploaded statement, gives guidance, plans goals and runs what-ifs. The "Numbers I'm using" panel fills in from three sources: the statement, the user's saved profile, and what the user confirms in the chat.

## How a message is answered

`api/ask.py` → `scenario.web.handle` with `action: "chat"` → `scenario.assistant.respond`. The router uses rules, in this order:

1. An empty message gets the welcome.
2. A reply to the assistant's own question. A hypothetical, a new question or a different fact is never taken as the answer.
3. A product question gets the SEBI-registered-adviser referral (Compliance Guard's `asks_for_product`).
4. Tax, stocks, insurance and similar get "outside what I can work out", unless it asks about a payment.
5. Plain statements of fact ("I pay 15k rent") become updates to the user's numbers (`intake.facts`).
6. Goal planning: missing details are asked for one at a time, an existing goal is recognised, and the goal is added only after a yes.
7. What-ifs: the engine's new `monthly_change` question type, or its existing types.
8. Guidance: "spending too much", emergency fund, saving each month.
9. Statement questions: `intake.ledger`, over the transactions in this tab only.
10. Anything else: one AI rephrase (when Claude is set up, and only if it adds no numbers), then a clarifying question.

All figures come from code: `intake.ledger` for transactions, `scenario.engine` for budgets and plans. The Explainer may reword an answer, and the Compliance Guard checks every figure in it against those numbers. There is still no fifth agent: the router sits in front of the four.

## Data integrity rules in `intake.ledger`

- Transfers, SIP and investment payments, and one-off purchases are reported as "not counted as spending", with their totals.
- Income is salary and other income only. Refunds and transfers in are shown apart.
- Lines with no clear category are counted, and said to be unclassified.
- A payee counts as recurring only with one payment a month in two or more months, within 15% of each other.
- Every answer states its period. A month with no data is called unavailable, and no figure is given for it.

## Panel and persistence

Each field shows a status:
- From statement · to confirm
- Confirmed by you
- Edited by you
- Not found yet

Chat updates apply at once, and each can be undone. The confirmed snapshot, each field's status and the goals are saved to the account (`profiles.data`: `snapshot`, `field_meta`, `goals`). Transactions stay in the tab's sessionStorage only (ADR-0008).

A hand edit or confirmed value is never overwritten by statement data. When a newer statement disagrees, the user is asked which to keep. Hypotheticals never change the panel.

## Tests (synthetic statements only)

| Suite | Result |
|---|---|
| `tests/test_chat.py` (A–F, plus the AI rephrase guard) | 30 passed |
| `tests/` total | 131 passed |
| Intake (`01 Intake Agent`, includes the new `test_facts.py`) | 78 passed |
| Scenario | 36 passed |
| Explainer | 7 passed |
| Compliance Guard | 5 passed |
| `tests/chat_journey.test.js` (browser: upload → chat → panel → reload, second user, mobile) | 7 passed |
| `tests/goal_picker.test.js` | 9 passed |
| marketing site check | ok |

Run the browser tests with `python3 serve.py &`, then `node tests/chat_journey.test.js`.

## Not tested

- **Claude (AI) paths.** No API key in the test environment. The AI rephrase is tested only with a stubbed client, and the Explainer's AI wording was not exercised live.
- **Hindi.** The chat's own replies are in English. A Hindi message is translated by Sarvam first, which was not tested here.

## Bugs found and fixed during the build

- "NewsDaily Premium" was categorised as an EMI because "PREMIUM" contains "EMI".
- "1.2 lakh" was read as 1.
- The overview's goal total ignored money already saved for a goal. `required_monthly_saving` and `goal_timeline` now start from the saved amount.
- While a question about a field was pending, a what-if was taken as the answer: the salary became ₹10,000. Now a question or a different fact never answers a pending question.
- The chat failed for users with no goals yet. It now works and asks what they are saving for.
