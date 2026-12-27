-- Your current 14 entries, so the table starts where the page is today.
-- Run after portfolio-setup.sql and after adding yourself to site_admins.
-- Safe to run twice: it clears the table first.

delete from public.site_links;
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
