# Final product release — 24 Dec 2026

Baseline: `main` at `c4bb474`. Fixture: the synthetic FinBank statement `S01_young_salaried.pdf` (account TEST-XXXX-0101, Aarav Samplekar, 1 Sep – 30 Nov 2026), with its answer key, in `01 Intake Agent/tests/data/finbank/`. Synthetic data only.

## What changed and why

| Area | Root cause | Change |
|---|---|---|
| Wrapped narrations | Text reader treated a narration's second line (and lines after a page break) as noise | A line indented to the row's narration column, with no money or date, joins the row; page headers and footers in between are skipped (`reader_text.py`). FinBank: 178/178 narrations equal the answer key (was 51) |
| Rent | Rent was never offered for repeated payments to a person | Same payee, one payment a month, amounts within 2%: one grouped question, "This is my rent" suggested first, the answer applied to every line (`categorize.py`) |
| Questions | Long lists, bank references in the text | Grouped by readable payee, ordered by importance, 3 shown with "Show all N questions"; text such as "₹17,500 to Suresh T, 3 Sep. Every month, or a one-off?" |
| Other count | Two different counts | One `quality.other_lines` count, shown as "N transactions in Other — check them" |
| Emergency savings | — | The closing balance is offered ("Your statement ends with ₹62,415. Is any of this your emergency savings?") and fills the field only when the user picks it |
| Phone table | The category column needed sideways scrolling | At ≤640px the category sits under the description, long text wraps, no swipe hint, Notes header hidden |
| Goal saving | `monthly_needed` rounded down, so saving exactly that amount reached the goal a month late | Rounded up to the whole rupee; pinned test values moved by ₹1 with this reason |
| Explained month | Safe to spend was explained from "left after fixed costs" | One chain: money in − fixed costs − SIP − goal saving, the same in EN and HI, in the template, the facts list and the Explainer prompt; readable goal names and a grounded next step |
| What-ifs | Home loan note assumed rent even when none was confirmed | Rent note only when rent is confirmed; negative left-over explained against now |
| Advice classifier | `/safety` approved "choose/select a small cap fund" while chat asked to clarify | Shared `asks_for_product` patterns cover choose/select/pick/go for/good idea; parametrised test checks both interfaces agree |
| AI claims | Pages described an AI review that does not run without a key | `/api/config` reports `ai: true/false` (never the key); pages say whether AI explanations are on; marketing copy says the same |
| Pricing | — | `mkt website/pricing.html`: proposed launch prices (Free ₹0, Plus ₹149/month, Plus annual ₹999/year ≈ ₹83/month, saves ₹789), "Coming soon" for paid plans, no checkout, linked from menu and footer |

## FinBank figures (engine, independently checked)

Money in ₹68,500 · rent ₹17,500 · SIP ₹5,000 · day-to-day ₹39,301 · Other ₹11,712 · emergency fund not confirmed.
Emergency fund goal ₹3,41,000 by Nov 2027 needs ₹27,517 a month, so safe to spend = 68,500 − 17,500 − 5,000 − 27,517 = **₹18,483**. At today's spending ₹6,699 a month goes to the goal: reached Aug 2030, 33 months late. Day-to-day includes cash withdrawals.

## Tests

- Python: `tests` 421, Intake 78, Scenario 37, Explainer 7, Guard 6 — all pass (`tests/test_release_2026_12_24.py` is new, 38 tests).
- Browser: `audit_journey` 10, `chat_journey` 7, `goal_picker` 9, `finbank_journey` 2 (phone 390px and desktop; marketing site → pricing → upload → rent → snapshot → confirm → chat → explained month → what-if → /safety) — all pass locally.
- Marketing: `python3 "mkt website/test_site.py"` — links, engine figures, pricing figures and honesty checks.

## Not verified here

- AI Explainer and Guard AI review: `ANTHROPIC_API_KEY` is not set on the finsight-intake-scenario project, so only the fixed wording and the Guard's rules run.
- Vercel preview pages cannot be opened from the build environment.
