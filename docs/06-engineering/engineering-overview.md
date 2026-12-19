# Engineering overview

The repository contains a standalone static FinSight website in `FinSight-website/index.html`, documentation, and wireframe assets. The showcase does not establish that the planned production backend or financial product pipeline is implemented.

## Verified repository components

| Layer | Current evidence | Status |
|---|---|---|
| Website | `FinSight-website/index.html` | Present; static single-file site |
| Website build | No package/build configuration required | No build step |
| Hosting | [Vercel deployment](https://isp138-finsight-diyaananya.vercel.app) | Deployed; Git auto-deploy not verified |
| Supabase Auth | Website configuration supports Supabase URL and anon key | Not configured/verified |
| Wireframes | `wireframes/` contains HTML and PNG assets | Present |
| Financial engine | No implementation source verified | UNKNOWN |
| PDF intake pipeline | No implementation source verified | UNKNOWN |
| Production agents | No production service implementation verified | UNKNOWN |
| Automated tests | No formal test suite verified | UNKNOWN |

## Static website deployment

The website is a static HTML/CSS/JavaScript artifact. Its Vercel project should use `FinSight-website` as the root directory, with no framework preset, install command or build command. The deployed URL is [https://isp138-finsight-diyaananya.vercel.app](https://isp138-finsight-diyaananya.vercel.app).

The deployment was created directly. A GitHub repository connection and automatic production deploy on push have not been confirmed.

## Intended product architecture

The product documentation describes a pipeline: PDF → Intake Agent → user-confirmed snapshot → deterministic financial engine → safe-to-spend result. These are intended/reported components, not verified implementation claims until source code and tests are present.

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

Backend language and coding standards remain to be confirmed when backend source is committed. Fixed product rules: money calculations belong in the deterministic engine; engine functions should be pure and tested; use synthetic fixtures only.

See also: [development workflow](development-workflow.md) · [developer setup](developer-setup.md) · [testing strategy](testing-strategy.md)
