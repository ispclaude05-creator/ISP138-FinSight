# Data, integrations, security and privacy

**FinSight handles bank statements, which are highly sensitive. Version 1 takes PDFs only, deletes raw statements after confirmation, and uses synthetic data in development.** Storage, encryption and authentication are **UNKNOWN**.

## Data handled

| Data | Source | Kept? | Status |
|---|---|---|---|
| Raw statement PDF | User upload | Deleted after confirmation or within a retention period | [ADR-0008](../adr/ADR-0008-delete-raw-statements.md); period UNKNOWN |
| Draft snapshot | Intake Agent | Until confirmed or cancelled | UNKNOWN |
| Confirmed snapshot | User | Needed for payday refresh | UNKNOWN |
| Safe-to-spend result | Engine | UNKNOWN | UNKNOWN |
| Statement text sent to the LLM | Intake Agent | Depends on model provider terms | UNKNOWN; **review needed** |

## Integrations

| Integration | Status |
|---|---|
| Claude model (LLM provider) | Used by the Intake Agent; real-model testing pending |
| PDF parsing library | UNKNOWN |
| Account Aggregator | Not in v1 ([ADR-0003](../adr/ADR-0003-pdf-upload-before-account-aggregator.md)); later via regulated partner |
| Payments for ₹899 deposit | UNKNOWN |

## Security boundaries

- Employers never see individual data ([ADR-0007](../adr/ADR-0007-employer-sees-anonymous-totals-only.md)).
- The LLM never calculates and never moves money.
- Secrets live in environment variables, never in Git ([developer setup](../06-engineering/developer-setup.md)).

## To establish before real users

- [ ] Where snapshots are stored and how they are encrypted
- [ ] Authentication method
- [ ] Retention period for raw statements
- [ ] What statement data is sent to the LLM, and the provider's retention terms
- [ ] Applicable Indian data-protection obligations (DPDP Act); legal review **UNKNOWN**
- [ ] Privacy notice text ([operations](../10-operations/operations-and-privacy.md))
