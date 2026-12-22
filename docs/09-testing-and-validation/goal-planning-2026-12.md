# Goal planning in the what-if chat (December 2026)

## Diagnosis

"How much do I need to save per month if I want to make the downpayment for the house by May 2028?" was
answered "I couldn't match that to a change I can calculate."

- The live site has no AI key, so questions go to the built-in reader, `scenario/reader.py` `read()`. It knew
  six scenario types (home loan, job switch, SIP restart/pause, family transfer, safe-to-spend) and no goal
  questions: nothing matched "save … downpayment … by May 2028", so it returned `not_understood`
  (`scenario/web.py` `handle`, action `understand`), and the page offered every action chip.
- The AI path had the same gap: the `run_scenario` tool's `question_type` enum had no goal type.
- The engine could already work out what each goal needs per month by its saved date
  (`required_monthly_saving`), but only as one total for safe-to-spend: no per-goal answer, no proposed date,
  no savings already set aside for a goal.
- Goals stored only name, amount and month. "Saved so far" did not exist, so every goal except the emergency
  fund was silently counted from ₹0.
- `amounts()` read "May 2028" as ₹2,028; "Can I afford my existing goals?" went to safe-to-spend.
- `tests/test_reader.py` had no goal questions.

## What was added

- **One new scenario type, `goal_plan`** (`scenario/engine.py`), with modes `required`, `projection`, `extra`,
  `missed`, `feasibility`. It reuses the engine's month counting (contributions from the month after the
  statement, up to and including the deadline month), `months_to_reach`, `monthly_budget` and rounding.
  `monthly_needed()` is now shared with `required_monthly_saving`, which gives the same results as before.
- **No invented values.** Savings already set aside for a goal come from the goal record (`saved_amount`) or
  from the user in the chat; if neither, the engine returns `missing_info: ["saved"]` and the page asks. The bank
  balance is not assigned to a goal (the emergency fund keeps its existing documented rule). Returns are 0
  unless the user asks, and then use the engine's `GOAL_RETURN_PCT`.
- **Proposed versus saved.** A requested deadline or amount is reported as `proposed` with `hypothetical: true`,
  next to the saved value and the monthly amount at the saved deadline. The engine never writes to the profile;
  the page changes the saved goal only when the user presses "Make May 2028 my goal's deadline" (or the
  target / saved-so-far buttons).
- **Feasibility.** The result says whether the required amount fits the monthly surplus after what the other
  goals need (`fits`, `fits_alone`, `does_not_fit`), the shortfall, and the earliest month if all the surplus
  went to this goal. An SIP marked as funding the goal (`sip_linked`) counts as its contribution.
- **Understanding** (`scenario/reader.py`): goal cues and modes, month-and-year dates (May 2028, may'28,
  05/2028, 2028-05, "by 2028"), "N months earlier/later", "in N months", missed months, monthly or yearly
  contributions, typo correction against a small vocabulary (`difflib`), and `match_goal()` (house ~ flat ~
  downpayment, or the goal's exact target amount). Several equal matches are returned as choices; the AI and
  rules readers both go through `web.resolve_goal`.
- **Fallback.** A question that can't be classified gets its likely subject and only the actions that fit it;
  tax, insurance, stocks and similar are named as unsupported.
- **Wording.** `scenario/agent.goal_answer` (fixed wording, English and Hindi) and the Explainer prompt use
  the layout "Your goal / What this means / Assumptions"; every number is a field of `extra.goal_plan`.

## Data

No database change: `saved_amount`, `monthly_contribution` and `sip_linked` are optional fields on a goal in
the confirmed snapshot (stored as JSON). Old snapshots without them still load.

## Limits

- Monthly contributions only; a yearly amount is divided by 12. Contributions are assumed at month end.
- `round()` is the engine's rounding: ₹19,444 × 18 is ₹8 short of ₹3,50,000.
- Amounts told in the chat are remembered for that chat only, unless saved with the button.
- "One-off expense" is not a scenario type (it was not one before either).
- New chat text is English-only in the page's Hindi mode; the fixed answers have Hindi wording.
