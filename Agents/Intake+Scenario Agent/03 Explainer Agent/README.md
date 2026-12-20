# Explainer Agent

Turns the calculation engine's result into a short answer in English or Hindi. It **cannot compute**
([ADR-0006](<../../../docs/adr/ADR-0006-explainer-uses-engine-numbers.md>)): every number must be copied from the
engine result. What it writes is only a **draft** until the [Compliance Guard](<../04 Compliance Guard/README.md>) approves it.

```
engine result ─► Explainer draft ─► Compliance Guard ─┬─ approve  ─► shown to the user
                     ▲                                ├─ reject   ─► one rewrite with the guard's reasons, then fixed wording
                     └──────── reasons ───────────────┘─ escalate ─► fixed wording + "speak to a SEBI-registered adviser"
```

- `explainer/agent.py`: the prompt and one draft (Claude, `claude-opus-5-5`, adaptive thinking).
- `explainer/pipeline.py`: `explain_checked(profile, question, engine)`, the loop above. Product questions
  ("which fund should I buy?") are escalated before anything is drafted. If Claude is unavailable you get the
  Scenario agent's fixed template with the engine's numbers.
- `public/index.html`: the **Get Analysis** page (`/analysis`): your month at a glance, where the money goes, goal
  status, and the checked explanation.

The combined site's `/api/ask` uses this pipeline for every Scenario answer, so What-Ifs and Get Analysis both go
through the guard. Tests (no API key needed, a scripted stand-in plays Claude):

```bash
python -m pytest -q tests
```
