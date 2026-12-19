# Developer setup

This repository currently has a standalone static website and product/engineering documentation. The website requires no build tool. The planned backend, financial engine and automated test setup are not yet verifiable from the repository.

## Static website

1. Clone the repository.
2. Open `FinSight-website/index.html` directly in a browser for a local preview, or serve the `FinSight-website/` directory with a static file server.
3. For Vercel, set the project root to `FinSight-website`. Use the Other/no-framework preset and leave install command, build command and output directory empty/default.
4. Current deployment: [https://isp138-finsight-diyaananya.vercel.app](https://isp138-finsight-diyaananya.vercel.app).

The current deployment was created directly from the website file. Automatic deployment on GitHub pushes has not been confirmed.

## Website configuration

Open `FinSight-website/index.html` and locate `const CONFIG`. Update the team, booth, member, repository, slide, email and site URL values before presenting the site as a finalized team demo.

### Supabase authentication

Authentication requires a Supabase project and valid project URL plus anon/public key in the website configuration.

1. Create or select the intended Supabase project.
2. Copy its Project URL and anon/public key from Project Settings → API. Never put a `service_role` key in browser code.
3. Configure the deployed site URL and redirect URL in Authentication → URL Configuration.
4. Enable the intended email provider and test sign-up, sign-in, sign-out and redirect flows on the deployed domain.

**Current status:** Supabase credentials are not configured for this deployment. Treat sign-in as unavailable until a project is connected and the complete flow is tested.

## Safe-data rules

1. Use only synthetic (made-up) bank statements. Never use a real statement, even your own.
2. Keep synthetic fixtures in `tests/` with a clear synthetic-data label.
3. Never commit API keys. Put local secrets in an ignored `.env` file.
4. Provide a `.env.example` with variable names only.

## Backend setup (not yet available)

Do not invent install, run, migration or test commands for the backend. Add them when the engine, intake pipeline, agent services and dependency manifests are committed. Document the runtime, dependency installation, environment variables, local startup, migrations, test/lint commands and synthetic fixture generation.
