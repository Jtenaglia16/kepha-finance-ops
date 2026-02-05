from fastapi import APIRouter

from app.models.schemas import JobResult, TriggerPnlRequest, TriggerTransactionsRequest
from app.services.qbo_service import qbo_service

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.post("/run-pnl", response_model=JobResult)
def run_pnl_job(payload: TriggerPnlRequest) -> JobResult:
    processed = qbo_service.run_pnl_snapshot(firm_id=payload.firm_id, as_of_date=payload.as_of_date)
    return JobResult(message="P&L snapshot ingestion completed", processed_firms=processed)


@router.post("/run-transactions", response_model=JobResult)
def run_transactions_job(payload: TriggerTransactionsRequest) -> JobResult:
    processed = qbo_service.run_recent_transactions(
        firm_id=payload.firm_id,
        lookback_days=payload.lookback_days,
    )
    return JobResult(message="Transactions ingestion completed", processed_firms=processed)
