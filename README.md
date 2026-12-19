# FinSight website

One file: `index.html`. No build step.

## 1. Fill in your details
Open `index.html`, find `const CONFIG` near the top of the last big script, and set:
- `team`, `booth`, `members`, `repo`, `slides`, `email`
- `siteUrl` – your deployed URL (the QR code and sign-in emails use it)
- `supabaseUrl`, `supabaseAnonKey` – see step 2

## 2. Supabase Auth
1. Create a project at supabase.com.
2. Project Settings → API: copy the **Project URL** and the **anon public** key into CONFIG. (The anon key is meant to be public. Never paste the service_role key.)
3. Authentication → URL Configuration: set **Site URL** to your deployed URL and add it under **Redirect URLs**.
4. Authentication → Providers → Email: on. For a booth demo you may want to turn off "Confirm email" so sign-up is instant.

## 3. Deploy (pick one)
- **Vercel / Netlify:** drag the folder onto the dashboard.
- **GitHub Pages:** push `index.html` to a repo, Settings → Pages → deploy from branch.

Sign-in only works on the deployed site. The claude.ai preview blocks outside network calls, so there it offers "preview mode" instead.

## What's real vs. placeholder
- Sandbox agent, example run, accuracy, precision, recall and speed: real, computed in the browser from hand-labelled **synthetic** data.
- Team names, booth, links, email: placeholders until you edit CONFIG.
- If your production FinSight calls an LLM, measure its accuracy and cost per run and update the Testing and limits section.
