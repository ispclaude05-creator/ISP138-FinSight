# Agent overview

**Only the Intake Agent is in version 1.** The other three are specified in outline and planned for later.

| Agent | Job | Status | Doc |
|---|---|---|---|
| Intake Agent | Statement → snapshot the user confirms | UNKNOWN (first version reported built; scripted-model tests only) | [intake-agent.md](intake-agent.md) |
| Scenario Agent | Frame "what if" questions for the engine | PROTOTYPE | [scenario-agent.md](scenario-agent.md) |
| Explainer Agent | Explain engine results in English and Hindi | PLANNED | [explainer-agent.md](explainer-agent.md) |
| Compliance Guard | Approve, reject or escalate drafts | PLANNED | [compliance-guard.md](compliance-guard.md) |

## Rules every agent follows

1. No agent calculates money; the [engine](../04-system-architecture/financial-engine.md) does ([ADR-0002](../adr/ADR-0002-deterministic-engine-does-all-maths.md)).
2. No agent names or ranks investment products ([ADR-0005](../adr/ADR-0005-education-only-no-product-ranking.md)).
3. No agent moves money.
4. The writer is never the checker ([ADR-0009](../adr/ADR-0009-compliance-guard-never-rewrites.md)).

Architecture: [system overview](../04-system-architecture/system-overview.md).
