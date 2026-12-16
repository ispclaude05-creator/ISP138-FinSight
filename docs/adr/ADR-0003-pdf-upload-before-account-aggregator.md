# ADR-0003: PDF upload before Account Aggregator

> **Reconstructed record.** The original decision records are not in this repository. This ADR was rebuilt from the sources named below. When the originals are pushed, keep their numbers and wording, mark any difference in [open decisions](../08-decisions/open-decisions.md#od-2), and supersede this file rather than delete it.

**Status:** Accepted

**Date:** Before 15 Dec 2026 (grilling)

**Decision owners:** Shine Shah and Zeel Nahata (assumed; not recorded)

## Context
FinSight needs the user's transactions.

## Problem
Choose the data source for version 1.

## Options considered
1. Account Aggregator (AA)
2. PDF statement upload (chosen)
3. Manual entry

## Decision
Version 1 reads uploaded PDF statements only. AA data comes later through a regulated partner.

## Reasoning
AA needs a regulated partner; FinSight is not a regulated user.

## Consequences
Need a PDF parser and an intake agent; users must download statements.

## Trade-offs
More friction; parsing errors; varied bank formats.

## Dependencies
Intake Agent; data deletion (ADR-0008)

## Implementation status
UNKNOWN: intake reported built (23 tests)

## Related documents
- Source: Reflection docs; brief ("for the pilot")
- [Decision register](../08-decisions/decision-register.md)
- [System overview](../04-system-architecture/system-overview.md)

## Review conditions
A regulated AA partner is signed, or upload friction blocks adoption.
