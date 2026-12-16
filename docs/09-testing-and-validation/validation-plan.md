# Validation plan

**Technical and business validation are tracked separately.** Nothing on this page has a recorded result yet.

## Technical validation

| Area | Check | Status |
|---|---|---|
| Engine correctness | ≥ 8 of 10 synthetic cases correct (due 21 Dec 2026) | Pending |
| Calculation edge cases | Negatives, zero income, no goals, paused SIPs | UNKNOWN |
| Agent behaviour | Real Claude model tests | Pending |
| Tool calling | Only allowed tools used | UNKNOWN |
| Input validation | Bad PDFs, missing fields | UNKNOWN |
| User confirmation | Nothing calculated before confirm | UNKNOWN |
| Security and privacy | Raw statement deleted; no secrets in repo | UNKNOWN |
| Regression | Paused-SIP bug test | UNKNOWN |

Test suites: [testing strategy](../06-engineering/testing-strategy.md).

## Business validation

| Question | Test | Result |
|---|---|---|
| User interest | Weekly visitors to deposit page | UNKNOWN (check 28 Dec 2026) |
| Willingness to pay | ₹899 refundable deposits | UNKNOWN |
| Repeat usage | Second-statement uploads | UNKNOWN |
| Problem severity | User interviews | Not planned yet |
| Acquisition, retention | — | Not planned yet |

Simulated advisor opinions are **not** business validation ([claims register](../02-market-research/customer-validation.md)).

## Stop rule

If fewer than **5 of the first 20 users** upload a second statement, switch to a **paid HR pilot**. "User" is not yet defined ([OD-9](../08-decisions/open-decisions.md)).

## Acceptance criteria

| ID | For | Criterion |
|---|---|---|
| AC-1 | FR-1 Upload | A synthetic PDF is accepted; a non-PDF shows a clear error |
| AC-2 | FR-2 Extract | Income, rent, EMIs and family transfers from a synthetic statement appear correctly in the snapshot |
| AC-3 | FR-3 Confirm | User can edit any line; nothing is calculated until confirm |
| AC-4 | FR-4 Calculate | Result matches the [ADR-0001](../adr/ADR-0001-safe-to-spend-definition.md) formula for every test case |
| AC-5 | FR-5 Negative | Negative result shows the real figure, the goal that slips and the delay |
| AC-6 | FR-6 Goals | Emergency fund (3 months of costs) is filled before ranked goals |
| AC-7 | FR-7 Deletion | Raw statement no longer stored after confirmation |
| AC-8 | FR-8 Refresh | A second statement produces a fresh number from the new snapshot |

Requirements: [product scope](../01-product-strategy/product-scope.md).

## User testing

No user testing has been done. Plan it with the [experiment report template](../templates/experiment-report.md).
