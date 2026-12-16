# ADR-0005: Education only; never rank investment products

> **Reconstructed record.** The original decision records are not in this repository. This ADR was rebuilt from the sources named below. When the originals are pushed, keep their numbers and wording, mark any difference in [open decisions](../08-decisions/open-decisions.md#od-2), and supersede this file rather than delete it.

**Status:** Accepted (per brief)

**Date:** UNKNOWN

**Decision owners:** Shine Shah and Zeel Nahata (assumed; not recorded)

## Context
Recommending or ranking products could be regulated investment advice in India.

## Problem
Set the boundary between education and advice.

## Options considered
1. Recommend products
2. Rank scenarios or products
3. Education only (chosen)

## Decision
FinSight never recommends or ranks specific investment products or scenarios, and does not present education as personalised regulated advice.

## Reasoning
Stays clear of SEBI investment-adviser rules.

## Consequences
Compliance Guard blocks fund names; Scenario results are not ranked.

## Trade-offs
Users may want a recommendation FinSight cannot give.

## Dependencies
Scenario Agent, Explainer, Compliance Guard

## Implementation status
Design rule; enforcement PLANNED

## Related documents
- Source: Brief (original ADR text not seen); reflection docs (fund-name blocklist)
- [Decision register](../08-decisions/decision-register.md)
- [System overview](../04-system-architecture/system-overview.md)

## Review conditions
Legal advice, or a SEBI-registered partner takes on advice.
