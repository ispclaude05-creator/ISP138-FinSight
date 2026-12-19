# FinSight

FinSight's repository contains a standalone static showcase website, wireframe prototypes and the product/engineering documentation.

## Live website

[https://isp138-finsight-diyaananya.vercel.app](https://isp138-finsight-diyaananya.vercel.app)

## Website source

The static site is in [`FinSight-website/`](FinSight-website/). It is a single-file HTML/CSS/JavaScript website and requires no build step. See [website setup and deployment instructions](FinSight-website/README.md).

## Project documentation

Start with [`docs/README.md`](docs/README.md) for the documentation index and implementation-status boundaries. The [project status dashboard](docs/07-planning-and-execution/project-status.md) distinguishes the deployed showcase from backend components that remain unverified.

## Repository contents

- `FinSight-website/` — static showcase website
- `docs/` — product, architecture, engineering, planning and validation documentation
- `wireframes/` — HTML and PNG wireframe prototypes
- `Agents/01 Intake Agent/` — Intake agent (Python): reads a statement PDF with Tesseract and Claude, compares the two readings, categorises every line, tests and 30 sample statements
- `Agents/02 Scenario Agent/` — Scenario agent web app (Python): engine, Claude layer, website, Vercel backend, tests and 50-case eval
- `api/`, `vercel.json`, `requirements.txt`, `serve.py` — the combined FinSight app (Intake + Scenario) on one Vercel project

## Combined app: Intake + Scenario

Upload a statement → check the snapshot (only the lines the two readers disagree on need you) → confirm →
ask the Scenario agent what-if questions on your own numbers.

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...     # without it: Intake uses only Tesseract, Scenario uses fixed wording
python serve.py                  # http://localhost:8000  (/ = Intake, /scenario = Scenario)
```

Deploy on Vercel:

1. **Add New → Project**, import this repository.
2. Leave **Root Directory** as the repository root (`./`). **Framework Preset: Other**, no build command.
3. **Environment Variables:** `ANTHROPIC_API_KEY`, and strongly recommended `ACCESS_CODE` (any password; visitors must enter it, so strangers can't spend your API credit).
4. Deploy. `/` is the Intake page, `/scenario` the Scenario page, `/api/intake` and `/api/ask` the backends.

Reading a long statement with Claude can take a few minutes: `/api/intake` is allowed 300 seconds (`vercel.json`), which needs Vercel's fluid compute (on by default for new projects). The existing showcase site (`FinSight-website/`) and the standalone Scenario deployment are separate projects and are not affected.

**Important:** Deployment of the static showcase does not prove that the planned financial engine, PDF intake backend, production agents, Supabase authentication or automated tests are implemented or operational. See the status dashboard before relying on any implementation claims.
