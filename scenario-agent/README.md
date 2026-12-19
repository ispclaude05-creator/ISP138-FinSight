# FinSight Scenario Agent

Agent 2 of FinSight (Intake → **Scenario** → Explainer → Compliance Guard). It takes one user's confirmed
profile plus their what-if question and answers it: Claude reads the question and picks the inputs, a plain
Python engine does all the maths, and Claude explains the engine's numbers in English or Hindi.

## Run

```bash
cd scenario-agent
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...            # needed for the Claude part only
python -m scenario --case S02           # the case's own question
python -m scenario --case S02 --question "What if I send Rs 8,000 more to my parents?"
python -m pytest -q tests               # engine tests, no key needed
python evals/run_eval.py                # all 50 cases → evals/results.md (--no-llm: engine checks only)
```

## Files

- `scenario/config.py`: every assumption (loan rate, city multipliers, goal return, emergency-fund rule)
- `scenario/profile.py`: builds the profile JSON from `tests/data/FinSight_Intake_TestSet.xlsx`; schema in `docs/profile_schema.md`
- `scenario/engine.py`: the six scenarios: `family_increase`, `home_loan`, `job_switch`, `restart_sip`, `pause_sip_for_ef`, `safe_to_spend`
- `scenario/agent.py`: Claude layer (tool call to the engine, number and language checks, one retry, fixed-template fallback)
- `evals/run_eval.py`: the 50-case eval

## Safety behaviour

- Every number in Claude's answer must appear in the engine output, profile or question. If not, it
  regenerates once and then falls back to a fixed template with the engine's numbers.
- If Claude is unreachable, the template answer is shown with "AI explanation unavailable".
- Statements that don't reconcile (S07, S23) get a ⚠ line saying the numbers may be incomplete.
- No fund, stock, policy or loan product is ever named; fund scheme names never reach this agent.

## Author
Shine Shah
