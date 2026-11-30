import csv
import io
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.schemas import (
    DispatchRequest,
    LeadUpdate,
    ManualLeadCreate,
    PersonalizeRequest,
    ScrapeRequest,
    SmtpAccountCreate,
)
from app.core.security import require_admin
from app.db.database import get_db
from app.db.models import AppSetting, Campaign, Client, Lead, SmtpAccount
from app.services.email_service import (
    dispatch_leads_background,
    generate_personalized_email,
    test_smtp_account,
)
from app.services.scraper_service import discover_and_enrich_leads

router = APIRouter(prefix="/api/outbound", tags=["outbound"])


def _serialize_lead(lead: Lead) -> Dict[str, Any]:
    return {
        "id": lead.id,
        "client_id": lead.client_id,
        "client_name": lead.client.name if lead.client else "",
        "campaign_id": lead.campaign_id,
        "business_name": lead.business_name,
        "contact_name": lead.contact_name,
        "email": lead.email,
        "phone": lead.phone,
        "website": lead.website,
        "address": lead.address,
        "city": lead.city,
        "category": lead.category,
        "rating": lead.rating,
        "review_count": lead.review_count,
        "website_summary": lead.website_summary,
        "source": lead.source,
        "email_subject": lead.email_subject,
        "email_body": lead.email_body,
        "email_status": lead.email_status,
        "smtp_account_id": lead.smtp_account_id,
        "sent_at": lead.sent_at.isoformat() if lead.sent_at else None,
        "replied_at": lead.replied_at.isoformat() if lead.replied_at else None,
        "reply_snippet": lead.reply_snippet,
        "error_message": lead.error_message,
        "created_at": lead.created_at.isoformat() if lead.created_at else None,
    }


def _serialize_smtp(acc: SmtpAccount) -> Dict[str, Any]:
    return {
        "id": acc.id,
        "client_id": acc.client_id,
        "label": acc.label,
        "from_name": acc.from_name,
        "from_email": acc.from_email,
        "smtp_host": acc.smtp_host,
        "smtp_port": acc.smtp_port,
        "smtp_username": acc.smtp_username,
        "use_tls": acc.use_tls,
        "daily_limit": acc.daily_limit,
        "sent_today": acc.sent_today,
        "delay_seconds": acc.delay_seconds,
        "status": acc.status,
        "last_error": acc.last_error,
        "created_at": acc.created_at.isoformat() if acc.created_at else None,
    }


