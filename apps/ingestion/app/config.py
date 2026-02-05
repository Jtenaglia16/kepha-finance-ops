from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Kepha Ingestion Service"
    app_env: str = "dev"
    log_level: str = "INFO"

    database_url: str = Field(..., alias="DATABASE_URL")

    qbo_client_id: str = Field(..., alias="QBO_CLIENT_ID")
    qbo_client_secret: str = Field(..., alias="QBO_CLIENT_SECRET")
    qbo_redirect_uri: str = Field(..., alias="QBO_REDIRECT_URI")
    qbo_environment: str = Field(default="sandbox", alias="QBO_ENVIRONMENT")
    qbo_scopes: str = Field(default="com.intuit.quickbooks.accounting")

    token_encryption_key: str = Field(..., alias="TOKEN_ENCRYPTION_KEY")
    oauth_state_secret: str = Field(..., alias="OAUTH_STATE_SECRET")

    scheduler_enabled: bool = Field(default=True, alias="SCHEDULER_ENABLED")
    txn_lookback_days: int = Field(default=30, alias="TXN_LOOKBACK_DAYS")

    @property
    def qbo_base_url(self) -> str:
        if self.qbo_environment == "production":
            return "https://quickbooks.api.intuit.com"
        return "https://sandbox-quickbooks.api.intuit.com"

    @property
    def qbo_authorize_url(self) -> str:
        return "https://appcenter.intuit.com/connect/oauth2"

    @property
    def qbo_token_url(self) -> str:
        return "https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
