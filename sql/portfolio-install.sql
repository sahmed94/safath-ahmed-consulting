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

-- ---------------------------------------------------------------------------
-- The entries the page starts with: exactly what it shows today. They are put
-- in only if the table is empty, so running this again never duplicates them
-- and never overwrites anything you have since changed.
-- ---------------------------------------------------------------------------
do $seed$
begin
  if not exists (select 1 from public.site_links) then
    -- Your current 14 entries, so the table starts where the page is today.
    -- Run after portfolio-setup.sql and after adding yourself to site_admins.
    -- Safe to run twice: it clears the table first.
    insert into public.site_links (group_id, name, descr, icon, url, tag, shown_date, sort) values
      ('linkedin', 'Masjid Security Grant Kit', '', 'shield', 'https://lnkd.in/p/eQbzKrZG', 'Kit', '', 0),
      ('programs', 'ICNA CSJ', 'Prisoner support, 44 states', 'users', 'https://icnacsj.org/muslim-prisoner-support-project/', '', '', 0),
      ('programs', 'Cars4Jannah', 'Vehicle donation, $500K+', 'car', 'https://cars4jannah.org/', '', '', 1),
      ('apps', 'AAS Log', 'Training &amp; meals', 'chart', '/log/', 'Login', '', 0),
      ('apps', 'AAS Hifz', 'Quran memorisation', 'book', '/hifz/', 'Login', '', 1),
      ('youtube', 'Cooking', '@AccountabilityaaS_C', 'flame', 'https://www.youtube.com/@AccountabilityaaS_C', '', '', 0),
      ('youtube', 'Fitness', '@AccountabilityaaS_F', 'dumbbell', 'https://www.youtube.com/@AccountabilityaaS_F', '', '', 1),
      ('youtube', 'Knowledge', '@AccountabilityaaS_A', 'bulb', 'https://www.youtube.com/@AccountabilityaaS_A', '', '', 2),
      ('clients', 'Naz Syed Catering', 'Pakistani catering, DMV', 'chef', '/naz/', '', '', 0),
      ('clients', 'Halal Home Taste', 'Halal catering &amp; events', 'pot', '/cateringforyou/', '', '', 1),
      ('clients', 'Lawrence Worldwide', 'Construction', 'hammer', '/mikail/', '', '', 2),
      ('clients', 'Kenilworth Car Wash', 'Wash &amp; detail', 'drop', '/babar/', '', '', 3),
      ('clients', 'Straight Path Auto', 'Maintenance &amp; repair', 'wrench', '/barry/', '', '', 4),
      ('clients', 'Sadik Rent A Car', 'Car rental, Kishoreganj', 'key', '/sadik/', '', '', 5);
  end if;
end
$seed$;

-- Did it work? Run this next:
--
--   select count(*) from public.site_links;
--
-- It should say 14.
--
-- Do NOT test with "select public.is_site_admin()" here. This editor is not
-- signed in as anybody, so it has no email to compare and will answer false
-- even when everything is right. The real test is signing in at /admin/.
