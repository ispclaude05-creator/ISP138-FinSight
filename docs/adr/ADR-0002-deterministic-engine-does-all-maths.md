# ADR-0002: Deterministic engine does all financial maths

> **Reconstructed record.** The original decision records are not in this repository. This ADR was rebuilt from the sources named below. When the originals are pushed, keep their numbers and wording, mark any difference in [open decisions](../08-decisions/open-decisions.md#od-2), and supersede this file rather than delete it.

**Status:** Accepted

**Date:** UNKNOWN

**Decision owners:** Shine Shah and Zeel Nahata (assumed; not recorded)

## Context
LLMs can produce wrong arithmetic that looks right.

## Problem
Decide who produces numbers the user acts on.

## Options considered
1. LLM calculates
2. LLM calculates, code checks
3. Deterministic code calculates; LLM only gathers and explains (chosen)

## Decision
Every financial calculation is done by deterministic, tested code. AI agents never compute or alter numbers.

## Reasoning
Numbers are repeatable and testable; errors can be traced.

## Consequences
Agents need a tool or hand-off to the engine; Explainer quotes engine output only (ADR-0006).

## Trade-offs
Less flexible for free-form questions; every scenario must be supported by the engine.

## Dependencies
All agents

## Implementation status
UNKNOWN: engine reported built (38 tests)

## Related documents
- Source: Brief; reflection docs ("gets her number from the engine")
- [Decision register](../08-decisions/decision-register.md)
- [System overview](../04-system-architecture/system-overview.md)

## Review conditions
Never, without a new ADR.
