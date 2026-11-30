import hmac
import secrets
from typing import Optional
from fastapi import Request, HTTPException, status
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

from app.core.config import settings

ADMIN_COOKIE_NAME = "relay_admin_session"
PORTAL_COOKIE_PREFIX = "relay_portal_"
SESSION_MAX_AGE = 60 * 60 * 24 * 14  # 14 days

_serializer = URLSafeTimedSerializer(settings.SESSION_SECRET, salt="relay-auth-v1")


def create_admin_token(username: str) -> str:
    return _serializer.dumps({"role": "admin", "sub": username})


def verify_admin_token(token: Optional[str]) -> Optional[str]:
    if not token:
        return None
    try:
        data = _serializer.loads(token, max_age=SESSION_MAX_AGE)
        if data.get("role") == "admin":
            return data.get("sub")
    except (BadSignature, SignatureExpired):
        return None
    return None


def verify_admin_credentials(username: str, password: str) -> bool:
    u_ok = hmac.compare_digest(username.strip(), settings.ADMIN_USERNAME)
    p_ok = hmac.compare_digest(password, settings.ADMIN_PASSWORD)
    return u_ok and p_ok


def require_admin(request: Request) -> str:
    token = request.cookies.get(ADMIN_COOKIE_NAME)
    if not token:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:].strip()
    user = verify_admin_token(token)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Admin authentication required.",
        )
    return user


def create_portal_token(client_slug: str, client_id: int) -> str:
    return _serializer.dumps({"role": "portal", "slug": client_slug, "client_id": client_id})


def verify_portal_token(token: Optional[str], expected_slug: str) -> Optional[int]:
    if not token:
        return None
    try:
        data = _serializer.loads(token, max_age=SESSION_MAX_AGE)
        if data.get("role") == "portal" and data.get("slug") == expected_slug:
            return int(data.get("client_id"))
    except (BadSignature, SignatureExpired, ValueError, TypeError):
        return None
    return None


def generate_passcode(length: int = 6) -> str:
    alphabet = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
    return "".join(secrets.choice(alphabet) for _ in range(length))
