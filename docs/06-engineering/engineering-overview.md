# Engineering overview

**The FinSight code is not in this repository, so its stack cannot be confirmed.** This page records what is known and the conventions to follow.

## Technology stack

| Layer | Choice | Status |
|---|---|---|
| Language | UNKNOWN | Fill in when code is pushed |
| LLM | Claude | Brief |
| PDF parsing | UNKNOWN | |
| Test framework | UNKNOWN | |
| UI | Not built | PLANNED |
| Hosting | UNKNOWN | |

## Repository structure (target)

```text
README.md
docs/            this documentation
docs/adr/        decision records
docs/prototypes/ clickable prototypes (to be pushed)
docs/templates/  document templates
src/             engine, intake pipeline, agents (to be pushed)
tests/           tests, synthetic data only (to be pushed)
```

## Git workflow

- `main` holds reviewed work.
- One branch per ticket; open a pull request that references the issue (`Closes #N`).
- Every pull request is reviewed before merge (the code-review step below).
- Never commit secrets or real statements.

## Coding standards

To be written once the language is confirmed. Fixed rules already: money maths only in the engine; engine functions are pure and tested; synthetic fixtures only.

See also: [development workflow](development-workflow.md) · [developer setup](developer-setup.md) · [testing strategy](testing-strategy.md)
