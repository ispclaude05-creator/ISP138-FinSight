# ADR-0008: Delete raw statements after confirmation

> **Reconstructed record.** The original decision records are not in this repository. This ADR was rebuilt from the sources named below. When the originals are pushed, keep their numbers and wording, mark any difference in [open decisions](../08-decisions/open-decisions.md#od-2), and supersede this file rather than delete it.

**Status:** Accepted (per brief); retention period UNKNOWN

**Date:** UNKNOWN

**Decision owners:** Shine Shah and Zeel Nahata (assumed; not recorded)

## Context
Raw bank statements are highly sensitive.

## Problem
Decide how long raw statements are kept.

## Options considered
1. Keep indefinitely
2. Delete after confirmation or within a set period (chosen)

## Decision
Raw statements are deleted after the user confirms the snapshot, or within the defined retention period.

## Reasoning
Limits exposure if the system is breached.

## Consequences
Payday refresh must rely on confirmed snapshots, not old statements.

## Trade-offs
Cannot re-parse an old statement to fix an extraction bug.

## Dependencies
ADR-0003; data and privacy

## Implementation status
UNKNOWN

## Related documents
- Source: Brief (original ADR text not seen)
- [Decision register](../08-decisions/decision-register.md)
- [System overview](../04-system-architecture/system-overview.md)

## Review conditions
The retention period is defined, or legal review requires changes.
