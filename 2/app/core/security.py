import hmac
import time
import base64
import hashlib
from typing import Optional
from fastapi import Request, HTTPException, status

from app.core.config import settings

SESSION_COOKIE_NAME = "rankai_session"
SESSION_TTL_SECONDS = 60 * 60 * 24 * 7  # 7 days


def _sign(payload: str) -> str:
    sig = hmac.new(
        settings.SESSION_SECRET.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return sig


def create_session_token(username: str) -> str:
    exp = int(time.time()) + SESSION_TTL_SECONDS
    payload = f"{username}:{exp}"
    sig = _sign(payload)
    raw = f"{payload}:{sig}".encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("utf-8")


def verify_session_token(token: Optional[str]) -> Optional[str]:
    if not token:
        return None
    try:
        decoded = base64.urlsafe_b64decode(token.encode("utf-8")).decode("utf-8")
        username, exp_str, sig = decoded.rsplit(":", 2)
        if int(exp_str) < int(time.time()):
            return None
        expected = _sign(f"{username}:{exp_str}")
        if not hmac.compare_digest(sig, expected):
            return None
        return username
    except Exception:
        return None


def verify_credentials(username: str, password: str) -> bool:
    return hmac.compare_digest(username.strip(), settings.ADMIN_USERNAME) and hmac.compare_digest(
        password, settings.ADMIN_PASSWORD
    )


def get_current_admin(request: Request) -> Optional[str]:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    return verify_session_token(token)


def require_admin(request: Request) -> str:
    user = get_current_admin(request)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Admin authentication required.",
        )
    return user
