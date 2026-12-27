-- ONE paste, ONE edit. Run it in the Supabase SQL editor:
--   https://supabase.com/dashboard/project/awtaswsjtzorwqknymtj/sql
--
-- This does NOT create a login. You already have one -- the same email and
-- password you use for /log. This only creates somewhere to keep the front
-- page's links, and says that your account is the one allowed to change them
-- (everyone else who can sign in to /log gets to read the page, not edit it).
--
-- EDIT ONE LINE: put your own email in the function just below. That is the
-- only change you make. Safe to run twice.

create extension if not exists pgcrypto;

-- ---------------------------------------------------------------- EDIT THIS
create or replace function public.is_site_admin() returns boolean
  language sql stable as $fn$
    select coalesce(auth.jwt() ->> 'email', '') = 'you@example.com'
  $fn$;
-- -------------------------------------------------------------------------

-- One row per link on the front page.
create table if not exists public.site_links (
  id          uuid primary key default gen_random_uuid(),
  group_id    text not null,                       -- linkedin | programs | apps | youtube | clients
  name        text not null,
  descr       text not null default '',            -- the line under the name
  icon        text not null default 'dot',
  url         text not null default '',            -- where the row points: a LinkedIn post, a page
  tag         text not null default '',            -- small marker, e.g. Kit, Login
  shown_date  text not null default '',            -- blank for an in-repo page: git supplies it
  extras      jsonb not null default '[]'::jsonb,  -- [{"label":"PPT","url":"https://..."}]
  sort        integer not null default 0,
  hidden      boolean not null default false,
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);
create index if not exists site_links_group_sort
  on public.site_links (group_id, sort, created_at);

alter table public.site_links enable row level security;

-- The world reads the page; you alone change it.
drop policy if exists "anyone may read" on public.site_links;
create policy "anyone may read" on public.site_links
  for select to anon, authenticated using (hidden = false);

drop policy if exists "admin reads everything" on public.site_links;
create policy "admin reads everything" on public.site_links
  for select to authenticated using (public.is_site_admin());

drop policy if exists "admin writes" on public.site_links;
create policy "admin writes" on public.site_links
  for all to authenticated
  using (public.is_site_admin()) with check (public.is_site_admin());

-- Keep updated_at honest without the browser having to set it.
create or replace function public.touch_site_links() returns trigger
  language plpgsql as $fn$ begin new.updated_at = now(); return new; end $fn$;
drop trigger if exists site_links_touch on public.site_links;
create trigger site_links_touch before update on public.site_links
  for each row execute function public.touch_site_links();

-- Files you upload from the editor: decks, PDFs, templates.
insert into storage.buckets (id, name, public)
  values ('portfolio-files', 'portfolio-files', true)
  on conflict (id) do update set public = true;

drop policy if exists "anyone may read files" on storage.objects;
create policy "anyone may read files" on storage.objects
  for select to anon, authenticated using (bucket_id = 'portfolio-files');

drop policy if exists "admin uploads files" on storage.objects;
create policy "admin uploads files" on storage.objects
  for all to authenticated
  using (bucket_id = 'portfolio-files' and public.is_site_admin())
  with check (bucket_id = 'portfolio-files' and public.is_site_admin());

-- Did it work? Run this next:
--
--   select count(*) from public.site_links;
--
-- It should say 14.
--
-- Do NOT test with "select public.is_site_admin()" here. This editor is not
-- signed in as anybody, so it has no email to compare and will answer false
-- even when everything is right. The real test is signing in at /admin/.
