# Testing strategy and coverage

The repository contains no formal automated test suite. The website includes browser-side sample calculations and a few `console.assert` self-checks, but these are not a replacement for repeatable automated tests. Counts below are reported in the brief and must be confirmed when production code is added.

| Suite | Scope | Reported count | Verified in repository | Gaps |
|---|---|---:|---|---|
| Website self-checks | Browser-side assertions for sample classification, flags and masking | Not counted | Present in `FinSight-website/index.html` | No test runner or CI command |
| Website UI / accessibility | Static showcase and interactive sandbox | 0 formal tests | No | Browser, keyboard, responsive and accessibility testing |
| Financial engine | Safe-to-spend calculation | 38 | No | Paused SIPs (reported) |
| Intake pipeline | PDF → transactions → snapshot | 23 | No | Bank formats |
| Intake Agent | Scripted model stand-in | UNKNOWN | No | Real-model behaviour |
| Specification cases | End-to-end examples | 13 | No | — |
| Real Claude model | Live agent behaviour | 0 | No | Pending |
| Security and privacy | Deletion, secrets, data exposure | 0 | No | Add threat model and security tests |

## Required tests per area

- **Website:** test navigation, form validation, sign-in states, responsive layout and reduced-motion behaviour; verify Supabase redirects and error handling when configured.
- **Engine:** every term of the [definition](../adr/ADR-0001-safe-to-spend-definition.md); negative results; emergency fund first; ranked goals; zero and missing values; paused SIPs.
- **Intake:** each transaction type; unclear lines raised to the user; nothing calculated before confirmation.
- **Agents:** no arithmetic in model output; no fund names; tool calls limited to allowed tools.
- **Privacy:** raw statement deletion after confirmation; no real data in fixtures.

Team target: engine correct in 8 of 10 synthetic cases by 21 Dec 2026. See [validation plan](../09-testing-and-validation/validation-plan.md).
