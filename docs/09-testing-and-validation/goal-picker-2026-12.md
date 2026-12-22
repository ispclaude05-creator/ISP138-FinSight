# "What are you saving for?" goal picker (December 2026)

## Where it lives
- `00 Account/public/account.js`: `GOAL_CATALOGUE` (the 7 categories and 40 goals, names only), `goalPicker()` (the searchable
  combobox) and `goalIdeas()`, which puts the picker over the existing goal rows. Setup, My Profile and the what-if page all use it.
- `00 Account/public/shell.css`: `.gp-*` styles.
- Picking a goal adds a row with **only its name**, plus `category` and `kind` (`predefined` / `custom`). The amount and
  month stay empty until the user types them.

## Data
- No database migration. Goals were already stored in the user's own `profiles.data` row (row-level security: read and
  write own row only). Custom goals go in `profiles.data.custom_goals`, so they belong to that user and nobody else.
  Predefined goals are code (`GOAL_CATALOGUE`), not user records.
- A goal record keeps name, target amount, month, and optionally category, kind, saved so far, monthly contribution
  and SIP link. The goal editor now keeps those extra fields when a row is edited instead of dropping them.
- Intake (`clean_goals`) and the scenario API (`_goal`) keep `category` (≤ 40 characters) and `kind` (only `predefined` or
  `custom`), and drop anything else. The engine never reads them, so a custom goal is calculated exactly like a predefined one.

## Tests
- `tests/goal_picker.test.js` (browser, demo accounts): `python3 serve.py &` then `node tests/goal_picker.test.js`.
- `tests/test_goal_planning.py`: labels through intake/scenario, identical engine results, goal names matched in questions.

## Limits
- No per-goal ID, created/updated timestamps per goal or priority field: goals stay a list in the profile, as before.
  Custom goals do record `created_at`. The engine funds goals in deadline order, as before.
- New picker text is English in Hindi mode.
- Custom goals can't be renamed or deleted from the picker yet; removing the row removes the goal from the plan only.
