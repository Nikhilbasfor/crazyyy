import json
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.schemas import ClientCreate, ClientUpdate, PortalKnowledgeUpdate
from app.core.security import (
    ADMIN_COOKIE_NAME,
    PORTAL_COOKIE_PREFIX,
    generate_passcode,
    require_admin,
    verify_admin_token,
    verify_portal_token,
)
from app.db.database import get_db
from app.db.models import CallLog, Campaign, Client, Lead, SmtpAccount

router = APIRouter(tags=["clients"])


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug[:80] or "client"


def _serialize_client(client: Client, db: Session, include_secrets: bool = True) -> Dict[str, Any]:
    leads_total = db.query(func.count(Lead.id)).filter(Lead.client_id == client.id).scalar() or 0
    emails_sent = (
        db.query(func.count(Lead.id))
        .filter(Lead.client_id == client.id, Lead.email_status.in_(["sent", "replied"]))
        .scalar()
        or 0
    )
    replies = (
        db.query(func.count(Lead.id))
        .filter(Lead.client_id == client.id, Lead.email_status == "replied")
        .scalar()
        or 0
    )
    calls_total = db.query(func.count(CallLog.id)).filter(CallLog.client_id == client.id).scalar() or 0
    calls_booked = (
        db.query(func.count(CallLog.id))
        .filter(CallLog.client_id == client.id, CallLog.outcome.in_(["booked", "qualified"]))
        .scalar()
        or 0
    )

    data = {
        "id": client.id,
        "name": client.name,
        "slug": client.slug,
        "industry": client.industry,
        "city": client.city,
        "website": client.website,
        "owner_name": client.owner_name,
        "owner_email": client.owner_email,
        "forwarding_phone": client.forwarding_phone,
        "twilio_number": client.twilio_number,
        "monthly_retainer": client.monthly_retainer,
        "currency": client.currency,
        "voice_enabled": client.voice_enabled,
        "ai_persona_name": client.ai_persona_name,
        "ai_voice_id": client.ai_voice_id,
        "greeting_message": client.greeting_message,
        "business_hours": client.business_hours,
        "services_knowledge": client.services_knowledge,
        "booking_link": client.booking_link,
        "outbound_offer": client.outbound_offer,
        "sender_signature": client.sender_signature,
        "status": client.status,
        "created_at": client.created_at.isoformat() if client.created_at else None,
        "metrics": {
            "leads_total": leads_total,
            "emails_sent": emails_sent,
            "replies": replies,
            "calls_total": calls_total,
            "calls_booked": calls_booked,
        },
    }
    if include_secrets:
        data["portal_passcode"] = client.portal_passcode
        data["notification_webhook"] = client.notification_webhook
    return data


