# Decision register

Every significant decision, in one table. Detail lives in each ADR. Source column says where the decision is recorded; "brief" means the original record was not seen.

| ID | Decision | Area | Status | Date | Source |
|---|---|---|---|---|---|
| [ADR-0001](../adr/ADR-0001-safe-to-spend-definition.md) | Safe-to-spend definition | Product | Accepted | Before 15 Dec 2026 | Reflection docs |
| [ADR-0002](../adr/ADR-0002-deterministic-engine-does-all-maths.md) | Deterministic engine does all maths | Architecture | Accepted | UNKNOWN | Brief, reflection docs |
| [ADR-0003](../adr/ADR-0003-pdf-upload-before-account-aggregator.md) | PDF upload before Account Aggregator | Data | Accepted | Before 15 Dec 2026 | Reflection docs |
| [ADR-0004](../adr/ADR-0004-emergency-fund-first.md) | Emergency fund first | Product | Accepted | Before 15 Dec 2026 | Reflection docs |
| [ADR-0005](../adr/ADR-0005-education-only-no-product-ranking.md) | Education only; no product ranking | Compliance | Accepted (per brief) | UNKNOWN | Brief |
| [ADR-0006](../adr/ADR-0006-explainer-uses-engine-numbers.md) | Explainer uses engine numbers | Architecture | Accepted (per brief) | UNKNOWN | Brief |
| [ADR-0007](../adr/ADR-0007-employer-sees-anonymous-totals-only.md) | Employers see anonymous totals only | Privacy | Accepted (per brief) | UNKNOWN | Brief |
| [ADR-0008](../adr/ADR-0008-delete-raw-statements.md) | Delete raw statements | Privacy | Accepted (per brief) | UNKNOWN | Brief |
| [ADR-0009](../adr/ADR-0009-compliance-guard-never-rewrites.md) | Guard never rewrites | Architecture | Accepted | Before 15 Dec 2026 | Reflection docs |
| [ADR-0010](../adr/ADR-0010-build-small-individual-product-first.md) | Build the small individual product first | Strategy | Accepted for scope | Before 15 Dec 2026 | Reflection docs |
| [ADR-0011](../adr/ADR-0011-verified-financial-knowledge-base.md) | Verified financial knowledge base in the repository | Architecture | Proposed | 23 Dec 2026 | Team request |
| — | Never move money for users | Product | Accepted (per brief); no ADR | UNKNOWN | Brief |
| — | Synthetic data only in development | Engineering | Accepted; no ADR | UNKNOWN | Brief, reflection docs |
| OD-1 | Who pays first | Business | **Open** | — | [Open decisions](open-decisions.md#od-1) |

## Decision log

Newest first. Add one line whenever a decision is made or changed.

| Date | Change |
|---|---|
| 23 Dec 2026 | ADR-0011 proposed: verified knowledge base (phases 1-2 built) |
| 16 Dec 2026 | Register created; ADR-0001 to ADR-0010 reconstructed from secondary sources |
| Before 15 Dec 2026 | Roast Room → ADR-0010 |
| Before 15 Dec 2026 | Grilling → ADR-0001, 0003, 0004, 0009 |
