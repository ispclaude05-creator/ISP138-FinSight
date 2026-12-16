# ADR-0010: Build the small individual product first

> **Reconstructed record.** The original decision records are not in this repository. This ADR was rebuilt from the sources named below. When the originals are pushed, keep their numbers and wording, mark any difference in [open decisions](../08-decisions/open-decisions.md#od-2), and supersede this file rather than delete it.

**Status:** Accepted for scope; payer open

**Date:** Before 15 Dec 2026 (after Roast Room)

**Decision owners:** Shine Shah and Zeel Nahata (assumed; not recorded)

## Context
The four-agent employer product needs 400+ hours; about 224 are available.

## Problem
Choose what to build first.

## Options considered
1. A: four-agent HR product (3.2/10)
2. B: Intake + engine for individuals (7.4/10, chosen)
3. No-agent checklist (4.2/10)

## Decision
Build Intake Agent + engine + safe-to-spend first, aimed at individuals, refreshed every payday. Test ₹899/yr with a refundable-deposit page. If fewer than 5 of the first 20 users upload a second statement, switch to a paid HR pilot.

## Reasoning
Fits the time budget (100–120 h) and tests retention directly.

## Consequences
Scenario, Explainer and Guard move to later; employer route becomes the fallback.

## Trade-offs
Scores come from simulated advisors, not customers; the small product risks being a commodity.

## Dependencies
ADR-0003; open decision OD-1 (payer)

## Implementation status
IN PROGRESS

## Related documents
- Source: Reflection docs; Roast Room
- [Decision register](../08-decisions/decision-register.md)
- [System overview](../04-system-architecture/system-overview.md)

## Review conditions
Stop-rule result on 28 Dec 2026 or later.
