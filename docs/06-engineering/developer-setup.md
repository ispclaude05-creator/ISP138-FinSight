# Developer setup

This repository currently has a **standalone static website** and a separate set of product/engineering documentation. The website does not require a build tool. The planned backend, financial engine and automated test setup are not yet verifiable from the files currently present.

## Static website

1. Clone the repository.
2. Open `FinSight-website/index.html` directly in a browser for a local static preview, or serve the `FinSight-website/` directory with any basic static file server.
3. To deploy, use the existing Vercel project or import the repository into Vercel. Set the project root to `FinSight-website`; no build command or output-directory build step is required for this one-file static site.
4. Current public deployment: [https://isp138-finsight-diyaananya.vercel.app](https://isp138-finsight-diyaananya.vercel.app).

The currently deployed version was created from the website HTML directly. Automatic deployment on GitHub pushes has not been confirmed; do not assume it is enabled.

## Website configuration

Open `FinSight-website/index.html` and locate `const CONFIG`. Update the documented team, booth, member, repository, slide, email and site URL values before presenting the site as a finalized team demo.

### Supabase authentication

Authentication requires a Supabase project and valid project URL plus the anon/public key in the website configuration.

1. Create or select the intended Supabase project.
2. Copy its Project URL and anon/public key from Project Settings → API. Never put a `service_role` key in browser code.
3. Configure the deployed site URL and required redirect URL in Authentication → URL Configuration.
4. Enable the intended email provider and test sign-up, sign-in, sign-out and redirect flows on the deployed domain.

**Current status:** Supabase credentials are not configured in this deployment, and no Supabase project was returned by the connected account's project listing. Treat sign-in as unavailable until a project is connected and the full flow is tested.

## Safe-data rules

1. Use only synthetic (made-up) bank statements. Never use a real statement, even your own.
2. Keep synthetic fixtures in `tests/` with a clear synthetic-data label.
3. Never commit API keys. Put local secrets in an ignored `.env` file.
4. Provide a `.env.example` with variable names only.

## Backend setup (not yet available)

Do not invent install, run, migration or test commands for the backend. Add them when the engine, intake pipeline, agent services and their dependency manifests are committed. Then document:
- language/runtime and supported version;
- dependency installation;
- required environment variables and secret handling;
- local app and service startup;
- database setup/migrations, if applicable;
- test and lint commands;
- how to generate and use synthetic fixtures.
