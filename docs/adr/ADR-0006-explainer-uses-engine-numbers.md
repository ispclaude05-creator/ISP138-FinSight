# ADR-0006: Explainer uses engine numbers only

> **Reconstructed record.** The original decision records are not in this repository. This ADR was rebuilt from the sources named below. When the originals are pushed, keep their numbers and wording, mark any difference in [open decisions](../08-decisions/open-decisions.md#od-2), and supersede this file rather than delete it.

**Status:** Accepted (per brief)

**Date:** UNKNOWN

**Decision owners:** Shine Shah and Zeel Nahata (assumed; not recorded)

## Context
An explaining LLM may restate or recompute numbers wrongly.

## Problem
Constrain the Explainer.

## Options considered
1. Explainer calculates
2. Explainer quotes engine output only (chosen)

## Decision
The Explainer only uses numbers produced by the engine.

## Reasoning
Follows from ADR-0002.

## Consequences
Every explanation needs engine output as input; tests compare numbers.

## Trade-offs
Some questions cannot be answered without an engine change.

## Dependencies
ADR-0002

## Implementation status
PLANNED

## Related documents
- Source: Brief (original ADR text not seen)
- [Decision register](../08-decisions/decision-register.md)
- [System overview](../04-system-architecture/system-overview.md)

## Review conditions
Never, without a new ADR.
