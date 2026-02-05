create extension if not exists pgcrypto;

create table if not exists qbo_tokens (
  firm_id uuid primary key,
  realm_id text,
  access_token_encrypted text not null,
  refresh_token_encrypted text not null,
  access_token_expires_at timestamptz not null,
  refresh_token_expires_at timestamptz not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists qbo_oauth_states (
  state text primary key,
  firm_id uuid not null,
  expires_at timestamptz not null,
  used_at timestamptz,
  created_at timestamptz not null default now()
);

create table if not exists qbo_pl_snapshots (
  id uuid primary key default gen_random_uuid(),
  firm_id uuid not null,
  as_of_date date not null,
  account_path text not null,
  amount numeric(18,2) not null,
  currency text not null default 'USD',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint qbo_pl_snapshots_firm_id_as_of_date_account_path_key
    unique (firm_id, as_of_date, account_path)
);

create table if not exists qbo_transactions (
  id uuid primary key default gen_random_uuid(),
  firm_id uuid not null,
  qbo_txn_id text not null,
  txn_date date not null,
  account_path text,
  amount numeric(18,2) not null,
  currency text not null default 'USD',
  raw_json jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint qbo_transactions_firm_id_qbo_txn_id_key
    unique (firm_id, qbo_txn_id)
);

create index if not exists qbo_pl_snapshots_firm_id_as_of_date_idx
  on qbo_pl_snapshots (firm_id, as_of_date);

create index if not exists qbo_transactions_firm_id_txn_date_idx
  on qbo_transactions (firm_id, txn_date);
