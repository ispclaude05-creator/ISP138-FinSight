# Risks and dependencies

| ID | Risk | Likelihood | Impact | Mitigation | Owner |
|---|---|---|---|---|---|
| R1 | Product seen as a commodity; users don't return | High (Roast Room) | High | Payday refresh; stop rule | UNKNOWN |
| R2 | Statement parsing errors break trust | Medium | High | Confirm screen; real-model tests | UNKNOWN |
| R3 | Work not in GitHub is lost | Medium | High | Push now | UNKNOWN |
| R4 | Output read as investment advice | Medium | High | ADR-0005; Compliance Guard later | UNKNOWN |
| R5 | Statement data sent to LLM without clear terms | Medium | High | Review provider terms; minimise data | UNKNOWN |
| R6 | Time: ~224 hours available | Medium | Medium | Small scope (100–120 h) | UNKNOWN |
| R7 | Paused SIPs mishandled | Reported | Medium | Fix + test | UNKNOWN |
| R8 | Simulated advisor views mistaken for evidence | Medium | Medium | Claims register | UNKNOWN |

## Dependencies

- Claude API access (Intake Agent).
- Regulated Account Aggregator partner (later).
- SEBI-registered adviser partner (later, Compliance Guard).
- Payment provider for the deposit page (UNKNOWN).
