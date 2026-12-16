# Scenario Agent

**Status: PLANNED. Not specified in detail, not implemented.**

| | |
|---|---|
| Purpose | Turn "what if" questions into engine inputs and return engine results |
| Examples | New job, a home loan, supporting family, pausing an SIP (reflection docs) |
| Can | Ask clarifying questions; build a changed snapshot for the engine |
| Cannot | Calculate, rank scenarios, recommend products ([ADR-0005](../adr/ADR-0005-education-only-no-product-ranking.md)) |
| Output | Engine results, passed to the [Explainer](explainer-agent.md) |
| Dependencies | Engine support for scenarios (UNKNOWN); Compliance Guard |

To specify: input format, which scenarios are supported, and how scenario results are compared without ranking them.
