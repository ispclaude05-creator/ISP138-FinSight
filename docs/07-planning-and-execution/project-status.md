# Project status

**As of 16 Dec 2026, the project is between Phase 4 (Intake Agent) and Phase 5 (UI), with business validation (Phase 7) running alongside.** The immediate blocker is that the code, specification and decision records are not in GitHub, so nothing below marked "reported" can be verified.

## Dashboard

| Component | Status | Evidence | Remaining work |
|---|---|---|---|
| Financial engine | UNKNOWN (reported IMPLEMENTED) | Brief: 38 tests. Not in repo | Push code; fix paused-SIP issue; reach 8/10 target |
| Intake pipeline | UNKNOWN (reported IMPLEMENTED) | Brief: 23 tests. Not in repo | Push code; confirm bank formats |
| Intake AI agent | IN PROGRESS | Brief + reflection docs: first version | Real-model tests; push code |
| Prototype | UNKNOWN (3 iterations reported) | Brief. Not in repo | Push to `docs/prototypes/` |
| User interface | PLANNED | Brief: "remains to be built" | Build upload → confirm → result |
| Scenario Agent | PLANNED | Reflection docs | Specify |
| Explainer Agent | PLANNED | Reflection docs | Specify |
| Compliance Guard | PLANNED (role decided) | Reflection docs | Specify blocklist and escalation |
| Real-model testing | PLANNED | Brief: pending | Run agent tests on Claude |
| Customer validation | IN PROGRESS (outcome UNKNOWN) | Plan: deposit page 16 Dec, review 28 Dec | Record results |
| GitHub documentation | IN PROGRESS | This docs set | Replace reconstructed records with originals |

## Immediate priorities

1. Push the code, glossary, specification, ADRs and prototypes to this repository.
2. Reconcile the reconstructed ADRs here with the originals ([open decisions](../08-decisions/open-decisions.md)).
3. Record whether the deposit page went live on 16 Dec.
4. Fix the paused-SIP issue and run the 8-of-10 engine check (due 21 Dec).
5. Run agent tests against the real Claude model.
6. Build the simple UI.
7. Review visitors and second-statement uploads on 28 Dec.

## Blocked

| Item | Blocked by |
|---|---|
| Verifying every implementation claim | Code not in GitHub |
| Final pricing decision | Deposit-page results |
