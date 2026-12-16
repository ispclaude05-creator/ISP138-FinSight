# Technical constraints, error handling and limitations

## Constraints

| Constraint | Source |
|---|---|
| About 224 hours of team time; MVP budget 100–120 hours | Reflection docs |
| PDF only; no Account Aggregator in v1 | [ADR-0003](../adr/ADR-0003-pdf-upload-before-account-aggregator.md) |
| No LLM arithmetic | [ADR-0002](../adr/ADR-0002-deterministic-engine-does-all-maths.md) |
| Synthetic data only in development | Principle P9 |

## Error handling (to specify)

| Case | Expected behaviour | Status |
|---|---|---|
| Unreadable or password-protected PDF | Clear message, ask again | UNKNOWN |
| Agent cannot classify a transaction | Ask the user on the confirm screen | UNKNOWN |
| LLM call fails or times out | Retry or tell the user; never guess numbers | UNKNOWN |
| Snapshot missing a required field | Block calculation until filled | UNKNOWN |
| Negative safe-to-spend | Not an error; show it honestly | Specified |

## Known limitations

- Bank statement formats vary; supported banks are **UNKNOWN**.
- Agent tests reportedly use a scripted stand-in, so real model behaviour is untested.
- Logging, monitoring and scalability have not been designed.
