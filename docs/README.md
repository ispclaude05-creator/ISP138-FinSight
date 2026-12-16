# FinSight documentation

**The single source of truth for FinSight**: what we are building, why, how it works, what is decided and what comes next.

> **Audit summary (16 Dec 2026).** This repository contains only the README and these docs. The code, tests, original glossary, specification, decision records and prototypes have **not been pushed yet**. These docs are built from two team reflection documents (15 Dec 2026) and the project brief. Anything not provable from those is marked with a status label. Start with [project status](07-planning-and-execution/project-status.md) and [open decisions](08-decisions/open-decisions.md).

## Status labels

| Label | Meaning |
|---|---|
| `UNKNOWN` | Information not available |
| `TO BE VALIDATED` | An assumption needing evidence |
| `PLANNED` | Intended, not implemented |
| `IN PROGRESS` | Being developed |
| `IMPLEMENTED` | Present in this repository's code |
| `TESTED` | Verified by tests in this repository |
| `DEPRECATED` | No longer the direction |

"Reported" means the brief says so but this repository cannot confirm it.

## Index

| Section | Documents |
|---|---|
| 00 Project overview | [Overview](00-project-overview/project-overview.md) · [Problem](00-project-overview/problem-statement.md) · [Principles](00-project-overview/product-principles.md) · [History](00-project-overview/project-history.md) · [Glossary](00-project-overview/glossary.md) |
| 01 Product strategy | [Strategy](01-product-strategy/product-strategy.md) · [Scope and requirements](01-product-strategy/product-scope.md) · [User journeys](01-product-strategy/user-journeys.md) · [Success metrics](01-product-strategy/success-metrics.md) |
| 02 Market research | [Audience and personas](02-market-research/target-audience-and-personas.md) · [Competitors](02-market-research/competitor-analysis.md) · [Business model and pricing](02-market-research/business-model-and-pricing.md) · [Claims register](02-market-research/customer-validation.md) · [Research log](02-market-research/research-log.md) |
| 03 Product design | [Principles and accessibility](03-product-design/design-principles-and-accessibility.md) · [Flows and screens](03-product-design/user-flows-and-screens.md) · [Prototype history](03-product-design/prototype-history.md) |
| 04 System architecture | [System overview](04-system-architecture/system-overview.md) · [Financial engine](04-system-architecture/financial-engine.md) · [Data and privacy](04-system-architecture/data-and-privacy.md) · [Constraints and errors](04-system-architecture/technical-constraints.md) |
| 05 Agents | [Overview](05-agents/agent-overview.md) · [Intake](05-agents/intake-agent.md) · [Scenario](05-agents/scenario-agent.md) · [Explainer](05-agents/explainer-agent.md) · [Compliance Guard](05-agents/compliance-guard.md) |
| 06 Engineering | [Overview](06-engineering/engineering-overview.md) · [Workflow (SDD)](06-engineering/development-workflow.md) · [Setup](06-engineering/developer-setup.md) · [Testing](06-engineering/testing-strategy.md) |
| 07 Planning | [Status dashboard](07-planning-and-execution/project-status.md) · [Roadmap and phases](07-planning-and-execution/roadmap-and-phases.md) · [Risks](07-planning-and-execution/risks-and-dependencies.md) · [Backlog](07-planning-and-execution/task-backlog.md) |
| 08 Decisions | [Register and log](08-decisions/decision-register.md) · [Open decisions and contradictions](08-decisions/open-decisions.md) · [ADRs](adr/README.md) |
| 09 Validation | [Validation plan and acceptance criteria](09-testing-and-validation/validation-plan.md) · [Known issues](09-testing-and-validation/known-issues.md) |
| 10 Operations | [Operations and privacy](10-operations/operations-and-privacy.md) |
| Templates | [ADR](templates/adr-template.md) · [Feature spec](templates/feature-spec.md) · [Ticket](templates/engineering-ticket.md) · [Milestone](templates/milestone-report.md) · [Research](templates/research-record.md) · [Experiment](templates/experiment-report.md) · [Meeting](templates/meeting-notes.md) · [Release](templates/release-notes.md) |

## Why this structure

Numbered folders follow the life of the project: why (00–02), what it looks like (03), how it works (04–06), when (07), what was decided (08, adr), whether it works (09) and how it runs (10). The proposed structure was merged where sources were thin, so no file is empty.

## Keeping the docs current

1. Every significant product or technical decision gets an entry in the [register](08-decisions/decision-register.md).
2. Every accepted architecture decision gets an ADR.
3. Every new feature gets requirements and acceptance criteria ([template](templates/feature-spec.md)).
4. Every milestone has an owner, status and completion criteria.
5. Architecture changes update section 04 in the same pull request.
6. Every new test suite is added to [testing strategy](06-engineering/testing-strategy.md).
7. Superseded decisions stay, marked Superseded.
8. Assumptions in the [claims register](02-market-research/customer-validation.md) are revisited when evidence arrives.
9. [Project status](07-planning-and-execution/project-status.md) is updated as work progresses.

## Progress checklist

- [x] Audit, structure, all sections drafted from available sources
- [ ] Replace reconstructed glossary and ADRs with the originals
- [ ] Verify every "reported" status against pushed code and tests
- [ ] Add prototypes and screenshots
- [ ] Fill owners and dates
