# Engineering overview

The repository contains a standalone static FinSight website in `FinSight-website/index.html`, documentation, and wireframe assets. The presence of this showcase does not establish that the planned production backend or financial product pipeline is implemented.

## Verified repository components

| Layer | Current evidence | Status |
|---|---|---|
| Website | `FinSight-website/index.html` | Present; static single-file site |
| Website build | No package/build configuration required by the site README | No build step |
| Hosting | Vercel deployment at [isp138-finsight-diyaananya.vercel.app](https://isp138-finsight-diyaananya.vercel.app) | Deployed; Git auto-deploy not verified |
| Supabase Auth | Website CONFIG supports Supabase URL and anon key | Not configured/verified |
| Wireframes | `wireframes/` contains HTML and PNG assets | Present |
| Financial engine | No implementation source verified in repository | UNKNOWN |
| PDF intake pipeline | No implementation source verified in repository | UNKNOWN |
| Production agents | No production service implementation verified | UNKNOWN |
| Automated tests | No test suite verified in repository | UNKNOWN |

## Static website deployment

The website is a static HTML/CSS/JavaScript artifact. For Vercel, the intended project root is `FinSight-website`; no framework preset, dependency installation or build command is required for the current one-file site. The deployed URL is [https://isp138-finsight-diyaananya.vercel.app](https://isp138-finsight-diyaananya.vercel.app).

The current deployment was created directly. A GitHub repository connection and automatic production deploy on push have not been confirmed.

## Intended product architecture

The product documentation describes a pipeline: PDF → Intake Agent → user-confirmed snapshot → deterministic financial engine → safe-to-spend result. These are intended/reported components, not verified implementation claims until the source code and tests are committed.

## Target repository structure

```text
README.md
FinSight-website/  standalone static showcase
docs/              product and engineering documentation
wireframes/        HTML and PNG wireframes
src/               planned backend, engine and agents
tests/             planned tests; synthetic data only
```

## Git workflow

- `main` holds reviewed work.
- Use one branch per ticket and open a pull request that references the issue (`Closes #N`).
- Review every pull request before merge.
- Never commit secrets or real financial statements.

## Coding standards

Backend language and coding standards remain to be confirmed when the backend source is committed. Fixed product rules: money calculations belong in the deterministic engine; engine functions should be pure and tested; use synthetic fixtures only.

See also: [development workflow](development-workflow.md) · [developer setup](developer-setup.md) · [testing strategy](testing-strategy.md)
