from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from app.api.schemas import AdminLoginRequest, PortalLoginRequest
from app.core.security import (
    ADMIN_COOKIE_NAME,
    PORTAL_COOKIE_PREFIX,
    SESSION_MAX_AGE,
    create_admin_token,
    create_portal_token,
    verify_admin_credentials,
    verify_admin_token,
    verify_portal_token,
)
from app.db.database import get_db
from app.db.models import Client

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login")
def admin_login(payload: AdminLoginRequest, response: Response):
    if not verify_admin_credentials(payload.username, payload.password):
        raise HTTPException(status_code=401, detail="Invalid username or password.")
    token = create_admin_token(payload.username.strip())
    response.set_cookie(
        key=ADMIN_COOKIE_NAME,
        value=token,
        max_age=SESSION_MAX_AGE,
        httponly=True,
        samesite="lax",
    )
    return {"ok": True, "username": payload.username.strip()}


@router.post("/logout")
def admin_logout(response: Response):
    response.delete_cookie(ADMIN_COOKIE_NAME)
    return {"ok": True}


@router.get("/me")
def admin_me(request: Request):
    user = verify_admin_token(request.cookies.get(ADMIN_COOKIE_NAME))
    return {"authenticated": bool(user), "username": user}


@router.post("/portal/{slug}/login")
def portal_login(slug: str, payload: PortalLoginRequest, response: Response, db: Session = Depends(get_db)):
    client = db.query(Client).filter(Client.slug == slug).first()
    if not client:
        raise HTTPException(status_code=404, detail="Client portal not found.")
    if payload.passcode.strip().upper() != client.portal_passcode.strip().upper():
        raise HTTPException(status_code=401, detail="Incorrect portal access code.")

    token = create_portal_token(client.slug, client.id)
    response.set_cookie(
        key=f"{PORTAL_COOKIE_PREFIX}{client.slug}",
        value=token,
        max_age=SESSION_MAX_AGE,
        httponly=True,
        samesite="lax",
    )
    return {"ok": True, "client_name": client.name, "slug": client.slug}


@router.post("/portal/{slug}/logout")
def portal_logout(slug: str, response: Response):
    response.delete_cookie(f"{PORTAL_COOKIE_PREFIX}{slug}")
    return {"ok": True}


@router.get("/portal/{slug}/status")
def portal_status(slug: str, request: Request, db: Session = Depends(get_db)):
    client = db.query(Client).filter(Client.slug == slug).first()
    if not client:
        raise HTTPException(status_code=404, detail="Client portal not found.")
    is_admin = bool(verify_admin_token(request.cookies.get(ADMIN_COOKIE_NAME)))
    portal_cid = verify_portal_token(request.cookies.get(f"{PORTAL_COOKIE_PREFIX}{slug}"), slug)
    return {
        "exists": True,
        "client_name": client.name,
        "industry": client.industry,
        "city": client.city,
        "authenticated": is_admin or (portal_cid == client.id),
    }
