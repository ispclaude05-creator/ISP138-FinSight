# Finora: all four agents + accounts + dashboard

*Your finances. In perspective.* (formerly FinSight)

Sign up → set up your account (about you, goals) → upload a statement → check the snapshot (only the lines the two
readers disagree on need you) → confirm → get a plain-language analysis and try what-ifs on your own numbers.
Every answer is written by the Explainer agent and approved by the Compliance Guard before you see it.

| Route | Page | Folder |
|---|---|---|
| `/login`, `/setup`, `/profile` | Log in / sign up, account setup, My Profile | `00 Account/` |
| `/` | Upload Docs (Intake agent) | `01 Intake Agent/` |
| `/scenario` | Run What-Ifs: chat with the Scenario agent | `02 Scenario Agent/` |
| `/analysis` | Get Analysis (Explainer agent) | `03 Explainer Agent/` |
| `/safety` | Advice & Safety (Compliance Guard) | `04 Compliance Guard/` |
| `/dashboard`, `/transactions`, `/analytics`, `/budgets`, `/goals`, `/reports` | Dashboard pages (one page, picked by route) | `05 Dashboard/` |

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...     # without it: Intake uses only Tesseract, answers use fixed wording
python serve.py                  # http://localhost:8000
```

Deploy on Vercel:

1. **Add New → Project**, import `ispclaude05-creator/ISP138-FinSight`.
2. Set **Root Directory** to `Agents/Intake+Scenario Agent`. **Framework Preset: Other**, no build command.
3. **Environment Variables:** `ANTHROPIC_API_KEY`, and strongly recommended `ACCESS_CODE` (any password; visitors must enter it, so strangers can't spend your API credit). For real accounts, `SUPABASE_URL` and `SUPABASE_ANON_KEY` ([setup steps](<00 Account/README.md>)); without them, accounts run in a labelled demo mode in the visitor's browser.
4. Deploy. Backends: `/api/intake` (Intake), `/api/ask` (Scenario maths → Explainer → Compliance Guard; `action: "numbers"` returns the engine's numbers only, no AI), `/api/guard` (question check), `/api/config` (public Supabase settings).

Reading a long statement with Claude can take a few minutes: `/api/intake` is allowed 300 seconds (`vercel.json`), which needs Vercel's fluid compute (on by default for new projects). The showcase site (`FinSight-website/`) is a separate project and is not affected. A standalone Scenario deployment that used Root Directory `Agents/02 Scenario Agent` must change it to `Agents/Intake+Scenario Agent/02 Scenario Agent`.

## Folder layout

- `00 Account/`: login, sign-up, setup wizard, My Profile, shared `account.js` / `shell.css`, Supabase schema ([README](<00 Account/README.md>))
- `01 Intake Agent/`: reads a statement PDF with Tesseract and Claude, compares the two readings, categorises every line ([README](<01 Intake Agent/README.md>))
- `02 Scenario Agent/`: answers what-if questions on the confirmed snapshot ([README](<02 Scenario Agent/README.md>))
- `03 Explainer Agent/`: writes the plain-language answer from the engine's numbers; Get Analysis page ([README](<03 Explainer Agent/README.md>))
- `04 Compliance Guard/`: approves, rejects or escalates every draft; Advice & Safety page ([README](<04 Compliance Guard/README.md>))
- `05 Dashboard/`: dashboard, transactions, analytics, budgets, goals and reports, plus the shared UI components `ui.js` ([README](<05 Dashboard/README.md>))
- `api/`: the backends; `api/page.py` serves every page from its own folder
- `vercel.json`: routes and time limits; `requirements.txt`: Python packages; `serve.py`: local preview with the same routes

## Tests

```bash
cd "01 Intake Agent" && python -m pytest -q tests
cd "../02 Scenario Agent" && python -m pytest -q tests
cd "../03 Explainer Agent" && python -m pytest -q tests
cd "../04 Compliance Guard" && python -m pytest -q tests
```

## Author
Shine Shah
