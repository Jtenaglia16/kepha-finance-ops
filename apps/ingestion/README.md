# Ingestion Service (Easy Architecture)

This service is intentionally **single-process**:
- FastAPI HTTP API
- APScheduler background scheduler
- No Celery
- No Redis

## 1) Local setup

```bash
cd /workspace/kepha-finance-ops/apps/ingestion
python -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install fastapi uvicorn[standard] apscheduler cryptography psycopg[binary] requests
```

## 2) Required environment variables

```bash
export DATABASE_URL='postgresql://postgres:postgres@localhost:54322/postgres'
export TOKEN_ENCRYPTION_KEY='REPLACE_WITH_FERNET_KEY'
export QBO_CLIENT_ID='YOUR_QBO_CLIENT_ID'
export QBO_CLIENT_SECRET='YOUR_QBO_CLIENT_SECRET'
export QBO_REDIRECT_URI='http://127.0.0.1:8000/oauth/callback'
# optional
export QBO_SCOPE='com.intuit.quickbooks.accounting'
```

Generate a Fernet key:

```bash
python - <<'PY'
from cryptography.fernet import Fernet
print(Fernet.generate_key().decode())
PY
```

## 3) Apply migration for QBO tables

From repo root:

```bash
psql "$DATABASE_URL" -f supabase/migrations/003_qbo_tables.sql
```

## 4) Run the service

From repo root:

```bash
uvicorn apps.ingestion.main:app --reload --port 8000
```

## 5) Test OAuth flow

1. Start OAuth:
   ```bash
   curl "http://127.0.0.1:8000/oauth/start?firm_id=11111111-1111-1111-1111-111111111111"
   ```
2. Copy `authorization_url` from response and open it in browser.
3. Approve in Intuit; Intuit redirects to `/oauth/callback?code=...&state=...&realmId=...`.
4. Confirm callback returns `{"status":"ok","firm_id":"..."}`.
5. Verify token encryption at rest:
   ```bash
   psql "$DATABASE_URL" -c "select firm_id, access_token_encrypted, refresh_token_encrypted from qbo_tokens;"
   ```
   Tokens should be encrypted ciphertext, not plaintext.

## 6) Test manual jobs

P&L snapshot pull:

```bash
curl -X POST "http://127.0.0.1:8000/jobs/pull_pl?firm_id=11111111-1111-1111-1111-111111111111&as_of_date=2026-01-31"
```

Transactions pull:

```bash
curl -X POST "http://127.0.0.1:8000/jobs/pull_transactions?firm_id=11111111-1111-1111-1111-111111111111&days=30"
```

Confirm idempotent upserts:

```bash
psql "$DATABASE_URL" -c "select firm_id, as_of_date, account_path, count(*) from qbo_pl_snapshots group by 1,2,3 having count(*) > 1;"
psql "$DATABASE_URL" -c "select firm_id, qbo_txn_id, count(*) from qbo_transactions group by 1,2 having count(*) > 1;"
```

Both queries should return **0 rows**.
