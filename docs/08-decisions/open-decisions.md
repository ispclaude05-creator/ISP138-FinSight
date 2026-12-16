# Open decisions, contradictions and missing information

Each item needs an owner and a decision date. Resolve one by writing an ADR and moving it to the [decision register](decision-register.md).

## Open decisions

| ID | Question | Options | Blocks |
|---|---|---|---|
| <a id="od-1"></a>OD-1 | Who pays first? | Individuals at ₹899/yr; employer pilot | Pricing, deposit-page reading |
| <a id="od-2"></a>OD-2 | How do ADR-0001 to 0010 map to the six original records? | — | Decision history |
| OD-3 | Is payday refresh in the MVP? | In (Roast Room condition, brief); after v1 (reflection docs list it as "next") | MVP scope |
| OD-4 | What is "money available until payday": balance or income minus spending? | — | Engine |
| OD-5 | Buffer: whole buffer, monthly top-up, or percentage? | — | Engine |
| OD-6 | How is "how long the goal slips" calculated? | — | Engine, UI |
| OD-7 | Raw statement retention period | — | Privacy |
| OD-8 | How are paused SIPs treated? | — | Engine (reported bug) |
| OD-9 | What counts as a "user" for the stop rule? | — | Validation |

## Contradictions found

| ID | Contradiction | Sources | Needs |
|---|---|---|---|
| C-1 | Payer: reflection docs leave it blank; brief presents ₹899 individual as the direction | Reflection docs vs brief | OD-1 |
| C-2 | Payday refresh: MVP feature (brief) vs "what we want to add next" (reflection docs) | Brief vs reflection docs | OD-3 |
| C-3 | Brief says six decision records; reflection docs give four grilling decisions; brief lists five different decision areas, only one overlapping | Brief vs reflection docs | OD-2 |
| C-4 | Definition wording: "buffer top-up" (doc 1) vs "safety buffer" (doc 2) | Reflection docs | OD-5 |
| C-5 | Reflection doc 1 calls FinSight a "four-agent co-pilot" while describing v1 as Intake + engine | Reflection doc 1 | History only; no action |
| C-6 | Glossary named `GLOSSARY.md` (reflection doc 1) vs `docs/` glossary (brief) | Reflection doc vs brief | Push original |
| C-7 | Roast Room "seven advisors, two rounds" (brief) not stated in reflection docs | Brief | Confirm |
| C-8 | `Shze2026` repo milestones (generic, release due 24 Dec 2026) do not match FinSight plan dates | Shze2026 repo | Decide which repo is canonical |

## Missing information

Source code; test files and results; the specification and its 13 test cases; the original glossary and decision records; prototypes and screenshots; Roast Room raw output; deposit-page outcome; owners for milestones; technology stack.
