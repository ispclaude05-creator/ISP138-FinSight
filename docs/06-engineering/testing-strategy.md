# Testing strategy and coverage

**No tests are in this repository.** Counts below are reported in the brief and must be confirmed when the code is pushed.

| Suite | Scope | Reported count | Verified | Gaps |
|---|---|---|---|---|
| Financial engine | Safe-to-spend calculation | 38 | No | Paused SIPs (reported) |
| Intake pipeline | PDF → transactions → snapshot | 23 | No | Bank formats |
| Intake Agent | Agent behaviour with scripted model stand-in | UNKNOWN | No | Real-model behaviour |
| Specification cases | End-to-end examples | 13 | No | — |
| Real Claude model | Live agent behaviour | 0 | — | Pending |
| UI | — | 0 | — | UI not built |
| Security and privacy | Deletion, secrets, data exposure | 0 | — | Not planned yet |

## Required tests per area

- **Engine:** every term of the [definition](../adr/ADR-0001-safe-to-spend-definition.md); negative results; emergency fund first; ranked goals; zero and missing values; paused SIPs.
- **Intake:** each transaction type; unclear lines raised to the user; nothing calculated before confirmation.
- **Agents:** no arithmetic in model output; no fund names; tool calls limited to allowed tools.
- **Privacy:** raw statement deleted after confirmation; no real data in fixtures.

Team target: engine correct in 8 of 10 synthetic cases by 21 Dec 2026. See [validation plan](../09-testing-and-validation/validation-plan.md).
