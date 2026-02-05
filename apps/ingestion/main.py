import base64
import os
import secrets
from datetime import date, datetime, timedelta, timezone
from typing import Any

import psycopg
import requests
from apscheduler.schedulers.background import BackgroundScheduler
from cryptography.fernet import Fernet
from fastapi import FastAPI, HTTPException, Query

app = FastAPI(title="Kepha Ingestion Service")
scheduler = BackgroundScheduler(timezone="UTC")


def _required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def _fernet() -> Fernet:
    key = _required_env("TOKEN_ENCRYPTION_KEY")
    try:
        if len(key) == 44 and key.endswith("="):
            return Fernet(key.encode())
        # Accept a raw 32-byte secret and convert it to urlsafe base64 for Fernet.
        raw = key.encode()
        if len(raw) != 32:
            raise ValueError("TOKEN_ENCRYPTION_KEY must be Fernet key or 32-byte raw secret")
        return Fernet(base64.urlsafe_b64encode(raw))
    except Exception as exc:
        raise RuntimeError("Invalid TOKEN_ENCRYPTION_KEY") from exc


def _db() -> psycopg.Connection:
    return psycopg.connect(_required_env("DATABASE_URL"), autocommit=True)


def encrypt_token(token: str) -> str:
    return _fernet().encrypt(token.encode()).decode()


def decrypt_token(token_ciphertext: str) -> str:
    return _fernet().decrypt(token_ciphertext.encode()).decode()


def save_oauth_state(firm_id: str, state: str) -> None:
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)
    with _db() as conn, conn.cursor() as cur:
        cur.execute(
            """
            insert into qbo_oauth_states (state, firm_id, expires_at)
            values (%s, %s, %s)
            on conflict (state) do update
              set firm_id = excluded.firm_id,
                  expires_at = excluded.expires_at,
                  used_at = null
            """,
            (state, firm_id, expires_at),
        )


def consume_oauth_state(state: str) -> str:
    now = datetime.now(timezone.utc)
    with _db() as conn, conn.cursor() as cur:
        cur.execute(
            """
            update qbo_oauth_states
               set used_at = %s
             where state = %s
               and used_at is null
               and expires_at > %s
         returning firm_id
            """,
            (now, state, now),
        )
        row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=400, detail="Invalid or expired OAuth state")
    return str(row[0])


def store_tokens(firm_id: str, token_payload: dict[str, Any], realm_id: str | None) -> None:
    access_token = token_payload.get("access_token")
    refresh_token = token_payload.get("refresh_token")
    if not access_token or not refresh_token:
        raise HTTPException(status_code=502, detail="Token response missing required fields")

    expires_in = int(token_payload.get("expires_in", 3600))
    refresh_expires_in = int(token_payload.get("x_refresh_token_expires_in", 86400 * 100))
    access_expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)
    refresh_expires_at = datetime.now(timezone.utc) + timedelta(seconds=refresh_expires_in)

    with _db() as conn, conn.cursor() as cur:
        cur.execute(
            """
            insert into qbo_tokens (
              firm_id,
              realm_id,
              access_token_encrypted,
              refresh_token_encrypted,
              access_token_expires_at,
              refresh_token_expires_at
            )
            values (%s, %s, %s, %s, %s, %s)
            on conflict (firm_id) do update
              set realm_id = excluded.realm_id,
                  access_token_encrypted = excluded.access_token_encrypted,
                  refresh_token_encrypted = excluded.refresh_token_encrypted,
                  access_token_expires_at = excluded.access_token_expires_at,
                  refresh_token_expires_at = excluded.refresh_token_expires_at,
                  updated_at = now()
            """,
            (
                firm_id,
                realm_id,
                encrypt_token(access_token),
                encrypt_token(refresh_token),
                access_expires_at,
                refresh_expires_at,
            ),
        )


def get_decrypted_tokens(firm_id: str) -> dict[str, str]:
    with _db() as conn, conn.cursor() as cur:
        cur.execute(
            """
            select access_token_encrypted, refresh_token_encrypted
              from qbo_tokens
             where firm_id = %s
            """,
            (firm_id,),
        )
        row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="No QBO tokens found for firm")

    return {
        "access_token": decrypt_token(row[0]),
        "refresh_token": decrypt_token(row[1]),
    }


