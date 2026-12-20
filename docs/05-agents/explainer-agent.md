# Explainer Agent

**Status: Implemented** in [`Agents/Intake+Scenario Agent/03 Explainer Agent/`](<../../Agents/Intake+Scenario Agent/03 Explainer Agent/README.md>). Every draft goes through the Compliance Guard (one rewrite on rejection, then fixed wording). 7 tests with a scripted model stand-in; real-model testing pending.

| | |
|---|---|
| Purpose | Explain engine results in plain English and Hindi |
| Can | Quote and describe engine numbers |
| Cannot | Compute or change any number ([ADR-0006](../adr/ADR-0006-explainer-uses-engine-numbers.md)); name products |
| Output | A draft, checked by the [Compliance Guard](compliance-guard.md) before the user sees it |
| Testing needed | Every number in an explanation matches an engine output |