@router.post("/scrape")
async def scrape_leads(
    payload: ScrapeRequest,
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    client = db.query(Client).filter(Client.id == payload.client_id).first()
    if not client:
        raise HTTPException(status_code=404, detail="Client not found.")

    apify_setting = db.query(AppSetting).filter(AppSetting.key == "apify_token").first()
    apify_override = apify_setting.value if apify_setting else ""

    campaign = Campaign(
        client_id=client.id,
        name=(payload.campaign_name or f"{payload.niche.title()} — {payload.location}").strip()[:200],
        target_niche=payload.niche.strip(),
        target_location=payload.location.strip(),
        offer_angle=(payload.offer_angle or client.outbound_offer or "").strip(),
        status="ready",
    )
    db.add(campaign)
    db.commit()
    db.refresh(campaign)

    result = await discover_and_enrich_leads(
        niche=payload.niche.strip(),
        location=payload.location.strip(),
        limit=payload.limit,
        apify_token_override=apify_override,
    )

    existing_keys = {
        (r[0].lower().strip(), (r[1] or "").lower().strip())
        for r in db.query(Lead.business_name, Lead.email).filter(Lead.client_id == client.id).all()
    }

    created_leads: List[Lead] = []
    skipped_dupes = 0

    for item in result["leads"]:
        bname = (item.get("business_name") or "").strip()
        em = (item.get("email") or "").strip().lower()
        if not bname:
            continue
        if (bname.lower(), em) in existing_keys:
            skipped_dupes += 1
            continue
        existing_keys.add((bname.lower(), em))

        lead = Lead(
            client_id=client.id,
            campaign_id=campaign.id,
            business_name=bname[:240],
            email=em[:220],
            phone=(item.get("phone") or "")[:80],
            website=(item.get("website") or "")[:400],
            address=(item.get("address") or "")[:360],
            city=(item.get("city") or payload.location)[:140],
            category=(item.get("category") or payload.niche)[:160],
            rating=item.get("rating"),
            review_count=item.get("review_count"),
            website_summary=(item.get("website_summary") or "")[:600],
            source=item.get("source") or "web_crawler",
            email_status="scraped" if em else "no_email",
        )
        db.add(lead)
        created_leads.append(lead)

    db.commit()
    for l in created_leads:
        db.refresh(l)

    with_emails = len([l for l in created_leads if l.email])
    return {
        "campaign_id": campaign.id,
        "campaign_name": campaign.name,
        "provider": result["provider"],
        "warnings": result["warnings"],
        "scraped_count": len(created_leads),
        "emails_found": with_emails,
        "skipped_duplicates": skipped_dupes,
        "leads": [_serialize_lead(l) for l in created_leads],
    }


@router.get("/leads")
def list_leads(
    client_id: Optional[int] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 200,
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    q = db.query(Lead)
    if client_id:
        q = q.filter(Lead.client_id == client_id)
    if status and status != "all":
        q = q.filter(Lead.email_status == status)
    if search and search.strip():
        like = f"%{search.strip()}%"
        q = q.filter(
            (Lead.business_name.ilike(like))
            | (Lead.email.ilike(like))
            | (Lead.city.ilike(like))
            | (Lead.category.ilike(like))
        )
    leads = q.order_by(Lead.created_at.desc()).limit(min(limit, 500)).all()
    return {"leads": [_serialize_lead(l) for l in leads]}


@router.post("/leads")
def add_manual_lead(
    payload: ManualLeadCreate,
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    client = db.query(Client).filter(Client.id == payload.client_id).first()
    if not client:
        raise HTTPException(status_code=404, detail="Client not found.")
    email = payload.email.strip().lower()
    lead = Lead(
        client_id=client.id,
        business_name=payload.business_name.strip(),
        contact_name=payload.contact_name.strip(),
        email=email,
        phone=payload.phone.strip(),
        website=payload.website.strip(),
        city=payload.city.strip(),
        category=payload.category.strip(),
        website_summary=payload.website_summary.strip(),
        source="manual",
        email_status="scraped" if email else "no_email",
    )
    db.add(lead)
    db.commit()
    db.refresh(lead)
    return {"lead": _serialize_lead(lead)}


@router.patch("/leads/{lead_id}")
def update_lead(
    lead_id: int,
    payload: LeadUpdate,
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")

    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        if v is not None:
            setattr(lead, k, v.strip() if isinstance(v, str) else v)

    if updates.get("email_status") == "replied" and not lead.replied_at:
        lead.replied_at = datetime.now(timezone.utc)
    if updates.get("email") and lead.email_status == "no_email":
        lead.email_status = "scraped"

    db.commit()
    db.refresh(lead)
    return {"lead": _serialize_lead(lead)}


@router.delete("/leads/{lead_id}")
def delete_lead(lead_id: int, _admin: str = Depends(require_admin), db: Session = Depends(get_db)):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")
    db.delete(lead)
    db.commit()
    return {"ok": True}


@router.get("/leads/export.csv")
def export_leads_csv(
    client_id: Optional[int] = None,
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    q = db.query(Lead)
    if client_id:
        q = q.filter(Lead.client_id == client_id)
    leads = q.order_by(Lead.created_at.desc()).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "Business Name", "Email", "Phone", "Website", "City", "Category",
        "Rating", "Status", "Email Subject", "Sent At", "Reply Snippet",
    ])
    for l in leads:
        writer.writerow([
            l.business_name, l.email, l.phone, l.website, l.city, l.category,
            l.rating or "", l.email_status, l.email_subject,
            l.sent_at.isoformat() if l.sent_at else "", l.reply_snippet,
        ])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=relay-leads.csv"},
    )


@router.post("/personalize")
async def personalize_leads(
    payload: PersonalizeRequest,
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if not payload.lead_ids:
        raise HTTPException(status_code=400, detail="Select at least one lead.")

    leads = db.query(Lead).filter(Lead.id.in_(payload.lead_ids[:25])).all()
    if not leads:
        raise HTTPException(status_code=404, detail="No matching leads found.")

    updated: List[Dict[str, Any]] = []
    errors: List[Dict[str, Any]] = []

    for lead in leads:
        client = db.query(Client).filter(Client.id == lead.client_id).first()
        if not client:
            continue
        try:
            draft = await generate_personalized_email(lead, client, payload.offer_angle)
            lead.email_subject = draft["subject"]
            lead.email_body = draft["body"]
            if lead.email_status in ("scraped", "failed", "no_email"):
                lead.email_status = "drafted" if lead.email else "no_email"
            lead.error_message = ""
            db.commit()
            db.refresh(lead)
            updated.append(_serialize_lead(lead))
        except Exception as exc:
            errors.append({"lead_id": lead.id, "business_name": lead.business_name, "error": str(exc)})

    return {"updated_count": len(updated), "leads": updated, "errors": errors}


@router.post("/dispatch")
async def dispatch_emails(
    payload: DispatchRequest,
    background_tasks: BackgroundTasks,
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    account = db.query(SmtpAccount).filter(SmtpAccount.id == payload.smtp_account_id).first()
    if not account:
        raise HTTPException(status_code=404, detail="SMTP sending inbox not found.")

    leads = (
        db.query(Lead)
        .filter(Lead.id.in_(payload.lead_ids))
        .all()
    )
    valid_ids: List[int] = []
    for l in leads:
        if l.email and l.email_subject and l.email_body:
            l.email_status = "queued"
            l.error_message = ""
            valid_ids.append(l.id)

    if not valid_ids:
        raise HTTPException(
            status_code=400,
            detail="Selected leads need a valid email address and generated copy before sending.",
        )

    db.commit()
    background_tasks.add_task(
        dispatch_leads_background,
        valid_ids,
        account.id,
        payload.reply_to,
    )
    return {
        "ok": True,
        "queued_count": len(valid_ids),
        "smtp_label": account.label,
        "delay_seconds": account.delay_seconds,
    }


# ============================================================
# MULTI-INBOX SMTP ACCOUNTS
# ============================================================

@router.get("/smtp")
def list_smtp_accounts(_admin: str = Depends(require_admin), db: Session = Depends(get_db)):
    accounts = db.query(SmtpAccount).order_by(SmtpAccount.created_at.desc()).all()
    return {"accounts": [_serialize_smtp(a) for a in accounts]}


@router.post("/smtp")
def create_smtp_account(
    payload: SmtpAccountCreate,
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    acc = SmtpAccount(
        client_id=payload.client_id,
        label=payload.label.strip(),
        from_name=payload.from_name.strip(),
        from_email=payload.from_email.strip(),
        smtp_host=payload.smtp_host.strip(),
        smtp_port=payload.smtp_port,
        smtp_username=payload.smtp_username.strip(),
        smtp_password=payload.smtp_password.strip(),
        use_tls=payload.use_tls,
        daily_limit=max(1, min(payload.daily_limit, 2000)),
        delay_seconds=max(2, min(payload.delay_seconds, 180)),
    )
    db.add(acc)
    db.commit()
    db.refresh(acc)
    return {"account": _serialize_smtp(acc)}


@router.post("/smtp/{account_id}/test")
async def test_smtp_endpoint(
    account_id: int,
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    acc = db.query(SmtpAccount).filter(SmtpAccount.id == account_id).first()
    if not acc:
        raise HTTPException(status_code=404, detail="SMTP account not found.")
    res = await test_smtp_account(acc)
    acc.status = "active" if res["ok"] else "error"
    acc.last_error = "" if res["ok"] else res["message"][:400]
    db.commit()
    return res


@router.delete("/smtp/{account_id}")
def delete_smtp_account(
    account_id: int,
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    acc = db.query(SmtpAccount).filter(SmtpAccount.id == account_id).first()
    if not acc:
        raise HTTPException(status_code=404, detail="SMTP account not found.")
    db.delete(acc)
    db.commit()
    return {"ok": True}
