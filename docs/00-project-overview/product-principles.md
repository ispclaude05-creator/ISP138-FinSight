# Product principles

These rules hold for every feature. A change to any of them needs a decision record ([how](../adr/README.md)).

| # | Principle | Source | Status |
|---|---|---|---|
| P1 | All financial calculations are done by deterministic code, never by an LLM | Brief; reflection docs ("gets her number from the engine") | Accepted ([ADR-0002](../adr/ADR-0002-deterministic-engine-does-all-maths.md)) |
| P2 | The AI gathers information, talks to the user and explains outputs | Brief | Accepted (follows from P1) |
| P3 | The user confirms the snapshot before anything is calculated | Brief; reflection docs ("checks the snapshot") | Accepted |
| P4 | FinSight never moves money for the user | Brief | Accepted per brief; no ADR seen |
| P5 | No recommending or ranking specific investment products | Brief; reflection docs (Guard blocks fund names) | [ADR-0005](../adr/ADR-0005-education-only-no-product-ranking.md) |
| P6 | Educational information is never presented as personalised regulated advice | Brief | Accepted per brief |
| P7 | User financial information is protected; raw statements are deleted after confirmation | Brief | [ADR-0008](../adr/ADR-0008-delete-raw-statements.md); retention period UNKNOWN |
| P8 | Employers never see individual financial data | Brief; reflection docs ("anonymised usage totals") | [ADR-0007](../adr/ADR-0007-employer-sees-anonymous-totals-only.md) |
| P9 | Development and testing use synthetic data only | Brief; reflection docs ("made-up bank statement") | Accepted |
| P10 | No API keys, passwords or real financial data in GitHub | Brief | Accepted |
| P11 | A negative safe-to-spend is shown honestly, with the goal that slips | Reflection docs | [ADR-0001](../adr/ADR-0001-safe-to-spend-definition.md) |

## How the principles show up in the product

- **P1 + P2:** the [Intake Agent](../05-agents/intake-agent.md) only fills in a snapshot; the [engine](../04-system-architecture/financial-engine.md) produces every number. A future [Explainer](../05-agents/explainer-agent.md) may only quote engine numbers ([ADR-0006](../adr/ADR-0006-explainer-uses-engine-numbers.md)).
- **P3:** the confirm screen is a required step in the [user flow](../03-product-design/user-flows-and-screens.md).
- **P5 + P6:** a future [Compliance Guard](../05-agents/compliance-guard.md) checks drafts for fund names and advice.
- **P7–P10:** see [data and privacy](../04-system-architecture/data-and-privacy.md) and [developer setup](../06-engineering/developer-setup.md).
