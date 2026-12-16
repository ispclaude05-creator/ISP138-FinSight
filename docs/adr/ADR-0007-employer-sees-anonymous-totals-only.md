# ADR-0007: Employers see anonymous usage totals only

> **Reconstructed record.** The original decision records are not in this repository. This ADR was rebuilt from the sources named below. When the originals are pushed, keep their numbers and wording, mark any difference in [open decisions](../08-decisions/open-decisions.md#od-2), and supersede this file rather than delete it.

**Status:** Accepted (per brief), applies to the employer model

**Date:** UNKNOWN

**Decision owners:** Shine Shah and Zeel Nahata (assumed; not recorded)

## Context
In the employer-facing model, HR would pay and want reporting.

## Problem
Decide what employers may see.

## Options considered
1. Individual data
2. Aggregated financial data
3. Anonymous usage totals only (chosen)

## Decision
Employers see only anonymous usage totals, never individual financial information.

## Reasoning
Employees must trust FinSight with sensitive data.

## Consequences
Employer dashboard limited to usage counts.

## Trade-offs
Less reporting value for HR.

## Dependencies
Employer pilot (fallback route)

## Implementation status
PLANNED: no employer features built

## Related documents
- Source: Brief; reflection docs ("anonymised usage totals")
- [Decision register](../08-decisions/decision-register.md)
- [System overview](../04-system-architecture/system-overview.md)

## Review conditions
Employer model reactivated by the stop rule.
