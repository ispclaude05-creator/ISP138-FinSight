# Glossary

> **The project's own glossary is not in this repository.** The brief says it has about 33 terms; one reflection doc calls it `GLOSSARY.md`. The terms below come from the reflection docs and the brief. When the original is pushed, it replaces this file and any difference is recorded in [open decisions](../08-decisions/open-decisions.md).

| Term | Meaning | Source |
|---|---|---|
| <a id="safe-to-spend"></a>Safe-to-spend | Money left from today until the next payday, once fixed costs, family transfers, goal contributions and a buffer top-up are covered. Can be negative. | Reflection docs; [ADR-0001](../adr/ADR-0001-safe-to-spend-definition.md) |
| Snapshot | The structured summary of a user's finances (income, rent, EMIs, family transfers and so on) built by the Intake Agent and confirmed by the user | Reflection docs |
| Payday | The date salary arrives; the end of the safe-to-spend window | Reflection docs |
| Fixed costs | Rent and EMIs | Reflection docs |
| EMI | Equated monthly instalment, a fixed loan repayment | Common usage |
| Family transfer | Money the user sends home each month | Reflection docs |
| Goal | Something the user saves for. The emergency fund comes first; others are ranked by the user | Reflection docs; [ADR-0004](../adr/ADR-0004-emergency-fund-first.md) |
| Emergency fund | Savings equal to 3 months of costs; always the first goal | Reflection docs |
| Buffer / buffer top-up | A safety margin set aside before safe-to-spend. Whether "buffer" means the whole buffer or a monthly top-up is unclear | Reflection docs; see [open decisions](../08-decisions/open-decisions.md) |
| SIP | Systematic investment plan: a fixed monthly mutual-fund investment | Common usage |
| CAS | Consolidated account statement for mutual funds | Reflection docs (future feature) |
| Account Aggregator (AA) | India's RBI-regulated framework for sharing financial data with consent | Reflection docs; [ADR-0003](../adr/ADR-0003-pdf-upload-before-account-aggregator.md) |
| SEBI-registered adviser | A person licensed by SEBI to give investment advice | Reflection docs |
| Intake Agent | AI agent that turns a statement into a snapshot | Reflection docs |
| Scenario Agent | Planned agent for "what if" questions | Brief, reflection docs |
| Explainer Agent | Planned agent that explains engine outputs in plain English and Hindi | Brief, reflection docs |
| Compliance Guard | Planned checker that approves, rejects or escalates drafts and never rewrites them | Reflection docs |
| Maker-checker | Rule that the one who writes is never the one who checks | Reflection docs |
| Financial engine | Deterministic code that does every calculation | Brief |
| Roast Room | Review by a council of simulated AI advisor personas | Reflection docs |
| Stop rule | If fewer than 5 of the first 20 users upload a second statement, switch to a paid HR pilot | Reflection docs |
| Spec-Driven Development | Writing the specification before the code; see [development workflow](../06-engineering/development-workflow.md) | Reflection docs |
| Grilling | The first SDD step: questioning the plan until each decision is settled | Reflection docs |
| Synthetic data | Made-up financial data used for development and tests | Brief |
