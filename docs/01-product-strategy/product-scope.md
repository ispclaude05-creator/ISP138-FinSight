# Product scope and requirements

**The MVP is Intake Agent + financial engine + safe-to-spend for individuals.** The original four-agent employer product is kept below for history and as the source of later features.

## Original concept: four agents for employers (not current)

| Component | Role | Current status |
|---|---|---|
| Intake Agent | Statement → snapshot | Carried into MVP |
| Scenario Agent | "What if" questions | PLANNED (later) |
| Explainer Agent | Plain-language explanations, English and Hindi | PLANNED (later) |
| Compliance Guard | Approve, reject or escalate drafts | PLANNED (later) |
| Employer dashboard | Anonymous usage totals | PLANNED (fallback route) |

The Roast Room scored this concept 3.2/10, mainly because it needs 400+ hours against about 224 available.

## MVP definition

A user uploads a synthetic bank statement PDF, confirms the snapshot the Intake Agent builds, and sees their safe-to-spend number from the engine.

### In the MVP

| ID | Requirement | Status | Acceptance criteria |
|---|---|---|---|
| FR-1 | Upload a bank statement PDF | UNKNOWN (reported built) | [AC-1](../09-testing-and-validation/validation-plan.md#acceptance-criteria) |
| FR-2 | Intake Agent extracts income, rent, EMIs and family transfers into a snapshot | UNKNOWN (reported built) | AC-2 |
| FR-3 | User reviews, edits and confirms the snapshot | UNKNOWN (reported built) | AC-3 |
| FR-4 | Engine computes safe-to-spend per [ADR-0001](../adr/ADR-0001-safe-to-spend-definition.md) | UNKNOWN (reported built, 38 tests) | AC-4 |
| FR-5 | Negative result shows the goal that slips and by how long | UNKNOWN | AC-5 |
| FR-6 | Emergency fund filled first; other goals in user rank | UNKNOWN | AC-6 |
| FR-7 | Raw statement deleted after confirmation | UNKNOWN | AC-7 |
| FR-8 | Refresh safe-to-spend every payday | PLANNED; **in or out of MVP is disputed**, see [open decisions](../08-decisions/open-decisions.md) | AC-8 |
| FR-9 | Simple visual interface | PLANNED | — |

### Not in the MVP

- "What if" scenarios (Scenario Agent)
- Explanations in Hindi (Explainer Agent)
- Compliance Guard and SEBI adviser escalation
- Mutual-fund CAS statements
- Account Aggregator data ([ADR-0003](../adr/ADR-0003-pdf-upload-before-account-aggregator.md))
- Employer dashboard
- Any money movement, at any stage

## Non-functional requirements

| ID | Requirement | Status |
|---|---|---|
| NFR-1 | Every number is produced by deterministic, tested code | Designed ([ADR-0002](../adr/ADR-0002-deterministic-engine-does-all-maths.md)) |
| NFR-2 | Engine correct in at least 8 of 10 synthetic cases (team target, 21 Dec 2026) | UNKNOWN |
| NFR-3 | No real financial data or secrets in the repository | Accepted |
| NFR-4 | Raw statements not kept after confirmation | Designed ([ADR-0008](../adr/ADR-0008-delete-raw-statements.md)); retention period UNKNOWN |
| NFR-5 | Performance, availability and supported devices | UNKNOWN; not yet specified |
| NFR-6 | Accessibility | UNKNOWN; see [design principles](../03-product-design/design-principles-and-accessibility.md) |

## Future possibilities

From the reflection docs, in no agreed order: payday reminders, "what if" questions (new job, loan, family support, pausing an SIP), Hindi answers, Compliance Guard with a fund-name blocklist and SEBI adviser escalation, CAS support, anonymised employer totals, Account Aggregator via a regulated partner. See [roadmap](../07-planning-and-execution/roadmap-and-phases.md).
