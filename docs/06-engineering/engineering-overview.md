# Engineering overview

The repository contains a standalone static website and project documentation. The larger backend architecture described in the product docs is not yet verifiable from the code currently present. This page separates confirmed implementation and hosting facts from planned or unverified components.

## Confirmed website implementation

| Layer | Choice | Status |
|---|---|---|
| Website | Standalone HTML/CSS/JavaScript in `FinSight-website/index.html` | IMPLEMENTED |
| Website build | No build step or package install required | IMPLEMENTED |
| Hosting | Vercel project `isp138-finsight` | DEPLOYED |
| Production URL | https://isp138-finsight-diyaananya.vercel.app | DEPLOYED |
| Vercel project root | `FinSight-website` | CONFIGURED |
| GitHub auto-deploy | Repository-to-Vercel Git integration | NOT VERIFIED |
| Supabase Auth | Website client configuration and live auth flow | NOT VERIFIED |

## Planned or unverified application stack

| Layer | Choice | Status |
|---|---|---|
| Language/runtime for backend | UNKNOWN | Not present/verified |
| LLM | Claude | Reported in project brief |
| PDF parsing | UNKNOWN | Not present/verified |
| Financial engine | Deterministic calculation engine | Reported implemented; source/tests not verified |
| Intake pipeline and agent | PDF intake and snapshot preparation | Reported in brief; source/tests not verified |
| Test framework | UNKNOWN | No test suite verified |
| Scenario, Explainer, Compliance agents | As described in section 05 | PLANNED |

## Repository structure (current)

```text
README.md
FinSight-website/
  index.html
  README.md
docs/
  00-project-overview/ ... 10-operations/
  adr/
  templates/
wireframes/
  desktop/
  phone/
```

## Deployment notes

The Vercel production site serves `FinSight-website/` as a static root. There is no framework build command. The current deployment was created directly from the website file; automatic deployments from GitHub pushes are not confirmed. Configure and verify the Vercel Git integration before documenting push-to-deploy as active.

## Git workflow

- `main` holds reviewed work.
- Use one branch per ticket and open a pull request that references the issue (`Closes #N`).
- Review each pull request before merging.
- Never commit secrets or real financial statements.

## Coding and security standards

- All financial calculations belong in the deterministic engine, never in LLM-generated text.
- Engine functions should be pure and covered by tests.
- Use synthetic fixtures only.
- Keep server-side model credentials out of browser code.
- Apply least-privilege access and Row Level Security to any Supabase data exposed to the client.

See also: [development workflow](development-workflow.md) · [developer setup](developer-setup.md) · [testing strategy](testing-strategy.md)
