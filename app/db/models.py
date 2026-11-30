from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    Float,
    Boolean,
    DateTime,
    ForeignKey,
)
from sqlalchemy.orm import relationship

from app.db.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Client(Base):
    __tablename__ = "relay_clients"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    slug = Column(String(120), unique=True, index=True, nullable=False)
    industry = Column(String(140), default="")
    city = Column(String(140), default="")
    website = Column(String(300), default="")
    owner_name = Column(String(140), default="")
    owner_email = Column(String(200), default="")
    forwarding_phone = Column(String(60), default="")
    twilio_number = Column(String(60), default="")
    portal_passcode = Column(String(64), nullable=False)
    monthly_retainer = Column(Float, default=0.0)
    currency = Column(String(10), default="USD")

    # Service 2: AI Voice Receptionist settings
    voice_enabled = Column(Boolean, default=True)
    ai_persona_name = Column(String(80), default="Ava")
    ai_voice_id = Column(String(80), default="en-US-AvaNeural")
    greeting_message = Column(Text, default="")
    business_hours = Column(String(240), default="Mon–Sat, 8:00 AM – 6:00 PM")
    services_knowledge = Column(Text, default="")
    booking_link = Column(String(300), default="")

    # Service 1: Outbound offer settings
    outbound_offer = Column(Text, default="")
    sender_signature = Column(Text, default="")

    notification_webhook = Column(String(500), default="")
    status = Column(String(30), default="active")
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    campaigns = relationship("Campaign", back_populates="client", cascade="all, delete-orphan")
    leads = relationship("Lead", back_populates="client", cascade="all, delete-orphan")
    call_logs = relationship("CallLog", back_populates="client", cascade="all, delete-orphan")
    smtp_accounts = relationship("SmtpAccount", back_populates="client", cascade="all, delete-orphan")


class SmtpAccount(Base):
    __tablename__ = "relay_smtp_accounts"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("relay_clients.id", ondelete="SET NULL"), nullable=True, index=True)
    label = Column(String(140), nullable=False)
    from_name = Column(String(140), nullable=False)
    from_email = Column(String(200), nullable=False)
    smtp_host = Column(String(200), nullable=False)
    smtp_port = Column(Integer, default=587)
    smtp_username = Column(String(200), nullable=False)
    smtp_password = Column(String(300), nullable=False)
    use_tls = Column(Boolean, default=True)
    daily_limit = Column(Integer, default=100)
    sent_today = Column(Integer, default=0)
    last_reset_date = Column(String(20), default="")
    delay_seconds = Column(Integer, default=30)
    status = Column(String(30), default="active")
    last_error = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)

    client = relationship("Client", back_populates="smtp_accounts")


class Campaign(Base):
    __tablename__ = "relay_campaigns"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("relay_clients.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    target_niche = Column(String(200), default="")
    target_location = Column(String(200), default="")
    offer_angle = Column(Text, default="")
    smtp_account_id = Column(Integer, ForeignKey("relay_smtp_accounts.id", ondelete="SET NULL"), nullable=True)
    status = Column(String(30), default="ready")
    created_at = Column(DateTime(timezone=True), default=utcnow)

    client = relationship("Client", back_populates="campaigns")
    leads = relationship("Lead", back_populates="campaign")


class Lead(Base):
    __tablename__ = "relay_leads"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("relay_clients.id", ondelete="CASCADE"), nullable=False, index=True)
    campaign_id = Column(Integer, ForeignKey("relay_campaigns.id", ondelete="SET NULL"), nullable=True, index=True)

    business_name = Column(String(240), nullable=False)
    contact_name = Column(String(160), default="")
    email = Column(String(220), default="", index=True)
    phone = Column(String(80), default="")
    website = Column(String(400), default="")
    address = Column(String(360), default="")
    city = Column(String(140), default="")
    category = Column(String(160), default="")
    rating = Column(Float, nullable=True)
    review_count = Column(Integer, nullable=True)
    website_summary = Column(Text, default="")
    source = Column(String(60), default="web_crawler")

    email_subject = Column(String(300), default="")
    email_body = Column(Text, default="")
    email_status = Column(String(30), default="scraped", index=True)
    smtp_account_id = Column(Integer, nullable=True)
    sent_at = Column(DateTime(timezone=True), nullable=True)
    replied_at = Column(DateTime(timezone=True), nullable=True)
    reply_snippet = Column(Text, default="")
    error_message = Column(Text, default="")

    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    client = relationship("Client", back_populates="leads")
    campaign = relationship("Campaign", back_populates="leads")


class CallLog(Base):
    __tablename__ = "relay_call_logs"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("relay_clients.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id = Column(String(120), unique=True, index=True, nullable=False)
    channel = Column(String(40), default="web_demo")

    caller_name = Column(String(160), default="")
    caller_phone = Column(String(80), default="")
    caller_email = Column(String(200), default="")
    intent_summary = Column(Text, default="")
    urgency = Column(String(30), default="medium")
    booked_slot = Column(String(160), default="")
    outcome = Column(String(30), default="in_progress", index=True)
    duration_seconds = Column(Integer, default=0)
    transcript_json = Column(Text, default="[]")
    recording_url = Column(String(500), default="")
    notified = Column(Boolean, default=False)

    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    client = relationship("Client", back_populates="call_logs")


class AppSetting(Base):
    __tablename__ = "relay_settings"

    key = Column(String(100), primary_key=True)
    value = Column(Text, default="")
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
