# Compliance Guard

**Status: PLANNED. Its role is decided; it is not implemented.**

| | |
|---|---|
| Purpose | Check agent drafts before the user sees them |
| Decisions | Approve, reject, or escalate. **Never rewrites** ([ADR-0009](../adr/ADR-0009-compliance-guard-never-rewrites.md)) |
| Checks | Fund names (blocklist); advice or product ranking ([ADR-0005](../adr/ADR-0005-education-only-no-product-ranking.md)) |
| Escalation | Risky cases go to a partner SEBI-registered adviser (no partner on record) |
| Deterministic part | Fund-name blocklist |
| Model part | Judging whether a draft reads as advice (TO BE DECIDED) |

To specify: the blocklist source, escalation workflow, and what "risky" means.
