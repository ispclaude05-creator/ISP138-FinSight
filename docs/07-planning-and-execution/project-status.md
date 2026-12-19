# Project status

**Status reviewed 19 Dec 2026.** The standalone FinSight showcase website is present in GitHub and deployed on Vercel. This is a static-site milestone, not evidence that the planned backend, financial engine, PDF intake or production agents are complete.

## Dashboard

| Component | Status | Evidence | Remaining work |
|---|---|---|---|
| Static showcase website | IMPLEMENTED / DEPLOYED | `FinSight-website/index.html`; live Vercel URL | Replace placeholders; verify all links and responsive behaviour |
| Vercel hosting | DEPLOYED | [Live site](https://isp138-finsight-diyaananya.vercel.app) returns the website | Verify GitHub integration and automatic deploys |
| Supabase authentication | NOT CONFIGURED | No project/credentials configured for this deployment | Connect intended Supabase project; set URLs/providers; test full auth flow |
| Financial engine | UNKNOWN (reported IMPLEMENTED) | Brief reports 38 tests; implementation not verified in repository | Push source and tests; investigate paused-SIP issue; rerun suite |
| Intake pipeline | UNKNOWN (reported IMPLEMENTED) | Brief reports 23 tests; implementation not verified in repository | Push source and tests; confirm supported bank formats |
| Intake AI agent | IN PROGRESS (reported) | Brief/reflection documents; production source not verified | Commit implementation; test against real model |
| Wireframes | PRESENT | HTML and PNG files under `wireframes/` | Reconcile with current product UI |
| Scenario Agent | PLANNED | Product documentation | Specify and implement |
| Explainer Agent | PLANNED | Product documentation | Specify and implement |
| Compliance Guard | PLANNED (role decided) | Product documentation | Specify blocklist and escalation |
| Automated test suites | UNKNOWN | No backend test suite verified in repository | Commit suites and CI evidence |
| Customer validation | IN PROGRESS (outcome UNKNOWN) | Existing plan; results not confirmed here | Record evidence and outcomes |

## Deployment notes

- Live website: [https://isp138-finsight-diyaananya.vercel.app](https://isp138-finsight-diyaananya.vercel.app).
- The website is a static, single-file HTML application under `FinSight-website/`; it has no build step.
- The deployment was created directly from the website file. Automatic deployment from GitHub commits is not confirmed.
- Supabase authentication is not configured in the current deployment. Do not present sign-in as working until configured and tested.

## Immediate priorities

1. Replace website placeholders and verify the live demo end to end.
2. Decide whether Supabase authentication is needed for the demo; if so, connect a project and test redirect/auth flows.
3. Configure and verify GitHub-to-Vercel automatic deployments, or document the manual deployment process.
4. Push the actual financial engine, intake pipeline, agent code and test suites, if available.
5. Reconcile reconstructed glossary and ADRs with original source records.
6. Verify reported test counts and fix the paused-SIP issue.
7. Update the architecture and status tables when implementation evidence is committed.

## Blocked / unverified

| Item | Why |
|---|---|
| Backend implementation status | Source code not verified in this repository |
| Reported test counts | Test files and execution evidence not present |
| Production authentication | Supabase project and credentials not configured |
| Automatic deployments | GitHub-to-Vercel connection not confirmed |
| Final pricing and validation claims | Require recorded customer evidence |
