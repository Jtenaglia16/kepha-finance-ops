-- 001_init_cost_ar.sql
-- Cost AR MVP schema, constraints, functions, and reporting views.

create extension if not exists pgcrypto;

create type public.cost_ar_source as enum (
  'onemain',
  'chase',
  'citi',
  'trak',
  'wells',
  'other'
);

create type public.cost_ar_metric_type as enum (
  'billed',
  'received',
  'outstanding',
  'adjustment'
);

create table public.firms (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  created_at timestamptz not null default now()
);

create table public.cost_ar_entries (
  id uuid primary key default gen_random_uuid(),
  firm_id uuid not null references public.firms(id) on delete cascade,
  week_ending date not null,
  source public.cost_ar_source not null,
  metric_type public.cost_ar_metric_type not null,
  amount numeric(12,2) not null default 0,
  notes text,
  created_by uuid,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint cost_ar_entries_week_ending_is_friday check (extract(dow from week_ending) = 5),
  constraint cost_ar_entries_amount_non_negative check (amount >= 0),
  constraint cost_ar_entries_unique_row unique (firm_id, week_ending, source, metric_type)
);

create index cost_ar_entries_firm_week_idx
  on public.cost_ar_entries (firm_id, week_ending);

create index cost_ar_entries_firm_source_idx
  on public.cost_ar_entries (firm_id, source);

create index cost_ar_entries_week_ending_idx
  on public.cost_ar_entries (week_ending);

create or replace function public.set_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at := now();
  return new;
end;
$$;

create trigger trg_cost_ar_entries_set_updated_at
before update on public.cost_ar_entries
for each row
execute function public.set_updated_at();

create or replace function public.friday_week_ending(d date)
returns date
language sql
immutable
as $$
  select (d + ((5 - extract(dow from d)::int + 7) % 7))::date;
$$;

create or replace function public.upsert_cost_ar_week_sheet(
  p_firm_id uuid,
  p_week_ending date,
  p_entries jsonb,
  p_created_by uuid default null
)
returns void
language plpgsql
as $$
begin
  if extract(dow from p_week_ending) <> 5 then
    raise exception 'p_week_ending (%) must be a Friday', p_week_ending
      using errcode = '22023';
  end if;

  if p_entries is null or jsonb_typeof(p_entries) <> 'array' then
    raise exception 'p_entries must be a JSON array'
      using errcode = '22023';
  end if;

  if exists (
    select 1
    from jsonb_array_elements(p_entries) as e(entry)
    where not (entry ? 'source')
       or not (entry ? 'metric_type')
       or not (entry ? 'amount')
  ) then
    raise exception 'Each entry must include source, metric_type, and amount'
      using errcode = '22023';
  end if;

  insert into public.cost_ar_entries (
    firm_id,
    week_ending,
    source,
    metric_type,
    amount,
    notes,
    created_by
  )
  select
    p_firm_id,
    p_week_ending,
    (entry ->> 'source')::public.cost_ar_source,
    (entry ->> 'metric_type')::public.cost_ar_metric_type,
    (entry ->> 'amount')::numeric(12,2),
    nullif(entry ->> 'notes', ''),
    p_created_by
  from jsonb_array_elements(p_entries) as e(entry)
  on conflict (firm_id, week_ending, source, metric_type)
  do update
  set
    amount = excluded.amount,
    notes = excluded.notes,
    created_by = coalesce(excluded.created_by, public.cost_ar_entries.created_by),
    updated_at = now();
end;
$$;

create or replace view public.vw_cost_ar_weekly_totals_by_source as
select
  firm_id,
  week_ending,
  source,
  sum(amount) filter (where metric_type = 'billed')::numeric(12,2) as billed,
  sum(amount) filter (where metric_type = 'received')::numeric(12,2) as received,
  sum(amount) filter (where metric_type = 'outstanding')::numeric(12,2) as outstanding,
  sum(amount) filter (where metric_type = 'adjustment')::numeric(12,2) as adjustment,
  sum(amount)::numeric(12,2) as total_all_metrics
from public.cost_ar_entries
group by firm_id, week_ending, source;

create or replace view public.vw_cost_ar_12week_trend as
select
  e.firm_id,
  e.week_ending,
  e.source,
  e.metric_type,
  sum(e.amount)::numeric(12,2) as amount
from public.cost_ar_entries e
where e.week_ending >= (public.friday_week_ending(current_date) - interval '11 weeks')::date
  and e.week_ending <= public.friday_week_ending(current_date)
group by e.firm_id, e.week_ending, e.source, e.metric_type;

create or replace view public.vw_cost_ar_mtd_totals as
select
  e.firm_id,
  date_trunc('month', current_date)::date as month_start,
  e.source,
  sum(e.amount) filter (where e.metric_type = 'received')::numeric(12,2) as received_mtd,
  sum(e.amount) filter (where e.metric_type = 'billed')::numeric(12,2) as billed_mtd,
  sum(e.amount) filter (where e.metric_type = 'outstanding')::numeric(12,2) as outstanding_mtd,
  sum(e.amount) filter (where e.metric_type = 'adjustment')::numeric(12,2) as adjustment_mtd
from public.cost_ar_entries e
where e.week_ending >= date_trunc('month', current_date)::date
  and e.week_ending <= public.friday_week_ending(current_date)
group by e.firm_id, e.source;
