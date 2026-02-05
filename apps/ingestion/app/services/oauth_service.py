from urllib.parse import urlencode
from uuid import UUID

from app.config import get_settings
from app.services.state import create_state_token, parse_state_token


class OAuthService:
    def __init__(self) -> None:
        self.settings = get_settings()

    def build_authorize_url(self, firm_id: UUID) -> str:
        state = create_state_token(firm_id)
        query = urlencode(
            {
                "client_id": self.settings.qbo_client_id,
                "response_type": "code",
                "scope": self.settings.qbo_scopes,
                "redirect_uri": self.settings.qbo_redirect_uri,
                "state": state,
            }
        )
        return f"{self.settings.qbo_authorize_url}?{query}"

    def parse_firm_id_from_state(self, state: str) -> UUID:
        return parse_state_token(state)


oauth_service = OAuthService()
