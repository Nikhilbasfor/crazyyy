import asyncio
import smtplib
from datetime import datetime, timezone, date
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.db.database import SessionLocal
from app.db.models import Client, Lead, SmtpAccount
from app.services.gemini_client import generate_content_async


async def generate_personalized_email(
    lead: Lead,
    client: Client,
    offer_angle: Optional[str] = None,
) -> Dict[str, str]:
    """Use Gemini 2.5 Flash to write a sharp, human 1-to-1 cold email grounded in real lead data."""
    offer = (offer_angle or client.outbound_offer or "").strip()
    if not offer:
        offer = (
            f"We help {lead.category or 'local service'} businesses capture missed calls 24/7 "
            f"and book more qualified jobs automatically."
        )
    signature = (client.sender_signature or f"Best,\n{client.owner_name or client.name}").strip()

    system_prompt = (
        "You are an elite B2B outbound copywriter writing concise, high-converting cold emails. "
        "Strict rules:\n"
        "- Sound like a busy, respectful human founder — NEVER like an AI marketer.\n"
        "- Never use buzzwords like 'supercharge', 'revolutionize', 'delve', 'game-changer', or 'I hope this email finds you well'.\n"
        "- Open with one specific, grounded observation about their actual business (city, rating, website focus).\n"
        "- Keep body strictly between 55 and 95 words.\n"
        "- Subject line: 2 to 5 words, lowercase or sentence case, zero exclamation marks, zero spam triggers.\n"
        "- End with a soft, low-friction yes/no CTA.\n"
        "- Return strictly valid JSON with keys: {\"subject\": \"...\", \"body\": \"...\"}."
    )

    prompt = (
        f"PROSPECT BUSINESS:\n"
        f"- Name: {lead.business_name}\n"
        f"- Category: {lead.category or 'Business'}\n"
        f"- City: {lead.city or 'Unknown'}\n"
        f"- Website: {lead.website or 'None'}\n"
        f"- Google Rating: {lead.rating if lead.rating is not None else 'N/A'} ({lead.review_count or 0} reviews)\n"
        f"- Website Context: {lead.website_summary or 'Local business website'}\n\n"
        f"SENDER / CLIENT REPRESENTED:\n"
        f"- Company: {client.name} ({client.industry or 'Services'})\n"
        f"- Offer to pitch: {offer}\n"
        f"- Signature to append at end: {signature}\n\n"
        "Write one genuinely personalized cold email JSON object."
    )

    result = await generate_content_async(
        prompt=prompt,
        system_instruction=system_prompt,
        expect_json=True,
        temperature=0.65,
        max_tokens=450,
    )
    subject = str(result.get("subject", "")).strip()
    body = str(result.get("body", "")).strip()
    if not subject or not body:
        raise RuntimeError("Gemini returned incomplete email draft.")
    return {"subject": subject[:280], "body": body}


def _sync_test_smtp(account: SmtpAccount) -> Dict[str, Any]:
    try:
        if account.smtp_port == 465 and not account.use_tls:
            server = smtplib.SMTP_SSL(account.smtp_host, account.smtp_port, timeout=12)
        else:
            server = smtplib.SMTP(account.smtp_host, account.smtp_port, timeout=12)
            server.ehlo()
            if account.use_tls:
                server.starttls()
                server.ehlo()
        server.login(account.smtp_username, account.smtp_password)
        server.quit()
        return {"ok": True, "message": f"Authenticated cleanly with {account.smtp_host}:{account.smtp_port}"}
    except Exception as exc:
        return {"ok": False, "message": str(exc)}


async def test_smtp_account(account: SmtpAccount) -> Dict[str, Any]:
    return await asyncio.to_thread(_sync_test_smtp, account)


def _sync_send_email(
    account: SmtpAccount,
    to_email: str,
    subject: str,
    body: str,
    reply_to: Optional[str] = None,
) -> None:
    msg = MIMEMultipart("alternative")
    msg["From"] = f"{account.from_name} <{account.from_email}>"
    msg["To"] = to_email
    msg["Subject"] = subject
    if reply_to:
        msg["Reply-To"] = reply_to

    msg.attach(MIMEText(body, "plain", "utf-8"))

    if account.smtp_port == 465 and not account.use_tls:
        server = smtplib.SMTP_SSL(account.smtp_host, account.smtp_port, timeout=20)
    else:
        server = smtplib.SMTP(account.smtp_host, account.smtp_port, timeout=20)
        server.ehlo()
        if account.use_tls:
            server.starttls()
            server.ehlo()
    server.login(account.smtp_username, account.smtp_password)
    server.sendmail(account.from_email, [to_email], msg.as_string())
    server.quit()


def _reset_daily_counter_if_needed(account: SmtpAccount) -> None:
    today_str = date.today().isoformat()
    if account.last_reset_date != today_str:
        account.sent_today = 0
        account.last_reset_date = today_str


async def dispatch_leads_background(
    lead_ids: List[int],
    smtp_account_id: int,
    reply_to: Optional[str] = None,
) -> None:
    """Safely sends queued emails one by one with pacing delays and daily limit protection."""
    db: Session = SessionLocal()
    try:
        account = db.query(SmtpAccount).filter(SmtpAccount.id == smtp_account_id).first()
        if not account:
            return

        delay = max(2, min(int(account.delay_seconds or 20), 180))

        for idx, lead_id in enumerate(lead_ids):
            db.refresh(account)
            _reset_daily_counter_if_needed(account)

            lead = db.query(Lead).filter(Lead.id == lead_id).first()
            if not lead or not lead.email or not lead.email_subject or not lead.email_body:
                continue

            if account.sent_today >= account.daily_limit:
                lead.email_status = "queued"
                lead.error_message = f"Daily limit ({account.daily_limit}) reached on {account.label}."
                db.commit()
                break

            try:
                effective_reply_to = reply_to
                if not effective_reply_to and lead.client and lead.client.owner_email:
                    effective_reply_to = lead.client.owner_email

                await asyncio.to_thread(
                    _sync_send_email,
                    account,
                    lead.email,
                    lead.email_subject,
                    lead.email_body,
                    effective_reply_to,
                )
                lead.email_status = "sent"
                lead.smtp_account_id = account.id
                lead.sent_at = datetime.now(timezone.utc)
                lead.error_message = ""
                account.sent_today += 1
                account.status = "active"
                account.last_error = ""
                db.commit()
            except Exception as exc:
                lead.email_status = "failed"
                lead.error_message = str(exc)[:400]
                account.last_error = str(exc)[:400]
                db.commit()

            if idx < len(lead_ids) - 1:
                await asyncio.sleep(delay)
    finally:
        db.close()
