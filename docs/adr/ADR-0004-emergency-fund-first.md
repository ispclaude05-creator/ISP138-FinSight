# ADR-0004: Emergency fund is a fixed first goal

> **Reconstructed record.** The original decision records are not in this repository. This ADR was rebuilt from the sources named below. When the originals are pushed, keep their numbers and wording, mark any difference in [open decisions](../08-decisions/open-decisions.md#od-2), and supersede this file rather than delete it.

**Status:** Accepted

**Date:** Before 15 Dec 2026 (grilling)

**Decision owners:** Shine Shah and Zeel Nahata (assumed; not recorded)

## Context
Users rank their own goals, but a shock without savings derails everything.

## Problem
Decide whether the emergency fund is optional.

## Options considered
1. User picks it like any goal
2. Fixed first rule (chosen)

## Decision
The emergency fund (3 months of costs) is filled first. Other goals share the rest in the user's own ranking.

## Reasoning
Protects users from one shock wiping out the month.

## Consequences
Engine allocates in a fixed order.

## Trade-offs
Less user choice; "3 months of costs" needs a definition of costs.

## Dependencies
ADR-0001

## Implementation status
UNKNOWN

## Related documents
- Source: Reflection docs
- [Decision register](../08-decisions/decision-register.md)
- [System overview](../04-system-architecture/system-overview.md)

## Review conditions
Users with an existing fund, or research shows a different target.
