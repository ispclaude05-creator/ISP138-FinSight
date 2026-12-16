# Roadmap and phases

Phases are planning categories. A phase is marked complete only with evidence.

```mermaid
flowchart LR
    P0[0 Discovery] --> P1[1 Definition] --> P2[2 Spec + prototype] --> P3[3 Engine] --> P4[4 Intake Agent] --> P5[5 UI] --> P6[6 Payday refresh] --> P7[7 Validation] --> P8[8 More agents] --> P9[9 Pilot / launch]
    P7 -->|stop rule triggers| HR[Paid HR pilot]
```

| Phase | Objective | Deliverables | Exit criteria | Status | Evidence |
|---|---|---|---|---|---|
| 0 Problem discovery | Understand the problem | Deck, persona | Problem stated | Done (deck) | Reflection docs; no user research |
| 1 Product definition | Choose scope and buyer | Roast Room, grilling | Scope and payer decided | Partly done: scope decided, payer open | [Open decisions](../08-decisions/open-decisions.md) |
| 2 Spec + prototype | Specify v1 | Glossary, ADRs, spec (13 cases), 3 prototypes | Spec accepted | Reported done; not in repo | Brief |
| 3 Financial engine | Correct safe-to-spend | Engine + tests | 8/10 synthetic cases correct | Reported built (38 tests); target due 21 Dec | Brief |
| 4 Intake Agent | Statement → snapshot | Pipeline, agent, tests | Real-model tests pass | IN PROGRESS | Brief, reflection docs |
| 5 UI | Usable v1 | Upload, confirm, result screens | Synthetic end-to-end run | PLANNED | Brief |
| 6 Payday refresh | Reason to return | Reminders, re-upload | Second upload works | PLANNED | Reflection docs |
| 7 Validation | Test demand | Deposit page, metrics | Stop-rule read on first 20 users | IN PROGRESS | Reflection docs |
| 8 More agents | Scenario, Explainer, Guard | Specs + code | UNKNOWN | PLANNED | Reflection docs |
| 9 Pilot and launch | Real users | UNKNOWN | UNKNOWN | PLANNED | — |

## Dated milestones

| Date | Milestone | Status |
|---|---|---|
| 16 Dec 2026 | ₹899 refundable-deposit page live | UNKNOWN |
| 21 Dec 2026 | Engine correct in 8 of 10 synthetic cases | Pending |
| 28 Dec 2026 | Review weekly visitors and second-statement uploads | Pending |

Owners are not on record (**UNKNOWN**). The `Shze2026` repository has generic milestones (Project Setup through Release v1.0, due 24 Dec 2026) that are not FinSight-specific.
