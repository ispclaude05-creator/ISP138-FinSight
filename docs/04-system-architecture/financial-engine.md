# Financial engine

**The engine is deterministic code that turns a confirmed snapshot into safe-to-spend.** It is reported built with 38 tests, but the code is not in this repository. This page records the **specified** behaviour from the decision records.

## Calculation (as specified)

```text
safe_to_spend = money_available_until_next_payday
              − fixed_costs_due            (rent, EMIs)
              − family_transfers
              − goal_contributions         (emergency fund first, then user-ranked goals)
              − buffer_top_up
```

If `safe_to_spend < 0`, the engine returns the real (negative) figure plus the goal that slips and by how long ([ADR-0001](../adr/ADR-0001-safe-to-spend-definition.md)).

```mermaid
flowchart TD
    A[Confirmed snapshot] --> B[Money available until next payday]
    B --> C[Subtract fixed costs: rent, EMIs]
    C --> D[Subtract family transfers]
    D --> E["Allocate goals: emergency fund (3 months of costs) first"]
    E --> F[Then other goals in user's ranking]
    F --> G[Subtract buffer top-up]
    G --> H{Result below 0?}
    H -->|no| I[Return safe-to-spend]
    H -->|yes| J[Return negative figure + goal that slips + delay]
```

## Worked example (synthetic)

| Line | ₹ |
|---|---|
| Available until payday | 40,000 |
| Rent | −15,000 |
| EMI | −5,000 |
| Family transfer | −8,000 |
| Goal contributions | −6,000 |
| Buffer top-up | −2,000 |
| **Safe-to-spend** | **4,000** |

This is an illustration of the definition, not output from the real engine.

## Open questions in the specification

| Question | Status |
|---|---|
| Is "money available" today's balance, or income minus spending so far? | UNKNOWN |
| Is the buffer a fixed amount, a top-up, or a percentage? | UNKNOWN |
| How is "how long the goal slips" calculated? | UNKNOWN |
| Are goal contributions reduced before safe-to-spend goes negative? | UNKNOWN |
| How are paused SIPs treated? A code review reportedly found them ignored | UNKNOWN, see [known issues](../09-testing-and-validation/known-issues.md) |
| Rounding and currency precision (paise) | UNKNOWN |

## Tests

38 tests reported; none visible. See [testing strategy](../06-engineering/testing-strategy.md).
