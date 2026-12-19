# Intake Agent

**The Intake Agent turns an uploaded bank statement into a snapshot the user confirms.** The code is in [`Agents/Intake+Scenario Agent/01 Intake Agent/`](<../../Agents/Intake+Scenario Agent/01 Intake Agent/README.md>): two readers (Tesseract / PDF text, and Claude) whose readings are compared, keyword + Claude categorisation, balance checks, and a snapshot in the Scenario agent's profile format. 73 automated tests run against 30 synthetic statements with a scripted stand-in for Claude. The sections below are the original specification.

| | |
|---|---|
| Status | Implemented in this repository; tested with a scripted model stand-in |
| Model | `claude-opus-5-5` (see `intake/config.py`); real-model testing pending |
| Phase | MVP |

## Purpose and scope

- **Does:** read the statement, classify transactions (income, rent, EMI, family transfer, SIP/goal), draft a snapshot, ask the user about anything unclear.
- **Does not:** calculate safe-to-spend, give advice, name products, move money, keep the raw statement after confirmation.

## Inputs and outputs

| Input | Output |
|---|---|
| Bank statement PDF (synthetic in development) | Draft snapshot |
| User corrections on the confirm screen | Confirmed snapshot passed to the engine |

The snapshot's exact fields and schema are **UNKNOWN**.

## Workflow

```mermaid
sequenceDiagram
    actor U as User
    participant P as Intake pipeline (code)
    participant A as Intake Agent (LLM)
    participant E as Financial engine (code)
    U->>P: Upload PDF
    P->>P: Extract transactions
    P->>A: Transactions
    A->>A: Classify into snapshot fields
    A-->>U: Draft snapshot + questions on unclear lines
    U->>A: Corrections
    U->>P: Confirm
    P->>P: Delete raw statement
    P->>E: Confirmed snapshot
    E-->>U: Safe-to-spend
```

## Snapshot creation

```mermaid
flowchart LR
    T[Transactions] --> C{Classify}
    C --> I[Income]
    C --> R[Rent]
    C --> M[EMIs]
    C --> F[Family transfers]
    C --> G[SIPs / goals]
    C --> Q[Unclear → ask user]
    I & R & M & F & G & Q --> D[Draft snapshot]
    D --> V{User confirms?}
    V -->|edit| D
    V -->|yes| S[(Confirmed snapshot)]
```

## Model vs code responsibilities

| Model (LLM) | Deterministic code |
|---|---|
| Classify ambiguous transactions | Parse the PDF |
| Ask clarifying questions | Validate snapshot fields |
| Phrase messages to the user | Delete the raw statement |
| — | All arithmetic (engine) |

## Tools and permissions

Tool names and permissions are **UNKNOWN**. Required restrictions: no network access beyond the model, no money movement, no write access beyond the draft snapshot.

## Testing

| Suite | Count | Evidence |
|---|---|---|
| Intake pipeline | 23 (reported) | Not in repo |
| Agent tests with scripted model stand-in | UNKNOWN | Not in repo |
| Real Claude model tests | 0 | Pending |

## Known limitations and issues

- Paused SIPs reportedly ignored ([known issues](../09-testing-and-validation/known-issues.md)).
- Supported bank formats UNKNOWN.

## Future improvements

CAS statements; Account Aggregator data via a regulated partner ([ADR-0003](../adr/ADR-0003-pdf-upload-before-account-aggregator.md)).
