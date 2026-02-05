from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import RedirectResponse

from app.services.oauth_service import oauth_service
from app.services.qbo_client import qbo_client
from app.services.qbo_service import qbo_service

router = APIRouter(prefix="/auth/qbo", tags=["auth"])


@router.get("/start")
def start_qbo_auth(firm_id: str = Query(..., description="Firm UUID")) -> RedirectResponse:
    try:
        firm_uuid = UUID(firm_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="firm_id must be a valid UUID") from exc

    authorization_url = oauth_service.build_authorize_url(firm_uuid)
    return RedirectResponse(url=authorization_url)


@router.get("/callback")
def qbo_callback(code: str, state: str, realmId: str | None = None) -> RedirectResponse:
    if not realmId:
        raise HTTPException(status_code=400, detail="realmId missing from callback")

    firm_id = oauth_service.parse_firm_id_from_state(state)
    token_payload = qbo_client.exchange_code(code)
    qbo_service.save_oauth_tokens(firm_id=firm_id, realm_id=realmId, token_payload=token_payload)

    return RedirectResponse(url=f"/health?qbo_connected=true&firm_id={firm_id}")
