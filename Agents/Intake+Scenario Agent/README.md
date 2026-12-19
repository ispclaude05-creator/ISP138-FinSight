# FinSight: Intake + Scenario agents

Upload a statement → check the snapshot (only the lines the two readers disagree on need you) → confirm →
ask the Scenario agent what-if questions on your own numbers.

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...     # without it: Intake uses only Tesseract, Scenario uses fixed wording
python serve.py                  # http://localhost:8000  (/ = Intake, /scenario = Scenario)
```

Deploy on Vercel:

1. **Add New → Project**, import `ispclaude05-creator/ISP138-FinSight`.
2. Set **Root Directory** to `Agents/Intake+Scenario Agent`. **Framework Preset: Other**, no build command.
3. **Environment Variables:** `ANTHROPIC_API_KEY`, and strongly recommended `ACCESS_CODE` (any password; visitors must enter it, so strangers can't spend your API credit).
4. Deploy. `/` is the Intake page, `/scenario` the Scenario page, `/api/intake` and `/api/ask` the backends.

Reading a long statement with Claude can take a few minutes: `/api/intake` is allowed 300 seconds (`vercel.json`), which needs Vercel's fluid compute (on by default for new projects). The showcase site (`FinSight-website/`) is a separate project and is not affected. A standalone Scenario deployment that used Root Directory `Agents/02 Scenario Agent` must change it to `Agents/Intake+Scenario Agent/02 Scenario Agent`.

## Folder layout

- `01 Intake Agent/`: reads a statement PDF with Tesseract and Claude, compares the two readings, categorises every line ([README](<01 Intake Agent/README.md>))
- `02 Scenario Agent/`: answers what-if questions on the confirmed snapshot ([README](<02 Scenario Agent/README.md>))
- `api/intake.py`, `api/ask.py`: the two backends; `api/page.py`: serves both agents' pages from their own folders
- `vercel.json`: routes and time limits; `requirements.txt`: Python packages; `serve.py`: local preview with the same routes

## Tests

```bash
cd "01 Intake Agent" && python -m pytest -q tests
cd "../02 Scenario Agent" && python -m pytest -q tests
```

## Author
Shine Shah
