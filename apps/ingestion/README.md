# Ingestion Service

Production-ready FastAPI scaffold for QuickBooks Online OAuth and scheduled data ingestion into Supabase Postgres.

## Features

- OAuth2 connect flow endpoints:
  - `GET /auth/qbo/start?firm_id=<uuid>` (redirects to Intuit auth URL)
  - `GET /auth/qbo/callback` (exchanges code, stores encrypted tokens)
- Encrypted token storage with Fernet (`TOKEN_ENCRYPTION_KEY`)
- Scheduled jobs via APScheduler:
  - Daily P&L snapshot
  - Daily recent transactions pull
- Manual trigger endpoints:
  - `POST /jobs/run-pnl`
  - `POST /jobs/run-transactions`
- Idempotent writes using Postgres `ON CONFLICT ... DO UPDATE`

## Run

### Install dependencies

```bash
cd apps/ingestion
poetry install
```

### Start API server

```bash
cd apps/ingestion
poetry run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Trigger jobs locally

```bash
curl -X POST http://localhost:8000/jobs/run-pnl \
  -H 'Content-Type: application/json' \
  -d '{}'

curl -X POST http://localhost:8000/jobs/run-transactions \
  -H 'Content-Type: application/json' \
  -d '{"lookback_days": 30}'
```
