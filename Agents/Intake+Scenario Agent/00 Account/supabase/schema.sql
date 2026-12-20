-- FinSight accounts. Run once in the Supabase SQL editor (Project -> SQL Editor -> New query).
-- Sign-up / log-in is Supabase Auth (email + password). Each user gets one row here with their saved
-- profile: about you, goals, and the latest CONFIRMED snapshot (monthly totals only). Raw statements are
-- never stored (ADR-0008). Row Level Security means a browser can only ever read or change its own row.

create table if not exists public.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  data jsonb not null default '{}'::jsonb check (pg_column_size(data) < 200000),
  updated_at timestamptz not null default now()
);

alter table public.profiles enable row level security;

drop policy if exists "read own profile" on public.profiles;
drop policy if exists "insert own profile" on public.profiles;
drop policy if exists "update own profile" on public.profiles;
drop policy if exists "delete own profile" on public.profiles;
create policy "read own profile" on public.profiles for select to authenticated using ((select auth.uid()) = id);
create policy "insert own profile" on public.profiles for insert to authenticated with check ((select auth.uid()) = id);
create policy "update own profile" on public.profiles for update to authenticated
  using ((select auth.uid()) = id) with check ((select auth.uid()) = id);
create policy "delete own profile" on public.profiles for delete to authenticated using ((select auth.uid()) = id);

-- "Delete my account" on the profile page: removes the signed-in user; their profile row goes with it (cascade).
create or replace function public.delete_my_account() returns void
language sql security definer set search_path = '' as $$
  delete from auth.users where id = auth.uid();
$$;
revoke all on function public.delete_my_account() from public, anon;
grant execute on function public.delete_my_account() to authenticated;
