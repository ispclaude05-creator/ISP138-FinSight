# Analysis engine audit (December 2026)

Scope: the analysis path of the combined site in `Agents/Intake+Scenario Agent/`. Every finding below was checked
against the code and, where possible, reproduced with the synthetic statements in
`01 Intake Agent/tests/data/sample_statements/`. Rohit Verma's statement is `04_overdraft_negative.pdf`.

## How a number travels

| Step | Code | Owns |
|---|---|---|
| PDF → rows | `intake/reader_claude.py` (AI transcription), `intake/reader_text.py` (text layer / browser OCR fallback) | transcription only |
| Rows → categories | `intake/categorize.py`, keyword rules in `intake/config.py` | classification, user questions |
| Consistency check | `reader_text.check_balances`, new `intake/quality.py` | reconciliation, statement quality |
| User confirmation | `01 Intake Agent/public/index.html` (edits, answers, added lines) → `POST /api/intake {action: snapshot}` | corrections |
| Confirmed rows → monthly profile | `intake/snapshot.py` | normalisation to monthly figures |
| Profile → numbers | `scenario/engine.py` (`monthly_budget`, `goal_timeline`, `run_scenario`) | every calculated figure (ADR-0002) |
| Question → scenario | `scenario/agent.understand` (AI) or `scenario/reader.py` (rules) | picks a scenario, never computes |
| Numbers → words | `explainer/agent.py` + `explainer/pipeline.py`; engine wording in `scenario/agent.template_answer` | explanation (ADR-0006) |
| Words → verdict | `guard/rules.py` then `guard/agent.judge` | approve / reject / escalate (ADR-0009) |
| Display | `03 Explainer Agent/public/index.html` (Get Analysis), `02 Scenario Agent/public/index.html`, `account.js` (`guardTrace`) | presentation only |

## The Rohit recording, reproduced

The statement itself reconciles: opening ₹2,140 + credits ₹28,000 − debits ₹44,749.93 = closing −₹14,609.93
(38 rows). The deterministic text reader extracts it exactly and finds no problem.

The recording showed income ₹30,000 with a `balance_mismatch` warning. Feeding the pipeline the same 38 rows with
**one change — the salary row read as ₹30,000 instead of ₹28,000** (its printed running balance is ₹30,140)
reproduces every recorded figure: income ₹30,000, outflow ₹44,750, shortfall −₹14,750, "after rent and EMIs"
₹4,000, "After the change: ₹4,000", safe-to-spend ₹0, emergency fund 0 months, and `balance_mismatch`.

So the recorded numbers were internally consistent arithmetic on a mis-transcribed input. The true figures are
income ₹28,000 and a shortfall of −₹16,750. That the AI reader produced exactly this misread could not be checked
here (no API key or network access to the model in this environment); it is the only single-row error consistent
with every recorded figure.

## Confirmed bugs

| # | Bug | Root cause | Severity | Where |
|---|---|---|---|---|
| 1 | A misread amount is detected but not located; the snapshot is then used as if verified | `check_balances` returns two generic sentences; the running balances printed on each row (which pin the misread to row 1 and give the correct ₹28,000) are never used to explain the problem | High | `reader_text.check_balances`, `pipeline.draft`, `snapshot.build` |
| 2 | No statement-quality state: totals, difference, period and page count are never shown | Only a boolean `reconciles` reaches the profile | High | `snapshot.build`, `scenario/web.clean_profile` |
| 3 | Overdraft hidden: closing balance −₹14,609.93 becomes ₹0, and the `negative_balance` flag is dropped before the engine | `max(closing, 0)` in `snapshot.build`; `clean_profile` keeps only `balance_mismatch` | High | `snapshot.build`, `scenario/web.clean_profile` |
| 4 | Emergency fund "0 months" presented as fact; it is really "the bank balance on this one statement", not confirmed savings | Engine always starts the fund from the statement's closing balance, with no source label and no way to enter savings held elsewhere | High | `engine._side`, `engine.goal_timeline` |
| 5 | Two different emergency-fund targets on one screen (goal ₹2,68,000 vs fund target ₹2,68,500) | Snapshot rounds the goal to ₹1,000; the engine recomputes 6 × outflow unrounded | Medium | `snapshot.build`, `engine._side` |
| 6 | "After the change: ₹4,000" on Get Analysis, where nothing was changed | The engine fallback wording reuses the what-if template for `safe_to_spend`, whose "scenario" sets spending to the safe amount | High | `scenario/agent.template_answer` |
| 7 | Safe-to-spend ₹0 with no reason given | Engine returns `max(safe, 0)` only; ADR-0001 asks for the real figure and the goal that slips | Medium | `engine.run_scenario` (`safe_to_spend`) |
| 8 | A Compliance Guard that errored or timed out is reported as "The guard rejected the AI drafts" | `review()` fails closed with verdict `reject` and the pipeline labels it `guard_rejected` (an existing test asserts this) | High | `explainer/pipeline.explain_checked`, `account.js guardTrace` |
| 9 | Any `TypeError`, including a bug in our own code, is reported as "AI unavailable" | `except TypeError` is used to detect a missing API key | Medium | `explainer/pipeline`, `scenario/agent`, `scenario/web` |
| 10 | A statement that is not whole calendar months is mis-scaled (10–20 Sep → 1 month; 25 Sep–5 Oct → 2 months, halving every figure) | `_months` counts calendar months touched | High | `snapshot._months` |
| 11 | Transfers between the user's own accounts count as income and spending | No transfer category; "own account" credits fall through to `other_income` | High | `intake/config.py` rules |
| 12 | Loan disbursals count as income | No rule; falls through to `other_income` | High | `intake/config.py` |
| 13 | Overdraft interest and bank fees are mixed into "Other" spending | No separate category | Low | `intake/config.py` |
| 14 | Uncertain classifications look as certain as rule matches | Lines carry no basis or confidence; unknown credits are counted as income without a question | Medium | `categorize.categorize` |
| 15 | A one-off expense or bonus becomes a monthly figure | Every line is averaged over the period | Medium | `snapshot.build` |
| 16 | Duplicate rows (same date, amount and printed balance) are not detected | No check | Medium | new `quality.py` |

