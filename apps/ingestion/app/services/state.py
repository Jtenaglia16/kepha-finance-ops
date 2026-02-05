import base64
import hashlib
import hmac
import json
import time
from uuid import UUID

from fastapi import HTTPException

from app.config import get_settings


def _sign(payload: bytes) -> str:
    secret = get_settings().oauth_state_secret.encode()
    return hmac.new(secret, payload, hashlib.sha256).hexdigest()


def create_state_token(firm_id: UUID, ttl_seconds: int = 900) -> str:
    data = {
        "firm_id": str(firm_id),
        "exp": int(time.time()) + ttl_seconds,
    }
    payload = json.dumps(data, separators=(",", ":")).encode()
    signature = _sign(payload).encode()
    token_bytes = base64.urlsafe_b64encode(payload + b"." + signature)
    return token_bytes.decode()


def parse_state_token(token: str) -> UUID:
    try:
        decoded = base64.urlsafe_b64decode(token.encode())
        payload, signature = decoded.rsplit(b".", 1)
        expected = _sign(payload).encode()
        if not hmac.compare_digest(signature, expected):
            raise ValueError("state signature mismatch")

        data = json.loads(payload.decode())
        if data["exp"] < int(time.time()):
            raise ValueError("state token expired")
        return UUID(data["firm_id"])
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid or expired state") from exc
