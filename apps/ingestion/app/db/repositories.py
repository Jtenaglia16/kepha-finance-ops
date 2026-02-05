from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import UUID

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.db.client import db


class QBORepository:
    def upsert_connection(
        self,
        firm_id: UUID,
        realm_id: str,
        access_token_enc: str,
        refresh_token_enc: str,
        access_token_expires_at: datetime | None,
        refresh_token_issued_at: datetime | None,
        environment: str,
    ) -> None:
        with db.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.qbo_connections (
                    firm_id,
                    realm_id,
                    access_token_enc,
                    refresh_token_enc,
                    access_token_expires_at,
                    refresh_token_issued_at,
                    environment,
                    updated_at
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,now())
                ON CONFLICT (firm_id)
                DO UPDATE SET
                    realm_id = EXCLUDED.realm_id,
                    access_token_enc = EXCLUDED.access_token_enc,
                    refresh_token_enc = EXCLUDED.refresh_token_enc,
                    access_token_expires_at = EXCLUDED.access_token_expires_at,
                    refresh_token_issued_at = EXCLUDED.refresh_token_issued_at,
                    environment = EXCLUDED.environment,
                    status = 'active',
                    updated_at = now();
                """,
                (
                    firm_id,
                    realm_id,
                    access_token_enc,
                    refresh_token_enc,
                    access_token_expires_at,
                    refresh_token_issued_at,
                    environment,
                ),
            )

    def list_active_connections(self, firm_id: UUID | None = None) -> list[dict]:
        query = """
            SELECT *
            FROM public.qbo_connections
            WHERE status = 'active'
        """
        params: tuple = ()
        if firm_id:
            query += " AND firm_id = %s"
            params = (firm_id,)
        query += " ORDER BY created_at ASC"

        with db.cursor() as cur:
            cur.row_factory = dict_row
            cur.execute(query, params)
            return list(cur.fetchall())

    def upsert_pl_rows(self, firm_id: UUID, as_of_date: date, rows: list[tuple[str, Decimal]]) -> None:
        with db.cursor() as cur:
            for account_path, amount in rows:
                cur.execute(
                    """
                    INSERT INTO public.qbo_pl_snapshots (
                        firm_id,
                        as_of_date,
                        account_path,
                        amount
                    ) VALUES (%s,%s,%s,%s)
                    ON CONFLICT (firm_id, as_of_date, account_path)
                    DO UPDATE SET amount = EXCLUDED.amount;
                    """,
                    (firm_id, as_of_date, account_path, amount),
                )

    def upsert_transactions(self, firm_id: UUID, rows: list[dict]) -> None:
        with db.cursor() as cur:
            for row in rows:
                cur.execute(
                    """
                    INSERT INTO public.qbo_transactions (
                        firm_id,
                        qbo_txn_id,
                        txn_date,
                        txn_type,
                        amount,
                        description,
                        raw_json
                    ) VALUES (%s,%s,%s,%s,%s,%s,%s)
                    ON CONFLICT (firm_id, qbo_txn_id)
                    DO UPDATE SET
                        txn_date = EXCLUDED.txn_date,
                        txn_type = EXCLUDED.txn_type,
                        amount = EXCLUDED.amount,
                        description = EXCLUDED.description,
                        raw_json = EXCLUDED.raw_json;
                    """,
                    (
                        firm_id,
                        row["qbo_txn_id"],
                        row["txn_date"],
                        row["txn_type"],
                        row["amount"],
                        row.get("description"),
                        Jsonb(row["raw_json"]),
                    ),
                )


qbo_repository = QBORepository()


def utc_now() -> datetime:
    return datetime.now(timezone.utc)