## Potential issues needing more evidence

- Whether the live deployment has `ANTHROPIC_API_KEY` set. "AI explanation unavailable / No AI draft / Guard not
  run" is exactly what the code shows when the key is missing, but a timeout or API error produces the same screen.
  The fix makes these distinguishable (`not_configured` vs the error type); the live cause needs the Vercel logs.
- Refunds are excluded from income but not netted against the spending they reverse, so spending is overstated
  when refunds exist. Linking a refund to its purchase needs merchant matching; left as a visible limitation.
- Cash withdrawals count as spending; if the user also adds the cash expenses by hand they are counted twice.
  Now flagged on screen, not prevented.
- ADR-0004 says the emergency fund is **3** months of costs; the code uses **6** (`EMERGENCY_FUND_MONTHS`). Not
  changed; logged as an open decision.

## Existing tests affected

- `03 Explainer Agent/tests/test_pipeline.py::test_model_escalation_and_unavailable` asserts the mislabel in bug 8
  (`fallback == "guard_rejected"` when the guard breaks). Its expectation changes to `guard_error`; the test stays.
- `01 Intake Agent/tests/test_intake.py` rule table: lines that now match the transfer, bank-charge or one-off rules.

## What changed (rules a reader of the code should know)

| Rule | Before | Now | Code |
|---|---|---|---|
| Statement quality | `balance_mismatch` flag only | `reconciled` / `unreconciled` / `incomplete` / `extraction_error` (plus `awaiting_confirmation` on every draft), with totals, difference, days, pages and each broken row | `intake/quality.py` |
| Misread row | "running balance(s) don't follow" | Row named; the printed balances' implied amount offered as a choice; the default keeps what was read. A pair of breaks that cancel is an edited/misprinted balance: no amount is suggested | `quality.row_breaks`, `quality.questions` |
| Row read twice | not detected | Same date, amount, description and balance: asked, default keep | `quality.duplicates` |
| Own-account transfers, loan credits | income / spending | `transfer`: neither | `config.CREDIT_RULES`, `DEBIT_RULES` |
| Overdraft interest, bank fees | "Other" | `bank_charges` (still spending) | `config.DEBIT_RULES` |
| Unrecognised money in | income, silently | income by default, with a question (income / own account or loan / refund); each line carries `basis` rule / ai / guess / user and `why` | `categorize.categorize` |
| One-off lines | averaged into every month | Spending ≥ ₹10,000 and bonus-like or large non-salary credits are asked about; marked lines are listed but left out of monthly figures | `categorize.one_off_question`, `snapshot.build` |
| Months in a statement | calendar months touched | Whole calendar months if the period is whole months, else days ÷ 30.44. Salary and fixed payments ÷ months they were paid in (never fewer than whole months covered) | `snapshot._months`, `snapshot.per` |
| Closing balance below zero | shown as ₹0, flag dropped before the engine | `closing_actual`, `overdrawn_by` kept and shown; the engine still starts goals from ₹0 | `snapshot.build`, `scenario/web.clean_profile` |
| Emergency fund | starts from the statement's closing balance; target recomputed (₹2,68,500 vs goal ₹2,68,000) | User's confirmed savings if given, else the closing balance, labelled with its source; one target (the goal's) everywhere | `engine.ef_start`, `engine.emergency_fund` |
| Safe-to-spend | `max(safe, 0)` only | Also `safe_to_spend_before_floor`, `left_after_fixed`, `why_zero`, goals slipping at current spending (ADR-0001) | `engine.run_scenario` |
| What-if output | baseline / scenario | plus `breakdown` and `change` (label, inputs, changed fields before→after, difference, start month, snapshot source and quality; `is_what_if` false for safe-to-spend) | `engine._change`, `engine.breakdown` |
| Fixed wording | "After the change" for safe-to-spend; Western digit grouping | Separate wording for safe-to-spend; shortfall breakdown; overdraft; fund source; Indian grouping; checked by the guard's deterministic rules | `scenario/agent.template_answer`, `explainer/pipeline._template` |
| AI / guard states | guard error shown as "rejected"; any `TypeError` shown as "AI unavailable" | `status.explainer` not_run / drafted / not_configured / error; `status.guard` not_run / passed / rejected / escalated / error; `source` ai / engine_template; `diagnostics` hold error class names only. Missing key detected up front (`NotConfigured`) | `explainer/pipeline.py`, `scenario/agent.client` |
| Guard rule | — | A draft that says "after the change" when nothing changed is rejected | `guard/rules.check` |

The one existing test whose expectation changed is `test_model_escalation_and_unavailable` (`guard_rejected` →
`guard_error`); it asserted the bug.

## Verification

- Unit and regression tests: `pytest` in each agent folder, and `pytest tests` in `Agents/Intake+Scenario Agent/`
  (synthetic data only; expected values worked out by hand in the test comments).
- Browser journey (`serve.py` + Chromium, no API key): upload 04 (Rohit) and 28 (edited balance) → check the
  quality panel → confirm → a what-if → Get Analysis. Two bugs were found this way and fixed (savings field sent as
  text; fixed wording used the wrong side's emergency-fund cover).
- **Not tested:** the AI reader, Explainer and Guard models (no API key or network access to the model here).
