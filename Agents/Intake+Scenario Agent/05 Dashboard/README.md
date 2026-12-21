# Dashboard pages

One page (`public/index.html`) serves six routes and picks its view from the path:

| Route | What it shows | Where the numbers come from |
|---|---|---|
| `/dashboard` | Balance, income, expenses, savings, monthly summary, spending breakdown, recent transactions, goals, budget progress, safe to spend | Saved snapshot; engine (`/api/ask` `action: "numbers"`) for goals and safe-to-spend |
| `/transactions` | Search, category and income/expense filters, sorting, details | This tab's confirmed lines only (`sessionStorage`), never stored (ADR-0008) |
| `/analytics` | Income vs expenditure, spending trends, category expenses, savings growth, cash flow, latest month vs average | Monthly totals saved at confirm (`history`), snapshot averages |
| `/budgets` | Monthly limits per category, spent, remaining, progress, alerts | `budgets` in the profile, snapshot averages |
| `/goals` | Targets, dates, saved so far, projected date, timeline | Profile goals; engine goal timeline |
| `/reports` | Printable summary, income statement, CSV download | All of the above |

`public/ui.js` (served at `/ui.js`) holds the reusable parts: StatCard, DashboardHeader, AnalyticsPanel, the charts
(grouped bars, lines, cash flow, donut, ranked bars), TransactionTable, BudgetCard, GoalCard, and the empty, loading
and error states. The sidebar, top bar, notification panel and profile menu are in `../00 Account/public/account.js`.

## Data saved to the account

Two keys were added to the existing `profiles.data` JSON. There is no new table or column.

- `history`: one row of monthly totals per statement month (`{month, income, outflow, saved, by: {category: amount}}`), written when a statement is confirmed. These are totals only, never transactions. Deleting the snapshot on My Profile deletes these too.
- `budgets`: `{category: monthly limit in rupees}`, written by the Budgets page.

## Sample preview

`?sample=S01` (any `case_id` in `profiles.json`) shows a made-up person from the test set, under a banner saying so.
It is never saved and never mixed with the account's own data.
