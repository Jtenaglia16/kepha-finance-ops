-- 002_seed_default_firm.sql
-- Seed one default firm for single-firm launch.

insert into public.firms (name)
select 'Default Firm'
where not exists (
  select 1 from public.firms where name = 'Default Firm'
);
