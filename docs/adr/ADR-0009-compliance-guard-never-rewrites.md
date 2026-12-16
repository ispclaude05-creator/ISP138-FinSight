# ADR-0009: Compliance Guard approves, rejects or escalates; never rewrites

> **Reconstructed record.** The original decision records are not in this repository. This ADR was rebuilt from the sources named below. When the originals are pushed, keep their numbers and wording, mark any difference in [open decisions](../08-decisions/open-decisions.md#od-2), and supersede this file rather than delete it.

**Status:** Accepted

**Date:** Before 15 Dec 2026 (grilling)

**Decision owners:** Shine Shah and Zeel Nahata (assumed; not recorded)

## Context
The deck had the Guard rewriting drafts, so the checker was also a writer.

## Problem
Keep a clean maker-checker split.

## Options considered
1. Guard rewrites drafts
2. Guard only approves, rejects or escalates (chosen)

## Decision
The Compliance Guard approves, rejects or escalates drafts. It never rewrites them.

## Reasoning
The checker is never the writer, so its checks stay independent.

## Consequences
Rejected drafts go back to the writing agent; risky cases go to a SEBI-registered adviser.

## Trade-offs
More round trips; needs an adviser partner for escalation.

## Dependencies
ADR-0005, Explainer

## Implementation status
PLANNED

## Related documents
- Source: Reflection docs
- [Decision register](../08-decisions/decision-register.md)
- [System overview](../04-system-architecture/system-overview.md)

## Review conditions
Escalation volume is too high to operate.
