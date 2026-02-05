from datetime import date
from uuid import UUID

from pydantic import BaseModel, Field


class OAuthStartResponse(BaseModel):
    authorization_url: str


class QBOConnection(BaseModel):
    firm_id: UUID
    realm_id: str
    environment: str
    status: str


class TriggerPnlRequest(BaseModel):
    firm_id: UUID | None = None
    as_of_date: date | None = None


class TriggerTransactionsRequest(BaseModel):
    firm_id: UUID | None = None
    lookback_days: int = Field(default=30, ge=1, le=365)


class JobResult(BaseModel):
    message: str
    processed_firms: int
