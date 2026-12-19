# FinSight

FinSight is a project repository containing product and engineering documentation plus a static website demo.

## Website

The website lives in [`FinSight-website/`](FinSight-website/). It is a single-file static site: [`index.html`](FinSight-website/index.html), with no package manager or build command required.

- **Vercel Root Directory:** `FinSight-website`
- **Framework preset:** Other (static HTML)
- **Build command:** leave empty
- **Output directory:** leave at the default

See [website setup and Supabase Auth instructions](FinSight-website/README.md) before configuring sign-in.

## Project documentation

Start with the [documentation index](docs/README.md), then see the [project status](docs/07-planning-and-execution/project-status.md) and [open decisions](docs/08-decisions/open-decisions.md).

## Important scope note

The current website is a showcase and synthetic-data sandbox for a small-business monthly cash brief. It is not evidence that the planned personal-finance engine, PDF intake pipeline, or production agents are implemented. Their implementation and test claims remain unverified until source code and test suites are added to this repository.

## Safe-data rules

- Use synthetic bank data only in development and demos.
- Never commit real bank statements, API keys, or Supabase `service_role` keys.
- A Supabase anon/public key may be used in browser code only with appropriate Row Level Security policies.