@router.get("/api/overview")
def get_agency_overview(
    client_id: Optional[int] = None,
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    client_q = db.query(Client)
    lead_q = db.query(Lead)
    call_q = db.query(CallLog)
    if client_id:
        client_q = client_q.filter(Client.id == client_id)
        lead_q = lead_q.filter(Lead.client_id == client_id)
        call_q = call_q.filter(CallLog.client_id == client_id)

    clients = client_q.all()
    mrr = sum(c.monthly_retainer or 0.0 for c in clients if c.status == "active")

    total_leads = lead_q.count()
    emails_with_addr = lead_q.filter(Lead.email != "").count()
    emails_sent = lead_q.filter(Lead.email_status.in_(["sent", "replied"])).count()
    emails_replied = lead_q.filter(Lead.email_status == "replied").count()

    total_calls = call_q.count()
    booked_calls = call_q.filter(CallLog.outcome.in_(["booked", "qualified"])).count()
    smtp_count = db.query(func.count(SmtpAccount.id)).scalar() or 0

    # Real 14-day activity time series for charts
    today = datetime.now(timezone.utc).date()
    days = [today - timedelta(days=i) for i in range(13, -1, -1)]
    series_map = {
        d.isoformat(): {"date": d.strftime("%b %d"), "iso": d.isoformat(), "leads": 0, "sent": 0, "calls": 0}
        for d in days
    }
    cutoff = datetime.combine(days[0], datetime.min.time(), tzinfo=timezone.utc)

    for l in lead_q.filter(Lead.created_at >= cutoff).all():
        if l.created_at:
            key = l.created_at.date().isoformat()
            if key in series_map:
                series_map[key]["leads"] += 1
        if l.sent_at:
            s_key = l.sent_at.date().isoformat()
            if s_key in series_map:
                series_map[s_key]["sent"] += 1

    for c in call_q.filter(CallLog.created_at >= cutoff).all():
        if c.created_at:
            key = c.created_at.date().isoformat()
            if key in series_map:
                series_map[key]["calls"] += 1

    recent_calls = call_q.order_by(CallLog.created_at.desc()).limit(6).all()
    recent_leads = lead_q.order_by(Lead.created_at.desc()).limit(6).all()

    return {
        "kpis": {
            "active_clients": len([c for c in clients if c.status == "active"]),
            "total_clients": len(clients),
            "mrr": round(mrr, 2),
            "total_leads": total_leads,
            "emails_with_addr": emails_with_addr,
            "emails_sent": emails_sent,
            "emails_replied": emails_replied,
            "reply_rate": round((emails_replied / emails_sent) * 100, 1) if emails_sent else 0.0,
            "total_calls": total_calls,
            "booked_calls": booked_calls,
            "capture_rate": round((booked_calls / total_calls) * 100, 1) if total_calls else 0.0,
            "smtp_accounts": smtp_count,
        },
        "activity_series": list(series_map.values()),
        "recent_calls": [
            {
                "id": c.id,
                "client_id": c.client_id,
                "client_name": c.client.name if c.client else "",
                "caller_name": c.caller_name or "Unnamed Caller",
                "caller_phone": c.caller_phone,
                "intent_summary": c.intent_summary,
                "booked_slot": c.booked_slot,
                "outcome": c.outcome,
                "channel": c.channel,
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
            for c in recent_calls
        ],
        "recent_leads": [
            {
                "id": l.id,
                "client_id": l.client_id,
                "client_name": l.client.name if l.client else "",
                "business_name": l.business_name,
                "email": l.email,
                "city": l.city,
                "email_status": l.email_status,
                "created_at": l.created_at.isoformat() if l.created_at else None,
            }
            for l in recent_leads
        ],
    }


@router.get("/api/clients")
def list_clients(_admin: str = Depends(require_admin), db: Session = Depends(get_db)):
    clients = db.query(Client).order_by(Client.created_at.desc()).all()
    return {"clients": [_serialize_client(c, db, include_secrets=True) for c in clients]}


@router.post("/api/clients")
def create_client(payload: ClientCreate, _admin: str = Depends(require_admin), db: Session = Depends(get_db)):
    base_slug = _slugify(payload.slug or payload.name)
    slug = base_slug
    suffix = 2
    while db.query(Client).filter(Client.slug == slug).first():
        slug = f"{base_slug}-{suffix}"
        suffix += 1

    passcode = (payload.portal_passcode or "").strip().upper() or generate_passcode(6)
    greeting = payload.greeting_message.strip() or (
        f"Hi, thank you for calling {payload.name.strip()}. This is {payload.ai_persona_name or 'Ava'}, "
        f"the 24/7 receptionist. How can I help you today?"
    )

    client = Client(
        name=payload.name.strip(),
        slug=slug,
        industry=payload.industry.strip(),
        city=payload.city.strip(),
        website=payload.website.strip(),
        owner_name=payload.owner_name.strip(),
        owner_email=payload.owner_email.strip(),
        forwarding_phone=payload.forwarding_phone.strip(),
        twilio_number=payload.twilio_number.strip(),
        portal_passcode=passcode,
        monthly_retainer=payload.monthly_retainer,
        currency=payload.currency or "USD",
        voice_enabled=payload.voice_enabled,
        ai_persona_name=payload.ai_persona_name.strip() or "Ava",
        ai_voice_id=payload.ai_voice_id or "en-US-AvaNeural",
        greeting_message=greeting,
        business_hours=payload.business_hours.strip(),
        services_knowledge=payload.services_knowledge.strip(),
        booking_link=payload.booking_link.strip(),
        outbound_offer=payload.outbound_offer.strip(),
        sender_signature=payload.sender_signature.strip(),
        notification_webhook=payload.notification_webhook.strip(),
    )
    db.add(client)
    db.commit()
    db.refresh(client)
    return {"client": _serialize_client(client, db, include_secrets=True)}


@router.patch("/api/clients/{client_id}")
def update_client(
    client_id: int,
    payload: ClientUpdate,
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    client = db.query(Client).filter(Client.id == client_id).first()
    if not client:
        raise HTTPException(status_code=404, detail="Client not found.")

    update_data = payload.model_dump(exclude_unset=True)
    for field, val in update_data.items():
        if val is not None:
            setattr(client, field, val.strip() if isinstance(val, str) else val)

    db.commit()
    db.refresh(client)
    return {"client": _serialize_client(client, db, include_secrets=True)}


@router.delete("/api/clients/{client_id}")
def delete_client(client_id: int, _admin: str = Depends(require_admin), db: Session = Depends(get_db)):
    client = db.query(Client).filter(Client.id == client_id).first()
    if not client:
        raise HTTPException(status_code=404, detail="Client not found.")
    db.delete(client)
    db.commit()
    return {"ok": True}


# ============================================================
# CLIENT PORTAL ENDPOINTS (Authenticated via Client Passcode or Admin)
# ============================================================

def _require_portal_client(slug: str, request: Request, db: Session) -> Client:
    client = db.query(Client).filter(Client.slug == slug).first()
    if not client:
        raise HTTPException(status_code=404, detail="Client portal not found.")
    is_admin = bool(verify_admin_token(request.cookies.get(ADMIN_COOKIE_NAME)))
    portal_cid = verify_portal_token(request.cookies.get(f"{PORTAL_COOKIE_PREFIX}{slug}"), slug)
    if not is_admin and portal_cid != client.id:
        raise HTTPException(status_code=401, detail="Portal login required.")
    return client


@router.get("/api/portal/{slug}/dashboard")
def get_portal_dashboard(slug: str, request: Request, db: Session = Depends(get_db)):
    client = _require_portal_client(slug, request, db)

    leads = (
        db.query(Lead)
        .filter(Lead.client_id == client.id)
        .order_by(Lead.created_at.desc())
        .limit(200)
        .all()
    )
    calls = (
        db.query(CallLog)
        .filter(CallLog.client_id == client.id)
        .order_by(CallLog.created_at.desc())
        .limit(100)
        .all()
    )

    return {
        "client": _serialize_client(client, db, include_secrets=False),
        "leads": [
            {
                "id": l.id,
                "business_name": l.business_name,
                "contact_name": l.contact_name,
                "email": l.email,
                "phone": l.phone,
                "website": l.website,
                "city": l.city,
                "category": l.category,
                "email_subject": l.email_subject,
                "email_status": l.email_status,
                "reply_snippet": l.reply_snippet,
                "sent_at": l.sent_at.isoformat() if l.sent_at else None,
                "created_at": l.created_at.isoformat() if l.created_at else None,
            }
            for l in leads
        ],
        "calls": [
            {
                "id": c.id,
                "session_id": c.session_id,
                "channel": c.channel,
                "caller_name": c.caller_name,
                "caller_phone": c.caller_phone,
                "caller_email": c.caller_email,
                "intent_summary": c.intent_summary,
                "urgency": c.urgency,
                "booked_slot": c.booked_slot,
                "outcome": c.outcome,
                "duration_seconds": c.duration_seconds,
                "recording_url": c.recording_url,
                "transcript": json.loads(c.transcript_json or "[]"),
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
            for c in calls
        ],
    }


@router.patch("/api/portal/{slug}/knowledge")
def update_portal_knowledge(
    slug: str,
    payload: PortalKnowledgeUpdate,
    request: Request,
    db: Session = Depends(get_db),
):
    client = _require_portal_client(slug, request, db)
    for field, val in payload.model_dump(exclude_unset=True).items():
        if val is not None:
            setattr(client, field, val.strip() if isinstance(val, str) else val)
    db.commit()
    db.refresh(client)
    return {"ok": True, "client": _serialize_client(client, db, include_secrets=False)}
