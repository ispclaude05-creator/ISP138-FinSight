# Accounts: log in, sign up, setup, My Profile

| Page | Route | What it does |
|---|---|---|
| `public/login.html` | `/login` | Log in / create account (email + password), forgot password |
| `public/setup.html` | `/setup` | 3-step setup after sign-up: about you (name, age, city, work, take-home, family support, language) → goals (amount + month, emergency fund first) → confirm (education-only + no-storage consent) |
| `public/profile.html` | `/profile` | Edit about you and goals, see the saved snapshot, sign out, delete the snapshot or the whole account |
| `public/account.js` | `/account.js` | Shared by every page: auth, saved profile, sidebar, goal editor, guard trace |
| `public/shell.css` | `/shell.css` | The app-shell theme the newer pages share |

When you confirm a statement while logged in, the Intake agent builds the snapshot with **your setup goals and
language**, and only that snapshot (monthly totals) is saved to your account. The statement itself is never stored
([ADR-0008](<../../../docs/adr/ADR-0008-delete-raw-statements.md>)). What-Ifs and Get Analysis then load it on every visit.

## Switching on real accounts (Supabase)

Until this is done the site runs in **demo mode**: accounts live in the visitor's browser only, and every page says so.

1. Create a project at supabase.com. In **SQL Editor**, run [`supabase/schema.sql`](supabase/schema.sql)
   (one `profiles` row per user, Row Level Security so users only see their own row, and `delete_my_account()`).
2. **Authentication → URL Configuration**: Site URL = your Vercel URL; add `https://<your-site>/setup` and
   `https://<your-site>/profile` to Redirect URLs (email confirmation and password reset land there).
3. In Vercel → Project → **Environment Variables**, add `SUPABASE_URL` and `SUPABASE_ANON_KEY`
   (Supabase → Project Settings → API). Redeploy.

The anon key is designed to be public; Row Level Security protects the data. **Never** put the `service_role` key in Vercel env vars for this site or in any browser code.
