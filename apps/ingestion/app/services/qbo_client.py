from datetime import date
from typing import Any

import httpx

from app.config import get_settings


class QBOClient:
    def __init__(self) -> None:
        self.settings = get_settings()

    def exchange_code(self, code: str) -> dict[str, Any]:
        return self._token_request(
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": self.settings.qbo_redirect_uri,
            }
        )

    def refresh_token(self, refresh_token: str) -> dict[str, Any]:
        return self._token_request(
            data={
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
            }
        )

    def _token_request(self, data: dict[str, str]) -> dict[str, Any]:
        with httpx.Client(timeout=30.0) as client:
            response = client.post(
                self.settings.qbo_token_url,
                data=data,
                auth=(self.settings.qbo_client_id, self.settings.qbo_client_secret),
                headers={"Accept": "application/json"},
            )
        response.raise_for_status()
        return response.json()

    def fetch_profit_and_loss(
        self,
        realm_id: str,
        access_token: str,
        as_of_date: date,
    ) -> dict[str, Any]:
        url = f"{self.settings.qbo_base_url}/v3/company/{realm_id}/reports/ProfitAndLoss"
        params = {
            "start_date": as_of_date.isoformat(),
            "end_date": as_of_date.isoformat(),
            "accounting_method": "Accrual",
        }
        return self._api_get(url, access_token, params)

    def fetch_transaction_list(
        self,
        realm_id: str,
        access_token: str,
        start_date: date,
        end_date: date,
    ) -> dict[str, Any]:
        url = f"{self.settings.qbo_base_url}/v3/company/{realm_id}/reports/TransactionList"
        params = {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
        }
        return self._api_get(url, access_token, params)

    def _api_get(self, url: str, access_token: str, params: dict[str, str]) -> dict[str, Any]:
        with httpx.Client(timeout=60.0) as client:
            response = client.get(
                url,
                params=params,
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Accept": "application/json",
                },
            )
        response.raise_for_status()
        return response.json()


qbo_client = QBOClient()
