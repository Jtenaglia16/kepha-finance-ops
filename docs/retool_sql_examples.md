# Retool SQL Examples for Cost AR MVP

## 1) Get default firm_id
```sql
select id, name, created_at
from public.firms
where name = 'Default Firm'
order by created_at
limit 1;
```

## 2) Get week sheet rows for a given week_ending
```sql
select
  id,
  firm_id,
  week_ending,
  source,
  metric_type,
  amount,
  notes,
  created_by,
  created_at,
  updated_at
from public.cost_ar_entries
where firm_id = {{ firmId }}::uuid
  and week_ending = {{ weekEnding }}::date
order by source, metric_type;
```

## 3) Call upsert_cost_ar_week_sheet with JSON payload from Retool
```sql
select public.upsert_cost_ar_week_sheet(
  {{ firmId }}::uuid,
  {{ weekEnding }}::date,
  {{ entriesJson }}::jsonb,
  {{ currentUserId || null }}::uuid
);
```

### Example `entriesJson`
```json
[
  {"source":"onemain","metric_type":"billed","amount":12000.00,"notes":"weekly upload"},
  {"source":"onemain","metric_type":"received","amount":9000.00},
  {"source":"chase","metric_type":"outstanding","amount":4500.50,"notes":"carryover"}
]
```

## 4) Read weekly totals by source
```sql
select *
from public.vw_cost_ar_weekly_totals_by_source
where firm_id = {{ firmId }}::uuid
  and week_ending = {{ weekEnding }}::date
order by source;
```

## 5) Read 12-week trend
```sql
select *
from public.vw_cost_ar_12week_trend
where firm_id = {{ firmId }}::uuid
order by week_ending, source, metric_type;
```

## 6) Read month-to-date totals
```sql
select *
from public.vw_cost_ar_mtd_totals
where firm_id = {{ firmId }}::uuid
order by source;
```
