-- Run this once in the Supabase SQL editor:
--   https://supabase.com/dashboard/project/awtaswsjtzorwqknymtj/sql
-- It creates the table the front page reads and the admin screen writes, a
-- bucket for attachments, and the rules that let the world read but only you
-- write. Safe to run twice.

create extension if not exists pgcrypto;

-- Who may edit the page. No email or id is written in this repo; you add your
-- own row in the next step, so the list never leaves your project.
create table if not exists public.site_admins (
  user_id uuid primary key,
  added_at timestamptz not null default now()
);
alter table public.site_admins enable row level security;
-- An admin may see the list; nobody may change it from the browser. Add and
-- remove admins in the dashboard.
drop policy if exists "admins read themselves" on public.site_admins;
create policy "admins read themselves" on public.site_admins
  for select to authenticated using (user_id = auth.uid());

-- One row per link on the front page.
create table if not exists public.site_links (
  id          uuid primary key default gen_random_uuid(),
  group_id    text not null,                       -- linkedin | programs | apps | youtube | clients
  name        text not null,
  descr       text not null default '',            -- the short line after the name
  icon        text not null default 'dot',
  url         text not null default '',            -- where the name points: a LinkedIn post, a page
  tag         text not null default '',            -- small marker, e.g. Kit, Login
  shown_date  text not null default '',            -- blank for an in-repo page: git supplies it
  extras      jsonb not null default '[]'::jsonb,  -- [{"label":"PPT","url":"https://..."}]
  sort        integer not null default 0,
  hidden      boolean not null default false,
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);
create index if not exists site_links_group_sort on public.site_links (group_id, sort, created_at);

alter table public.site_links enable row level security;

drop policy if exists "anyone may read" on public.site_links;
create policy "anyone may read" on public.site_links
  for select to anon, authenticated using (hidden = false);

drop policy if exists "admins may read all" on public.site_links;
create policy "admins may read all" on public.site_links
  for select to authenticated
  using (exists (select 1 from public.site_admins a where a.user_id = auth.uid()));

drop policy if exists "admins may write" on public.site_links;
create policy "admins may write" on public.site_links
  for all to authenticated
  using (exists (select 1 from public.site_admins a where a.user_id = auth.uid()))
  with check (exists (select 1 from public.site_admins a where a.user_id = auth.uid()));

-- Keep updated_at honest without the browser having to set it.
create or replace function public.touch_site_links() returns trigger
  language plpgsql as $$ begin new.updated_at = now(); return new; end $$;
drop trigger if exists site_links_touch on public.site_links;
create trigger site_links_touch before update on public.site_links
  for each row execute function public.touch_site_links();

-- Attachments: decks, PDFs, templates. Public to read, admins to write.
insert into storage.buckets (id, name, public)
  values ('portfolio-files', 'portfolio-files', true)
  on conflict (id) do update set public = true;

drop policy if exists "anyone may read files" on storage.objects;
create policy "anyone may read files" on storage.objects
  for select to anon, authenticated using (bucket_id = 'portfolio-files');

drop policy if exists "admins may upload files" on storage.objects;
create policy "admins may upload files" on storage.objects
  for all to authenticated
  using (bucket_id = 'portfolio-files'
         and exists (select 1 from public.site_admins a where a.user_id = auth.uid()))
  with check (bucket_id = 'portfolio-files'
         and exists (select 1 from public.site_admins a where a.user_id = auth.uid()));

-- STEP 2, after the above succeeds.
--
-- This is NOT a new login. The editor signs in with the account you already use
-- for /log -- same project, same password. What this line does is mark that
-- account as the one allowed to CHANGE the front page, so that everyone else
-- who can sign in to /log can only read it.
--
-- Put your own email between the quotes and run it:
--
--   insert into public.site_admins (user_id)
--   select id from auth.users where email = 'you@example.com'
--   on conflict do nothing;
--
-- It should report INSERT 0 1. If it reports INSERT 0 0 the email did not match
-- any account -- check the spelling against Authentication -> Users.
