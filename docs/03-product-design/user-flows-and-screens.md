# User flows and screens

**Version 1 has three screens: upload, confirm snapshot, safe-to-spend.** These come from the reflection docs, whose screenshots were placeholders. The real prototypes are not in this repository.

```mermaid
flowchart TD
    S([Open FinSight]) --> U[Screen 1: Upload statement PDF]
    U -->|file accepted| P[Intake Agent reads statement]
    U -->|wrong file type or unreadable| UE[Error: explain and ask again]
    UE --> U
    P --> C[Screen 2: Confirm snapshot]
    C -->|user edits a line| C
    C -->|user confirms| E[Engine calculates]
    C -->|user cancels| X([Discard statement])
    E --> R[Screen 3: Safe-to-spend]
    R -->|negative| N[Show real figure + goal that slips + how long]
    R -.->|PLANNED: next payday| U
```

## Screen 1: upload

| | |
|---|---|
| Input | One bank statement PDF (synthetic in development) |
| Output | Snapshot draft |
| Errors | Not a PDF; password-protected PDF; no transactions found; bank format not recognised (all **UNKNOWN** whether handled) |

## Screen 2: confirm snapshot

| | |
|---|---|
| Shows | Income, rent, EMIs, family transfers, and goals/SIPs (field list **UNKNOWN**) |
| Actions | Edit a line, confirm, cancel |
| Rule | Nothing is calculated until the user confirms |

## Screen 3: safe-to-spend

| | |
|---|---|
| Shows | Safe-to-spend until next payday |
| Negative | Real figure, the goal that slips and by how long |
| Must not show | Fund names, product rankings, advice |

## Empty states

UNKNOWN: for example, no goals set, or no payday date found.
