# Developer setup

This repository currently contains a standalone static website in `FinSight-website/`, documentation, and wireframe assets. The website can be previewed locally without installing dependencies. The separate backend/agent application described in the architecture docs is not yet verified in this repository, so backend setup and test commands remain unknown.

## Run the website locally

1. Clone the repository.
2. Open `FinSight-website/index.html` directly in a browser, or serve the `FinSight-website/` directory with any simple static file server.
3. Visit the local address shown by your static server.

There is no package manager install, compile, or build command for this static page. Some browser features, especially authentication and external network requests, may require serving the page over HTTP(S) rather than opening it as a local file.

## Safe-data and secrets rules

1. Use only synthetic (made-up) bank statements. Never use a real statement in development fixtures.
2. Keep synthetic fixtures in a clearly named test-data location if/when a test suite is added.
3. Never commit API keys, passwords, service-role keys, or other secrets.
4. Use local environment files for server-side secrets and ensure they are ignored by Git.
5. Provide a `.env.example` with variable names and safe placeholder values only.
6. A browser-exposed Supabase anon/public key is not a secret, but database access must be protected with correctly configured Row Level Security and policies. Never expose a Supabase `service_role` key in browser code.

## Website configuration

The static website has a `CONFIG` object in `FinSight-website/index.html`. Review the team/demo placeholders and deployment URL before presenting the site. Supabase URL/key values and authentication redirects must be configured and tested before claiming that sign-in is operational. See [website README](../../FinSight-website/README.md).

## Environment variables and integrations

| Item | Purpose | Status |
|---|---|---|
| Website configuration | Team/demo details and optional Supabase client settings | Values in browser-side CONFIG; verify before release |
| Supabase project and Auth | Optional website sign-in/backend integration | Not verified as configured |
| Model API key | Server-side calls to the intended LLM/Intake Agent | Exact variable name and server implementation UNKNOWN |

Do not put a model API key in the browser-side CONFIG.

## Backend setup still to document

When the backend source code is added, document:
- Runtime, language, and version
- Dependency installation command
- Required environment variables and secret handling
- Local backend and worker startup commands
- Database migrations and seed procedure
- Test and lint commands
- How to generate and validate synthetic fixtures

## Test status

No backend test suite or test command has been verified from the current repository contents. Counts in the project brief remain reported, not independently confirmed. See [testing strategy](testing-strategy.md).
