# Known issues

| ID | Issue | Area | Source | Status | Test |
|---|---|---|---|---|---|
| KI-1 | Paused SIPs are ignored | Engine / intake | Code review (brief) | Open (unverified) | Add regression test |
| KI-2 | Agent tests use a scripted stand-in, not the real model | Testing | Brief | Open | Real-model run |
| KI-3 | Code, spec, ADRs and prototypes not in GitHub | Repository | This audit | Open | — |
| KI-4 | Reflection docs contain "fill in" placeholders and missing screenshots | Docs | Reflection docs | Open | — |
| KI-5 | The AI statement reader has not been run against the recorded Rohit case; the ₹2,000 salary misread is inferred from the numbers, not observed | Intake | [Audit 2026-12](analysis-audit-2026-12.md) | Open | Needs a real-model run |
| KI-6 | ADR-0004 says the emergency fund is 3 months of costs; the code uses 6 (`EMERGENCY_FUND_MONTHS`) | Engine / docs | Audit 2026-12 | Open: decision needed | — |
| KI-7 | Refunds are not netted against the spending they reverse | Intake | Audit 2026-12 | Open (shown as a note) | — |
| KI-8 | A card bill paid from the bank and the same card's statement can both be uploaded, double counting card spending | Intake | Audit 2026-12 | Open (one statement at a time today) | — |
| KI-9 | Cash withdrawals count as spending; cash expenses added by hand are counted again | Intake | Audit 2026-12 | Open (shown as a note) | — |

Other code-review findings are **UNKNOWN**; the brief says "issues such as" paused SIPs.
