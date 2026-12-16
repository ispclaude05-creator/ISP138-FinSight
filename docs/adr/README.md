# Architecture Decision Records

One file per significant decision, in the format of the [ADR template](../templates/adr-template.md).

| ADR | Decision | Status |
|---|---|---|
| [ADR-0001](ADR-0001-safe-to-spend-definition.md) | Define safe-to-spend | Accepted |
| [ADR-0002](ADR-0002-deterministic-engine-does-all-maths.md) | Deterministic engine does all financial maths | Accepted |
| [ADR-0003](ADR-0003-pdf-upload-before-account-aggregator.md) | PDF upload before Account Aggregator | Accepted |
| [ADR-0004](ADR-0004-emergency-fund-first.md) | Emergency fund is a fixed first goal | Accepted |
| [ADR-0005](ADR-0005-education-only-no-product-ranking.md) | Education only; never rank investment products | Accepted (per brief) |
| [ADR-0006](ADR-0006-explainer-uses-engine-numbers.md) | Explainer uses engine numbers only | Accepted (per brief) |
| [ADR-0007](ADR-0007-employer-sees-anonymous-totals-only.md) | Employers see anonymous usage totals only | Accepted (per brief), applies to the employer model |
| [ADR-0008](ADR-0008-delete-raw-statements.md) | Delete raw statements after confirmation | Accepted (per brief); retention period UNKNOWN |
| [ADR-0009](ADR-0009-compliance-guard-never-rewrites.md) | Compliance Guard approves, rejects or escalates; never rewrites | Accepted |
| [ADR-0010](ADR-0010-build-small-individual-product-first.md) | Build the small individual product first | Accepted for scope; payer open |

## Important: these are reconstructed

The brief says six original decision records exist. They are not in this repository. ADR-0001 to ADR-0010 were rebuilt from the reflection docs and the brief. When the originals are pushed:

1. Keep the original numbers and wording.
2. Map each reconstructed ADR to its original, or mark it new.
3. Set reconstructed duplicates to **Superseded by ADR-XXXX**; do not delete them.

## Rules

- A new decision gets the next number.
- A changed decision gets a new ADR; the old one becomes **Superseded** and links to it.
- Suggestions are **Proposed** until the team accepts them.
- Update the [decision register](../08-decisions/decision-register.md) in the same change.
