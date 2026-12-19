# Scenario Agent

**Status: PROTOTYPE in [`Agents/Intake+Scenario Agent/02 Scenario Agent/`](<../../Agents/Intake+Scenario Agent/02 Scenario Agent/>).** Engine and loader tested on the 50-case Intake test set; the Claude layer is tested only with a fake client and has not yet been run against the live API.

| | |
|---|---|
| Purpose | Turn "what if" questions into engine inputs and return engine results |
| Examples | New job, a home loan, supporting family, pausing an SIP (reflection docs) |
| Can | Ask clarifying questions; build a changed snapshot for the engine |
| Cannot | Calculate, rank scenarios, recommend products ([ADR-0005](../adr/ADR-0005-education-only-no-product-ranking.md)) |
| Output | Engine results, passed to the [Explainer](explainer-agent.md) |
| Dependencies | Engine support for scenarios (UNKNOWN); Compliance Guard |

Input format: [`profile_schema.md`](<../../Agents/Intake+Scenario Agent/02 Scenario Agent/docs/profile_schema.md>). Supported scenarios: family_increase, home_loan, job_switch, restart_sip, pause_sip_for_ef, safe_to_spend. Results are shown as baseline vs one scenario, never ranked.
