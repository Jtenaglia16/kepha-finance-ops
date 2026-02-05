from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from uuid import UUID

from app.config import get_settings
from app.db.repositories import qbo_repository, utc_now
from app.services.crypto import token_crypto
from app.services.qbo_client import qbo_client


class QBOService:
    def __init__(self) -> None:
        self.settings = get_settings()

    def save_oauth_tokens(self, firm_id: UUID, realm_id: str, token_payload: dict) -> None:
        expires_in = int(token_payload.get("expires_in", 0))
        issued_at = utc_now()

        qbo_repository.upsert_connection(
            firm_id=firm_id,
            realm_id=realm_id,
            access_token_enc=token_crypto.encrypt(token_payload["access_token"]),
            refresh_token_enc=token_crypto.encrypt(token_payload["refresh_token"]),
            access_token_expires_at=issued_at + timedelta(seconds=expires_in) if expires_in else None,
            refresh_token_issued_at=issued_at,
            environment=self.settings.qbo_environment,
        )

    def _get_valid_access_token(self, conn: dict) -> str:
        access_token = token_crypto.decrypt(conn["access_token_enc"])
        expires_at = conn.get("access_token_expires_at")

        if expires_at and expires_at > utc_now() + timedelta(minutes=1):
            return access_token

        refresh_token = token_crypto.decrypt(conn["refresh_token_enc"])
        refreshed = qbo_client.refresh_token(refresh_token)
        self.save_oauth_tokens(UUID(str(conn["firm_id"])), conn["realm_id"], refreshed)
        return refreshed["access_token"]

    def run_pnl_snapshot(self, firm_id: UUID | None = None, as_of_date: date | None = None) -> int:
        snapshot_date = as_of_date or (utc_now().date() - timedelta(days=1))
        connections = qbo_repository.list_active_connections(firm_id)

        processed = 0
        for conn in connections:
            access_token = self._get_valid_access_token(conn)
            report = qbo_client.fetch_profit_and_loss(
                realm_id=conn["realm_id"],
                access_token=access_token,
                as_of_date=snapshot_date,
            )
            rows = self._parse_pnl_rows(report)
            qbo_repository.upsert_pl_rows(UUID(str(conn["firm_id"])), snapshot_date, rows)
            processed += 1

        return processed

    def run_recent_transactions(self, firm_id: UUID | None = None, lookback_days: int = 30) -> int:
        start_date = utc_now().date() - timedelta(days=lookback_days)
        end_date = utc_now().date()
        connections = qbo_repository.list_active_connections(firm_id)

        processed = 0
        for conn in connections:
            access_token = self._get_valid_access_token(conn)
            report = qbo_client.fetch_transaction_list(
                realm_id=conn["realm_id"],
                access_token=access_token,
                start_date=start_date,
                end_date=end_date,
            )
            rows = self._parse_transaction_rows(report)
            qbo_repository.upsert_transactions(UUID(str(conn["firm_id"])), rows)
            processed += 1

        return processed

    def _parse_pnl_rows(self, payload: dict) -> list[tuple[str, Decimal]]:
        rows: list[tuple[str, Decimal]] = []

        def walk(row_list: list[dict], path: list[str]) -> None:
            for row in row_list:
                header = row.get("Header", {})
                header_text = ""
                if header.get("ColData"):
                    header_text = header["ColData"][0].get("value", "")

                next_path = [*path, header_text] if header_text else path

                if "Rows" in row and isinstance(row["Rows"], dict):
                    walk(row["Rows"].get("Row", []), next_path)

                summary = row.get("Summary", {})
                summary_cols = summary.get("ColData", [])
                if summary_cols:
                    account_name = " / ".join([p for p in next_path if p]) or summary_cols[0].get("value", "Unknown")
                    amount = self._to_decimal(summary_cols[-1].get("value"))
                    if amount is not None:
                        rows.append((account_name, amount))

        walk(payload.get("Rows", {}).get("Row", []), [])
        return rows

    def _parse_transaction_rows(self, payload: dict) -> list[dict]:
        parsed: list[dict] = []
        columns = payload.get("Columns", {}).get("Column", [])
        col_names = [c.get("ColTitle", f"col_{i}") for i, c in enumerate(columns)]

        for row in payload.get("Rows", {}).get("Row", []):
            data = row.get("ColData", [])
            item = {col_names[i]: data[i].get("value") for i in range(min(len(col_names), len(data)))}

            qbo_txn_id = item.get("Num") or item.get("Id") or item.get("Transaction Id")
            txn_date_raw = item.get("Date") or item.get("Txn Date")
            txn_type = item.get("Transaction Type") or item.get("Type") or "Unknown"
            amount = self._to_decimal(item.get("Amount") or item.get("Debit") or item.get("Credit") or "0")

            if not qbo_txn_id or not txn_date_raw or amount is None:
                continue

            txn_date = self._parse_date(txn_date_raw)
            if txn_date is None:
                continue

            parsed.append(
                {
                    "qbo_txn_id": str(qbo_txn_id),
                    "txn_date": txn_date,
                    "txn_type": txn_type,
                    "amount": amount,
                    "description": item.get("Memo/Description") or item.get("Memo") or item.get("Description"),
                    "raw_json": row,
                }
            )

        return parsed

    def _to_decimal(self, value: str | None) -> Decimal | None:
        if value is None:
            return None
        try:
            sanitized = value.replace(",", "").replace("$", "")
            return Decimal(sanitized)
        except (InvalidOperation, AttributeError):
            return None

    def _parse_date(self, value: str) -> date | None:
        try:
            return date.fromisoformat(value)
        except ValueError:
            return None


qbo_service = QBOService()
