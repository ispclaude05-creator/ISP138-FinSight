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
- `marketing-site/` — FinSight marketing website (static, no build step; [setup and deployment](marketing-site/README.md))
- `docs/` — product, architecture, engineering, planning and validation documentation
- `wireframes/` — HTML and PNG wireframe prototypes
- `Agents/Intake+Scenario Agent/01 Intake Agent/` — Intake agent (Python): reads a statement PDF with Tesseract and Claude, compares the two readings, categorises every line, tests and 30 sample statements
- `Agents/Intake+Scenario Agent/02 Scenario Agent/` — Scenario agent web app (Python): engine, Claude layer, website, Vercel backend, tests and 50-case eval
- `Agents/Intake+Scenario Agent/03 Explainer Agent/` — Explainer agent: plain-language answers from engine numbers; Get Analysis page
- `Agents/Intake+Scenario Agent/04 Compliance Guard/` — Compliance Guard: approves, rejects or escalates every draft; Get Expert Financial Inputs page
- `Agents/Intake+Scenario Agent/00 Account/` — login, sign-up, account setup (goals), My Profile; Supabase schema
- `Agents/Intake+Scenario Agent/` — the combined FinSight app: all four agents and the account pages plus `api/`, `vercel.json`, `requirements.txt`, `serve.py` (one Vercel project)

## Combined app: all four agents + accounts

All four agents and the account pages run as one website from [`Agents/Intake+Scenario Agent/`](<Agents/Intake+Scenario Agent/README.md>): run and deploy steps are there.

**Important:** Deployment of the static showcase does not prove that the planned financial engine, PDF intake backend, production agents, Supabase authentication or automated tests are implemented or operational. See the status dashboard before relying on any implementation claims.
