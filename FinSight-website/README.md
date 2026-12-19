# FinSight website

A standalone static website in `index.html`. No framework, package installation or build command is required.

## Local preview

Open `index.html` in a browser, or serve this folder using a basic static file server. The website is self-contained.

## Configure the demo

Open `index.html`, find `const CONFIG` in the script, and set the team, booth, members, repository, slides, email and `siteUrl` values. Replace all demo placeholders before presenting this as a finalized team website.

## Supabase Auth (optional; currently not configured)

The page supports Supabase configuration fields, but authentication is not active in the current Vercel deployment until valid credentials and redirect settings are supplied.

1. Create or select a Supabase project.
2. In Project Settings → API, copy the Project URL and the anon/public key into the corresponding CONFIG fields.
3. Never put a Supabase `service_role` key in browser code.
4. In Authentication → URL Configuration, set the deployed Site URL and add the required redirect URL.
5. Enable the intended email provider.
6. Test sign-up, sign-in, sign-out and redirects on the deployed domain.

No Supabase project was available from the connected account when this repository status was last checked. The sign-in flow must be treated as unavailable until configured and verified.

## Deploy on Vercel

The production site is currently hosted at [https://isp138-finsight-diyaananya.vercel.app](https://isp138-finsight-diyaananya.vercel.app).

For a Vercel project connected to this repository:
- Set the **Root Directory** to `FinSight-website`.
- Use no framework preset (or the static/other option, if prompted).
- Leave the build command empty.
- Serve the project root as the static output; no build output directory is generated.

The current deployment was created directly. Automatic GitHub deployments have not been confirmed. If the repository is not connected to Vercel, pushing commits will not automatically update the live site.

## What's real vs. placeholder

- The sandbox/example experience and displayed metrics are computed in the browser from hand-labelled synthetic data.
- Team names, booth, links and email remain placeholders until updated in CONFIG.
- A static demo is not the production PDF intake/backend or a live financial engine. Do not describe synthetic demo metrics as production model performance.
