import time
from typing import Any, Dict

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.schemas import SettingsUpdateRequest
from app.core.config import settings
from app.core.security import require_admin
from app.db.database import get_db
from app.db.models import AppSetting, SmtpAccount
from app.services.gemini_client import health_check_gemini

router = APIRouter(tags=["system"])


@router.get("/healthz")
def healthz(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"status": "ok", "service": "relay"}
    except Exception as exc:
        return {"status": "degraded", "error": str(exc)}


@router.get("/api/system/diagnostics")
async def system_diagnostics(_admin: str = Depends(require_admin), db: Session = Depends(get_db)):
    t0 = time.perf_counter()
    db_ok = True
    db_detail = "Connected"
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        db_ok = False
        db_detail = str(exc)
    db_latency = round((time.perf_counter() - t0) * 1000)

    gemini = await health_check_gemini()
    apify_row = db.query(AppSetting).filter(AppSetting.key == "apify_token").first()
    apify_active = bool((apify_row.value if apify_row else "") or settings.APIFY_API_TOKEN)

    smtp_count = db.query(SmtpAccount).count()
    agency_name_row = db.query(AppSetting).filter(AppSetting.key == "agency_name").first()

    return {
        "database": {
            "ok": db_ok,
            "engine": "Supabase PostgreSQL" if "postgresql" in settings.normalized_database_url else "SQLite",
            "latency_ms": db_latency,
            "detail": db_detail,
        },
        "gemini": gemini,
        "apify": {
            "configured": apify_active,
            "fallback": "Free Web + OpenStreetMap Crawler (Always Active)",
        },
        "tts": {
            "ok": True,
            "engine": "Microsoft Edge Neural Voices ($0)",
        },
        "smtp_accounts": smtp_count,
        "settings": {
            "agency_name": agency_name_row.value if agency_name_row and agency_name_row.value else "Relay",
            "apify_token_masked": "••••" + ((apify_row.value if apify_row else settings.APIFY_API_TOKEN)[-6:])
            if apify_active
            else "",
        },
    }


@router.post("/api/system/settings")
def update_system_settings(
    payload: SettingsUpdateRequest,
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    pairs: Dict[str, Any] = {}
    if payload.apify_token is not None:
        pairs["apify_token"] = payload.apify_token.strip()
    if payload.agency_name is not None:
        pairs["agency_name"] = payload.agency_name.strip()
    if payload.default_webhook is not None:
        pairs["default_webhook"] = payload.default_webhook.strip()

    for k, v in pairs.items():
        row = db.query(AppSetting).filter(AppSetting.key == k).first()
        if row:
            row.value = v
        else:
            db.add(AppSetting(key=k, value=v))
    db.commit()
    return {"ok": True}
