# System overview

**Version 1 is a pipeline: PDF → Intake Agent → user-confirmed snapshot → deterministic engine → safe-to-spend.** The code is not in this repository, so the language, framework, storage and hosting are all **UNKNOWN**. Components are labelled with what is known.

## 1. Overall architecture (version 1)

```mermaid
flowchart LR
    User((User)) -->|uploads PDF| UI["UI<br/>PLANNED"]
    UI --> Intake["Intake pipeline + Intake Agent<br/>reported built, unverified"]
    Intake -->|LLM calls| LLM["Claude model<br/>real-model testing pending"]
    Intake -->|draft snapshot| UI
    UI -->|confirmed snapshot| Engine["Financial engine<br/>reported built, unverified"]
    Engine -->|safe-to-spend| UI
    Intake -.->|delete after confirm| Raw[("Raw statement<br/>retention UNKNOWN")]
```

| Component | Responsibility | Never does | Status |
|---|---|---|---|
| UI | Upload, show snapshot, collect confirmation, show result | Calculations | PLANNED |
| Intake pipeline | Read PDF, extract transactions | Calculations | UNKNOWN (23 tests reported) |
| Intake Agent | Turn transactions into a snapshot; talk to the user | Calculations, advice | UNKNOWN (first version reported) |
| Financial engine | Every calculation | Talk to users, call an LLM | UNKNOWN (38 tests reported) |
| Storage | Hold snapshots; delete raw statements | Keep raw statements past retention | UNKNOWN |

## 2. User interaction flow

See [user flows and screens](../03-product-design/user-flows-and-screens.md).

## 3. Future multi-agent architecture (PLANNED)

```mermaid
flowchart LR
    User((User)) --> Intake[Intake Agent]
    Intake --> Snap[(Confirmed snapshot)]
    User -->|what if?| Scenario[Scenario Agent]
    Scenario -->|scenario inputs| Engine[Financial engine]
    Snap --> Engine
    Engine -->|numbers only| Explainer[Explainer Agent]
    Explainer -->|draft| Guard{Compliance Guard}
    Guard -->|approve| User
    Guard -->|reject| Explainer
    Guard -->|escalate| Adviser[SEBI-registered adviser]
    Engine -.->|anonymous totals only| Employer[Employer dashboard]
```

Rules this enforces: the engine is the only source of numbers ([ADR-0002](../adr/ADR-0002-deterministic-engine-does-all-maths.md), [ADR-0006](../adr/ADR-0006-explainer-uses-engine-numbers.md)); the Guard never rewrites ([ADR-0009](../adr/ADR-0009-compliance-guard-never-rewrites.md)); employers see totals only ([ADR-0007](../adr/ADR-0007-employer-sees-anonymous-totals-only.md)).

## Not yet known

Authentication, hosting, logging and observability, scalability, and how the UI and agent communicate. See [technical constraints](technical-constraints.md).
