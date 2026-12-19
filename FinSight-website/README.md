# FinSight website

The deployed website is a standalone static site. Its entry point is `index.html`; it does not require a framework, package installation, or build command.

## Current deployment

- **Production URL:** https://isp138-finsight-diyaananya.vercel.app
- **Hosting:** Vercel
- **Vercel project:** `isp138-finsight`
- **Project root:** `FinSight-website` (this directory)
- **Build command:** none
- **Output directory:** `.` (this directory)
- **Deployment mode:** the current production deployment was created directly from the website file. GitHub push-to-deploy is not confirmed/configured, so a repository push should not be assumed to trigger a deployment.

## 1. Configure the site

Open `index.html`, find `const CONFIG`, and review:
- `team`, `booth`, `members`, `repo`, `slides`, `email`
- `siteUrl` – use https://isp138-finsight-diyaananya.vercel.app
- `supabaseUrl`, `supabaseAnonKey` – only after creating and configuring a Supabase project

Never put a Supabase `service_role` key or any other secret in browser code. The anon/public key may be used in a client app only when database access is protected by correctly configured Row Level Security and policies.

## 2. Supabase Auth setup

Supabase authentication is not yet verified as configured for this deployment. To enable it:

1. Create or select the intended Supabase project.
2. In Project Settings → API, copy the Project URL and anon/public key into CONFIG.
3. In Authentication → URL Configuration, set the Site URL to the production URL and add the required redirect URL(s).
4. Enable the Email provider and choose the email-confirmation policy appropriate for the demo.
5. Test sign-up, sign-in, sign-out, and redirect behaviour on the deployed domain.

Do not treat the presence of website sign-in UI as proof that authentication or a production backend is connected.

## 3. Deploying updates

This folder is the Vercel project's static root. There is no build step. To update the live site, deploy this folder to the existing Vercel project, or first configure and verify a Git integration for this repository and this root directory. Until that integration is verified, deploy updates manually.

## What's real vs. placeholder

- The browser-based sandbox/demo uses hand-labelled synthetic data; its displayed example metrics are demo calculations, not evidence of production model performance.
- Team names, booth details, member names, links, and email are placeholders until reviewed and updated in CONFIG.
- The separate backend components described in the repository's `docs/` (financial engine, PDF intake pipeline, and agents) are not verified by this static-site deployment.
- If a production LLM integration is added, measure its accuracy, latency, and cost and document the test method and results.
