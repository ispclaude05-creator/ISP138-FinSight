# ADR-0001: Define safe-to-spend

> **Reconstructed record.** The original decision records are not in this repository. This ADR was rebuilt from the sources named below. When the originals are pushed, keep their numbers and wording, mark any difference in [open decisions](../08-decisions/open-decisions.md#od-2), and supersede this file rather than delete it.

**Status:** Accepted

**Date:** Before 15 Dec 2026 (grilling)

**Decision owners:** Shine Shah and Zeel Nahata (assumed; not recorded)

## Context
The deck's headline number appeared on four slides but was never defined.

## Problem
Agree one definition the engine, UI and agents all use.

## Options considered
1. Leave it undefined (status quo)
2. Monthly budget remaining
3. Money left until next payday after obligations, goals and buffer (chosen)

## Decision
Safe-to-spend is the money left from today until the next payday, once fixed costs (rent, EMIs), family transfers, goal contributions and a buffer top-up are covered. If negative, show the real figure and name the goal that slips and by how long.

## Reasoning
Ties the number to the payday cycle the user lives in, counts family transfers, and keeps bad news honest.

## Consequences
The engine has one formula to implement and test; the UI must handle negatives.

## Trade-offs
Exact inputs (balance vs income), buffer size and slip calculation are not defined ([open decisions](../08-decisions/open-decisions.md)).

## Dependencies
ADR-0002, ADR-0004

## Implementation status
UNKNOWN: engine reported built, not verifiable

## Related documents
- Source: Reflection docs (15 Dec 2026)
- [Decision register](../08-decisions/decision-register.md)
- [System overview](../04-system-architecture/system-overview.md)

## Review conditions
Users misread the number, or testing shows a better window than payday-to-payday.
