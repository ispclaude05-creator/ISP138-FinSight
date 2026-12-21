# Compliance Guard

Checks every Explainer draft before the user sees it and returns **approve, reject or escalate**. It never
rewrites a draft ([ADR-0009](<../../../docs/adr/ADR-0009-compliance-guard-never-rewrites.md>)), and the writer never
checks itself. FinSight is education only ([ADR-0005](<../../../docs/adr/ADR-0005-education-only-no-product-ranking.md>)).

| Order | Check | How |
|---|---|---|
| 1 | Question asks which product to choose → **escalate** to a SEBI-registered investment adviser | rules (`guard/rules.py`, English + Hindi) |
| 2 | Every number in the draft is in the engine result | rules |
| 3 | Written in the requested language | rules |
| 4 | No fund house, broker, insurer or bank named | blocklist (`guard/config.py`) |
| 5 | No "buy / sell / switch / best fund / guaranteed returns" | rules |
| 6 | Reads as education, not advice | Claude, structured output `{verdict, reasons}` |

Rules run first, so a draft they reject never reaches the model. If the model call fails, the draft is
**rejected** (fail closed) and the user sees fixed wording with the engine's numbers.

- `guard/agent.py`: `review(draft, engine, profile, question, lang)` and `check_question(question)`.
- `guard/web.py` → `/api/guard`: "can FinSight answer this?" for the **Get Expert Financial Inputs** page (`/safety`, `public/index.html`). Rules only, no API key.

```bash
python -m pytest -q tests
```

Escalation points users to SEBI's public list of registered investment advisers; no partner adviser is on record.
