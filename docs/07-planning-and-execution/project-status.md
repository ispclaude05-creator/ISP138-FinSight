# Project status

**Status reviewed 19 Dec 2026.** The standalone FinSight showcase website is present in GitHub and deployed on Vercel. This is a static-site milestone, not evidence that the planned backend, financial engine, PDF intake or production agents are complete.

## Dashboard

| Component | Status | Evidence | Remaining work |
|---|---|---|---|
| Static showcase website | IMPLEMENTED / DEPLOYED | `FinSight-website/index.html`; [live Vercel site](https://isp138-finsight-diyaananya.vercel.app) | Replace placeholders; verify links and responsive behaviour |
| Vercel hosting | DEPLOYED | [Live site](https://isp138-finsight-diyaananya.vercel.app) | Verify GitHub integration and automatic deploys |
| Accounts (login, sign-up, setup, profile) | IMPLEMENTED (demo mode) / Supabase NOT CONFIGURED | `Agents/Intake+Scenario Agent/00 Account/`, `supabase/schema.sql`; browser-tested in demo mode | Create Supabase project, run schema, set `SUPABASE_URL` / `SUPABASE_ANON_KEY`, test real sign-up |
| Financial engine | UNKNOWN (reported IMPLEMENTED) | Brief reports 38 tests; implementation not verified | Push source and tests; investigate paused-SIP issue; rerun suite |
| Intake pipeline | UNKNOWN (reported IMPLEMENTED) | Brief reports 23 tests; implementation not verified | Push source and tests; confirm supported bank formats |
| Intake AI agent | IN PROGRESS (reported) | Brief/reflection documents; production source not verified | Commit implementation; test against real model |
| Wireframes | PRESENT | HTML and PNG files under `wireframes/` | Reconcile with current product UI |
| Scenario Agent | PROTOTYPE | `Agents/Intake+Scenario Agent/02 Scenario Agent/` code and website, 22 tests, 50-case engine eval | Run the Claude layer against the live API (`python evals/run_eval.py`) |
| Explainer Agent | PROTOTYPE | `Agents/Intake+Scenario Agent/03 Explainer Agent/`, 7 tests, Get Analysis page | Test against the live API |
| Compliance Guard | PROTOTYPE | `Agents/Intake+Scenario Agent/04 Compliance Guard/`, 5 tests, Get Expert Financial Inputs page | Test model judgement against the live API; review blocklist |
| Automated test suites | UNKNOWN | No backend test suite verified | Commit suites and CI evidence |
| Customer validation | IN PROGRESS (outcome UNKNOWN) | Existing plan; results not confirmed | Record evidence and outcomes |

## Deployment notes

- Live website: [https://isp138-finsight-diyaananya.vercel.app](https://isp138-finsight-diyaananya.vercel.app).
- The website is a static, single-file HTML application under `FinSight-website/`; it has no build step.
- The deployment was created directly from the website file. Automatic deployment from GitHub commits is not confirmed.
- Sign-in runs in a labelled demo mode (browser-only) until a Supabase project is connected; do not present real accounts as working until configured and tested.

## Immediate priorities

1. Replace website placeholders and verify the live demo end to end.
2. Decide whether Supabase authentication is needed; if so, connect a project and test redirect/auth flows.
3. Configure and verify GitHub-to-Vercel automatic deployments, or document the manual process.
4. Push the actual financial engine, intake pipeline, agent code and test suites, if available.
5. Reconcile reconstructed glossary and ADRs with original source records.
6. Verify reported test counts and fix the paused-SIP issue.
7. Update architecture and status tables when implementation evidence is committed.

## Blocked / unverified

| Item | Why |
|---|---|
| Backend implementation status | Source code not verified |
| Reported test counts | Test files and execution evidence not present |
| Production authentication | Supabase project and credentials not configured |
| Automatic deployments | GitHub-to-Vercel connection not confirmed |
| Final pricing and validation claims | Require recorded customer evidence |
