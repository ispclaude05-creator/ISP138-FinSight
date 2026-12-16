# Operations and privacy

**FinSight has no live users or production system yet. This page lists what must exist before the first real statement is uploaded.**

## Operating principles

- Never move money. Never name or rank products.
- Treat every statement as confidential; delete raw statements after confirmation.
- Employers never see individual data.

## Before real users (checklist)

- [ ] Privacy notice: what is collected, why, how long it is kept, who sees it
- [ ] Consent screen before upload
- [ ] Retention period set ([OD-7](../08-decisions/open-decisions.md))
- [ ] LLM provider data terms reviewed
- [ ] Legal review of DPDP Act obligations and the education-vs-advice boundary
- [ ] Refund process for the ₹899 deposit

## Incident handling (to define)

| Incident | First action | Owner |
|---|---|---|
| Real statement found in repo or logs | Remove, rotate any keys, notify user | UNKNOWN |
| Wrong safe-to-spend shown | Pause results, fix, add regression test | UNKNOWN |
| API key exposed | Revoke and rotate immediately | UNKNOWN |

## Maintenance

Update the [project status](../07-planning-and-execution/project-status.md) at least weekly while building.
