-- QBO ingestion tables
CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS public.qbo_connections (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  firm_id uuid NOT NULL REFERENCES public.firms(id),
  realm_id text NOT NULL,
  access_token_enc text NOT NULL,
  refresh_token_enc text NOT NULL,
  access_token_expires_at timestamptz NULL,
  refresh_token_issued_at timestamptz NULL,
  environment text NOT NULL DEFAULT 'sandbox',
  status text NOT NULL DEFAULT 'active',
  created_at timestamptz DEFAULT now(),
  updated_at timestamptz DEFAULT now(),
  UNIQUE (firm_id)
);

CREATE TABLE IF NOT EXISTS public.qbo_pl_snapshots (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  firm_id uuid NOT NULL REFERENCES public.firms(id),
  as_of_date date NOT NULL,
  account_path text NOT NULL,
  amount numeric(12,2) NOT NULL,
  created_at timestamptz DEFAULT now(),
  UNIQUE (firm_id, as_of_date, account_path)
);

CREATE TABLE IF NOT EXISTS public.qbo_transactions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  firm_id uuid NOT NULL REFERENCES public.firms(id),
  qbo_txn_id text NOT NULL,
  txn_date date NOT NULL,
  txn_type text NOT NULL,
  amount numeric(12,2) NOT NULL,
  description text NULL,
  raw_json jsonb NOT NULL,
  created_at timestamptz DEFAULT now(),
  UNIQUE (firm_id, qbo_txn_id)
);

CREATE INDEX IF NOT EXISTS idx_qbo_pl_snapshots_firm_date
  ON public.qbo_pl_snapshots (firm_id, as_of_date DESC);

CREATE INDEX IF NOT EXISTS idx_qbo_transactions_firm_date
  ON public.qbo_transactions (firm_id, txn_date DESC);
