# Developer setup

**Setup commands cannot be written until the code is pushed.** These rules apply now.

## Safe-data rules

1. Use only synthetic (made-up) bank statements. Never a real statement, even your own.
2. Keep synthetic fixtures in `tests/` with a clear name, e.g. `synthetic_statement_ananya_01.pdf`.
3. Never commit API keys. Put them in a local `.env` that is listed in `.gitignore`.
4. Provide a `.env.example` with variable **names** only.

## Environment variables

| Name | Purpose | Status |
|---|---|---|
| Model API key (exact name UNKNOWN) | Calls Claude for the Intake Agent | Value never committed |

## To add when code arrives

- [ ] Install steps
- [ ] Run tests command
- [ ] Run the app locally
- [ ] How to generate synthetic statements
