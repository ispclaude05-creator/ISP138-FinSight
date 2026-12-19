# Project status

**Repository and deployment audit: 19 Dec 2026.** The standalone website is present in `FinSight-website/` and deployed to Vercel. The broader FinSight product remains only partially verifiable: backend, financial engine, PDF intake pipeline, production agents, and automated tests are not established by the static-site deployment.

## Deployment snapshot

| Item | Status | Evidence / notes |
|---|---|---|
| Static website | DEPLOYED | `FinSight-website/index.html` |
| Production URL | LIVE | https://isp138-finsight-diyaananya.vercel.app |
| Vercel project | CONFIGURED | `isp138-finsight`; project root `FinSight-website` |
| Build process | NO BUILD STEP | Static HTML/CSS/JavaScript |
| GitHub push-to-deploy | NOT VERIFIED | Current deployment was created directly; do not assume pushes trigger deployments |
| Supabase Auth | NOT VERIFIED | Credentials, redirect settings, and end-to-end auth flow require confirmation |

## Product and engineering dashboard

| Component | Status | Evidence | Remaining work |
|---|---|---|---|
| Static website/demo | IMPLEMENTED + DEPLOYED | Website file in repository and live Vercel deployment | Review placeholders, accessibility, and browser behaviour |
| Wireframes | PRESENT | HTML and PNG assets under `wireframes/` | Reconcile prototype history and document source/design status |
| Financial engine | UNKNOWN (reported IMPLEMENTED) | Brief reports 38 tests; implementation not verified here | Push source and tests; investigate paused-SIP issue |
| Intake pipeline | UNKNOWN (reported IMPLEMENTED) | Brief reports 23 tests; implementation not verified here | Push source/tests and confirm supported bank formats |
| Intake AI agent | IN PROGRESS (reported) | Brief/reflection notes; production implementation not verified | Add source and test with real model |
| Scenario Agent | PLANNED | Product docs | Specify and implement |
| Explainer Agent | PLANNED | Product docs | Specify and implement |
| Compliance Guard | PLANNED | Product docs | Specify blocklist and escalation |
| Backend and database | UNKNOWN | Not verified by static website deployment | Decide architecture and add implementation |
| Automated tests | NOT VERIFIED | No test suite found in current repository tree | Add test code and CI; confirm reported counts |
| Customer validation | IN PROGRESS (reported) | Existing plan; outcomes need recording | Update with actual results and evidence |

## Immediate priorities

1. Confirm and configure Vercel Git integration if automatic deployments are required.
2. Review and replace website placeholders in `FinSight-website/index.html`.
3. Configure Supabase only if it is part of the intended demo; test authentication and database policies end to end.
4. Push or identify the backend, financial engine, intake pipeline, specifications, and original decision records.
5. Verify reported engine/intake test counts from actual test files and CI output.
6. Investigate and resolve the paused-SIP issue with a regression test.
7. Update customer-validation outcomes with dated evidence.
8. Reconcile reconstructed ADRs and glossary with original team artefacts.

## Blocked / unverified

| Item | Why it remains unverified |
|---|---|
| Production financial calculations | Static website deployment does not prove a backend engine is connected |
| PDF ingestion and storage/deletion | No implementation evidence verified in this repository |
| Production AI-agent behaviour | Real-model integration and test evidence not verified |
| Supabase authentication/data storage | Project configuration and end-to-end behaviour not verified |
| Test coverage claims | Reported counts have not been matched to committed test files and CI results |
| Automatic Vercel deployments | GitHub integration not confirmed |

**Status rule:** A component is marked IMPLEMENTED only when its source is present; TESTED only when repeatable test evidence exists; and DEPLOYED only when a live deployment is verified. Do not infer backend completion from the website being online.