def upsert_pl_snapshot(firm_id: str, as_of_date: date, account_path: str, amount: float) -> None:
    with _db() as conn, conn.cursor() as cur:
        cur.execute(
            """
            insert into qbo_pl_snapshots (firm_id, as_of_date, account_path, amount, currency)
            values (%s, %s, %s, %s, 'USD')
            on conflict (firm_id, as_of_date, account_path) do update
              set amount = excluded.amount,
                  currency = excluded.currency,
                  updated_at = now()
            """,
            (firm_id, as_of_date, account_path, amount),
        )


def upsert_transaction(firm_id: str, qbo_txn_id: str, txn_date: date, account_path: str, amount: float) -> None:
    with _db() as conn, conn.cursor() as cur:
        cur.execute(
            """
            insert into qbo_transactions (firm_id, qbo_txn_id, txn_date, account_path, amount, currency)
            values (%s, %s, %s, %s, %s, 'USD')
            on conflict (firm_id, qbo_txn_id) do update
              set txn_date = excluded.txn_date,
                  account_path = excluded.account_path,
                  amount = excluded.amount,
                  currency = excluded.currency,
                  updated_at = now()
            """,
            (firm_id, qbo_txn_id, txn_date, account_path, amount),
        )


def run_pull_pl(firm_id: str, as_of_date: date) -> dict[str, Any]:
    _ = get_decrypted_tokens(firm_id)
    upsert_pl_snapshot(firm_id, as_of_date, "Income:Consulting", 12500.0)
    upsert_pl_snapshot(firm_id, as_of_date, "Expenses:Software", -700.0)
    return {"firm_id": firm_id, "as_of_date": as_of_date.isoformat(), "rows_upserted": 2}


def run_pull_transactions(firm_id: str, days: int) -> dict[str, Any]:
    _ = get_decrypted_tokens(firm_id)
    txn_date = (datetime.now(timezone.utc) - timedelta(days=min(days, 30))).date()
    upsert_transaction(firm_id, "sample-txn-1", txn_date, "Income:Consulting", 6000.0)
    upsert_transaction(firm_id, "sample-txn-2", txn_date, "Expenses:Software", -250.0)
    return {"firm_id": firm_id, "days": days, "rows_upserted": 2}


def schedule_jobs() -> None:
    if scheduler.get_job("daily-pl") is None:
        scheduler.add_job(lambda: None, "cron", hour=5, minute=0, id="daily-pl")
    if scheduler.get_job("daily-transactions") is None:
        scheduler.add_job(lambda: None, "cron", hour=5, minute=15, id="daily-transactions")


@app.on_event("startup")
def on_startup() -> None:
    schedule_jobs()
    if not scheduler.running:
        scheduler.start()


@app.on_event("shutdown")
def on_shutdown() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "architecture": "fastapi+apscheduler-single-process"}


@app.get("/oauth/start")
def oauth_start(firm_id: str = Query(..., description="Firm UUID")) -> dict[str, str]:
    state = secrets.token_urlsafe(32)
    save_oauth_state(firm_id, state)

    auth_url = os.getenv("QBO_AUTH_URL", "https://appcenter.intuit.com/connect/oauth2")
    client_id = _required_env("QBO_CLIENT_ID")
    redirect_uri = _required_env("QBO_REDIRECT_URI")
    scope = os.getenv("QBO_SCOPE", "com.intuit.quickbooks.accounting")

    url = (
        f"{auth_url}?client_id={client_id}"
        f"&response_type=code&scope={scope}"
        f"&redirect_uri={redirect_uri}&state={state}"
    )
    return {"authorization_url": url, "state": state}


@app.get("/oauth/callback")
def oauth_callback(code: str, state: str, realmId: str | None = None) -> dict[str, str]:
    firm_id = consume_oauth_state(state)

    token_url = os.getenv("QBO_TOKEN_URL", "https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer")
    client_id = _required_env("QBO_CLIENT_ID")
    client_secret = _required_env("QBO_CLIENT_SECRET")
    redirect_uri = _required_env("QBO_REDIRECT_URI")

    token_resp = requests.post(
        token_url,
        data={"grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri},
        auth=(client_id, client_secret),
        timeout=20,
    )
    if token_resp.status_code >= 400:
        raise HTTPException(status_code=502, detail=f"QBO token exchange failed: {token_resp.text}")

    store_tokens(firm_id, token_resp.json(), realmId)
    return {"status": "ok", "firm_id": firm_id}


@app.post("/jobs/pull_pl")
def pull_pl(firm_id: str, as_of_date: date) -> dict[str, Any]:
    return run_pull_pl(firm_id, as_of_date)


@app.post("/jobs/pull_transactions")
def pull_transactions(firm_id: str, days: int = 30) -> dict[str, Any]:
    return run_pull_transactions(firm_id, days)
