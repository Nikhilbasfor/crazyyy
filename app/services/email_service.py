import asyncio
import smtplib
import socket
import ssl
from datetime import datetime, timezone, date
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any, Dict, List, Optional

import httpx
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
        max_tokens=1024,
    )
    subject = str(result.get("subject", "")).strip()
    body = str(result.get("body", "")).strip()
    if not subject or not body:
        raise RuntimeError("Gemini returned incomplete email draft.")
    return {"subject": subject[:280], "body": body}


def _detect_provider(account: SmtpAccount) -> str:
    host = (account.smtp_host or "").strip().lower()
    if "api.brevo.com" in host or host == "brevo-api":
        return "brevo_api"
    if "api.resend.com" in host or host == "resend-api":
        return "resend_api"
    return "smtp"


def _connect_ipv4_smtp(host: str, port: int, use_tls: bool, timeout: int = 12):
    """Connect using resolved IPv4 address first to prevent cloud IPv6 ENETUNREACH errors."""
    ipv4_addr = host
    try:
        infos = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM)
        if infos:
            ipv4_addr = infos[0][4][0]
    except Exception:
        pass

    ctx = ssl.create_default_context()

    if port == 465 and not use_tls:
        server = smtplib.SMTP_SSL(timeout=timeout, context=ctx)
        server._host = host
        server.sock = ctx.wrap_socket(socket.create_connection((ipv4_addr, port), timeout), server_hostname=host)
        server.file = None
        code, msg = server.getreply()
        if code != 220:
            server.close()
            raise smtplib.SMTPConnectError(code, msg)
        server.ehlo()
        return server

    server = smtplib.SMTP(timeout=timeout)
    server.connect(ipv4_addr, port)
    server._host = host  # restore hostname AFTER connect() for TLS SNI certificate validation
    server.ehlo()
    if use_tls:
        server.starttls(context=ctx)
        server.ehlo()
    return server


async def _test_brevo_api(account: SmtpAccount) -> Dict[str, Any]:
    api_key = account.smtp_password.strip()
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.get(
                "https://api.brevo.com/v3/account",
                headers={"api-key": api_key, "accept": "application/json"},
            )
            if resp.status_code == 200:
                data = resp.json()
                acct_email = data.get("email", account.from_email)
                return {
                    "ok": True,
                    "message": f"Brevo HTTPS API verified ({acct_email}) — Port 443 ready!",
                }
            return {
                "ok": False,
                "message": f"Brevo API error ({resp.status_code}): {resp.text[:180]}",
            }
    except Exception as exc:
        return {"ok": False, "message": str(exc)}


async def _test_resend_api(account: SmtpAccount) -> Dict[str, Any]:
    api_key = account.smtp_password.strip()
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.get(
                "https://api.resend.com/domains",
                headers={"Authorization": f"Bearer {api_key}"},
            )
            if resp.status_code == 200:
                return {"ok": True, "message": "Resend HTTPS API verified — Port 443 ready!"}
            return {
                "ok": False,
                "message": f"Resend API error ({resp.status_code}): {resp.text[:180]}",
            }
    except Exception as exc:
        return {"ok": False, "message": str(exc)}


def _clean_smtp_password(account: SmtpAccount) -> str:
    pwd = (account.smtp_password or "").strip()
    if "gmail.com" in (account.smtp_host or "").lower():
        pwd = pwd.replace(" ", "")
    return pwd


def _sync_test_smtp(account: SmtpAccount) -> Dict[str, Any]:
    try:
        server = _connect_ipv4_smtp(account.smtp_host, account.smtp_port, account.use_tls, timeout=12)
        try:
            server.login(account.smtp_username, _clean_smtp_password(account))
        except smtplib.SMTPAuthenticationError as auth_err:
            return {
                "ok": False,
                "message": f"Invalid credentials ({auth_err.smtp_code}). For Gmail, paste the exact 16-letter App Password (not your normal Gmail password).",
            }
        except smtplib.SMTPServerDisconnected:
            return {
                "ok": False,
                "message": "Server closed connection during login (usually rejected password). For Gmail, make sure you paste the exact 16-letter Google App Password.",
            }
        server.quit()
        return {"ok": True, "message": f"Authenticated cleanly with {account.smtp_host}:{account.smtp_port} (IPv4)"}
    except (TimeoutError, socket.timeout, OSError) as exc:
        msg = str(exc)
        if any(k in msg.lower() for k in ("timed out", "unreachable", "refused", "101", "110")):
            return {
                "ok": False,
                "message": (
                    f"SMTP port {account.smtp_port} unreachable from cloud ({msg}). "
                    "Switch to the 'Brevo HTTPS API (300/day Free)' preset — sends over HTTPS port 443!"
                ),
            }
        return {"ok": False, "message": msg}
    except Exception as exc:
        return {"ok": False, "message": str(exc)}


async def test_smtp_account(account: SmtpAccount) -> Dict[str, Any]:
    provider = _detect_provider(account)
    if provider == "brevo_api":
        return await _test_brevo_api(account)
    if provider == "resend_api":
        return await _test_resend_api(account)
    return await asyncio.to_thread(_sync_test_smtp, account)


async def _send_via_brevo_api(
    account: SmtpAccount,
    to_email: str,
    subject: str,
    body: str,
    reply_to: Optional[str] = None,
) -> None:
    payload: Dict[str, Any] = {
        "sender": {"name": account.from_name, "email": account.from_email},
        "to": [{"email": to_email}],
        "subject": subject,
        "textContent": body,
    }
    if reply_to:
        payload["replyTo"] = {"email": reply_to}
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(
            "https://api.brevo.com/v3/smtp/email",
            headers={
                "api-key": account.smtp_password.strip(),
                "content-type": "application/json",
                "accept": "application/json",
            },
            json=payload,
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"Brevo send failed ({resp.status_code}): {resp.text[:250]}")


async def _send_via_resend_api(
    account: SmtpAccount,
    to_email: str,
    subject: str,
    body: str,
    reply_to: Optional[str] = None,
) -> None:
    payload: Dict[str, Any] = {
        "from": f"{account.from_name} <{account.from_email}>",
        "to": [to_email],
        "subject": subject,
        "text": body,
    }
    if reply_to:
        payload["reply_to"] = reply_to
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(
            "https://api.resend.com/emails",
            headers={
                "Authorization": f"Bearer {account.smtp_password.strip()}",
                "Content-Type": "application/json",
            },
            json=payload,
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"Resend send failed ({resp.status_code}): {resp.text[:250]}")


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

    server = _connect_ipv4_smtp(account.smtp_host, account.smtp_port, account.use_tls, timeout=20)
    server.login(account.smtp_username, _clean_smtp_password(account))
    server.sendmail(account.from_email, [to_email], msg.as_string())
    server.quit()


async def send_email_any_provider(
    account: SmtpAccount,
    to_email: str,
    subject: str,
    body: str,
    reply_to: Optional[str] = None,
) -> None:
    provider = _detect_provider(account)
    if provider == "brevo_api":
        await _send_via_brevo_api(account, to_email, subject, body, reply_to)
    elif provider == "resend_api":
        await _send_via_resend_api(account, to_email, subject, body, reply_to)
    else:
        await asyncio.to_thread(_sync_send_email, account, to_email, subject, body, reply_to)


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

                await send_email_any_provider(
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
