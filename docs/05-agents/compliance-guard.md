# Compliance Guard

**Status: Implemented** in [`Agents/Intake+Scenario Agent/04 Compliance Guard/`](<../../Agents/Intake+Scenario Agent/04 Compliance Guard/README.md>): deterministic rules (number traceability, language, provider blocklist, advice phrases, product-question escalation) then a Claude judgement with structured output; fails closed. 5 tests; real-model testing pending.

| | |
|---|---|
| Purpose | Check agent drafts before the user sees them |
| Decisions | Approve, reject, or escalate. **Never rewrites** ([ADR-0009](../adr/ADR-0009-compliance-guard-never-rewrites.md)) |
| Checks | Fund names (blocklist); advice or product ranking ([ADR-0005](../adr/ADR-0005-education-only-no-product-ranking.md)) |
| Escalation | Product questions are referred to a SEBI-registered investment adviser via SEBI's public list (no partner on record) |
| Deterministic part | Fund-name blocklist |
| Model part | Judging whether a draft reads as advice: Claude, structured `{verdict, reasons}` output |

To specify: the blocklist source, escalation workflow, and what "risky" means.
