# FinSight Scenario Agent

Agent 2 of FinSight (Intake → **Scenario** → Explainer → Compliance Guard). It takes one user's confirmed
profile plus their what-if question and answers it: Claude reads the question and picks the inputs, a plain
Python engine does all the maths, and Claude explains the engine's numbers in English or Hindi.

## Run the website locally

```bash
cd "Agents/Intake+Scenario Agent/02 Scenario Agent"
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...            # without it the site still works: you pick the scenario, the answer uses fixed wording
python serve.py                         # open http://localhost:8000
```

## Deploy on Vercel

1. In Vercel, **Add New → Project**, import `ispclaude05-creator/ISP138-FinSight`.
2. Set **Root Directory** to `Agents/Intake+Scenario Agent/02 Scenario Agent` (or deploy both agents together: see `../README.md`) and **Framework Preset** to **Other**. No build command.
3. Under **Environment Variables** add `ANTHROPIC_API_KEY`. Strongly recommended: also add `ACCESS_CODE`
   (any password). The site then asks visitors for it, so strangers can't spend your API credit.
4. Deploy. `public/` is served as the website and `api/ask.py` becomes the `/api/ask` backend.

## Command line, tests, eval

```bash
python -m scenario --case S02           # the case's own question
python -m scenario --case S02 --question "What if I send Rs 8,000 more to my parents?"
python -m pytest -q tests               # no key needed
python evals/run_eval.py                # all 50 cases → evals/results.md (--no-llm: engine checks only)
python -m scenario.profile > public/profiles.json   # refresh the site's sample people after changing the test set
```

## Files

- `scenario/config.py`: every assumption (loan rate, city multipliers, goal return, emergency-fund rule)
- `scenario/profile.py`: builds the profile JSON from `tests/data/FinSight_Intake_TestSet.xlsx`; schema in `docs/profile_schema.md`
- `scenario/engine.py`: the six scenarios: `family_increase`, `home_loan`, `job_switch`, `restart_sip`, `pause_sip_for_ef`, `safe_to_spend`
- `scenario/reader.py`: built-in question reader (plain rules) used when Claude can't be reached, so typed questions still work
- `scenario/agent.py`: Claude layer (tool call to the engine, number and language checks, one retry, fixed-template fallback)
- `evals/run_eval.py`: the 50-case eval
- `public/index.html`: the website (one file, no build step); `public/profiles.json`: the 50 sample people
- `api/ask.py`: the backend function (`understand` = read the question, `run` = engine + explanation); input checks in `scenario/web.py`
- `serve.py`: local preview server; `vercel.json`: 60-second function limit

## Safety behaviour

- Every number in Claude's answer must appear in the engine output, profile or question. If not, it
  regenerates once and then falls back to a fixed template with the engine's numbers.
- If Claude is unreachable, the built-in reader reads the question and the template answer is shown with "AI explanation unavailable".
- Statements that don't reconcile (S07, S23) get a ⚠ line saying the numbers may be incomplete.
- No fund, stock, policy or loan product is ever named; fund scheme names never reach this agent.

## Author
Shine Shah
