import secrets
from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    Boolean,
    Text,
    DateTime,
    ForeignKey,
)
from sqlalchemy.orm import relationship

from app.db.database import Base


def utcnow():
    return datetime.now(timezone.utc)


def generate_token(length: int = 8) -> str:
    return secrets.token_urlsafe(length)


class Brand(Base):
    __tablename__ = "brands"

    id = Column(Integer, primary_key=True, index=True)
    slug = Column(String(120), unique=True, index=True, nullable=False)
    name = Column(String(160), nullable=False)
    category = Column(String(160), nullable=False)
    city = Column(String(160), nullable=False)
    website_url = Column(String(300), default="")
    whatsapp_number = Column(String(40), default="")
    price_tier = Column(String(120), default="")
    usp = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)

    audits = relationship("AuditRun", back_populates="brand", cascade="all, delete-orphan")
    hub = relationship("AuthorityHub", back_populates="brand", uselist=False, cascade="all, delete-orphan")
    lead_clicks = relationship("LeadClick", back_populates="brand", cascade="all, delete-orphan")


class AuditRun(Base):
    __tablename__ = "audit_runs"

    id = Column(Integer, primary_key=True, index=True)
    public_token = Column(String(32), unique=True, index=True, default=lambda: generate_token(7))
    brand_id = Column(Integer, ForeignKey("brands.id"), nullable=False)
    ai_engine = Column(String(100), default="Gemini 2.5 Flash + Live Google Search")
    prompts_tested = Column(Integer, default=0)
    brand_mentions = Column(Integer, default=0)
    share_of_voice_pct = Column(Float, default=0.0)
    avg_brand_rank = Column(Float, nullable=True)
    top_competitors_json = Column(Text, default="[]")
    cited_domains_json = Column(Text, default="[]")
    gap_diagnosis_json = Column(Text, default="[]")
    created_at = Column(DateTime(timezone=True), default=utcnow)

    brand = relationship("Brand", back_populates="audits")
    prompt_results = relationship(
        "AuditPromptResult", back_populates="audit_run", cascade="all, delete-orphan"
    )


class AuditPromptResult(Base):
    __tablename__ = "audit_prompt_results"

    id = Column(Integer, primary_key=True, index=True)
    audit_run_id = Column(Integer, ForeignKey("audit_runs.id"), nullable=False)
    prompt_text = Column(Text, nullable=False)
    intent_stage = Column(String(60), default="HIGH_INTENT")
    brand_mentioned = Column(Boolean, default=False)
    brand_rank = Column(Integer, nullable=True)
    competitors_mentioned_json = Column(Text, default="[]")
    ai_answer_excerpt = Column(Text, default="")
    cited_sources_json = Column(Text, default="[]")

    audit_run = relationship("AuditRun", back_populates="prompt_results")


class AuthorityHub(Base):
    """Sprint 2: Auto-Hosted AI-Readable Authority Hub per client."""
    __tablename__ = "authority_hubs"

    id = Column(Integer, primary_key=True, index=True)
    brand_id = Column(Integer, ForeignKey("brands.id"), unique=True, nullable=False)
    llms_txt = Column(Text, default="")
    json_ld_schema = Column(Text, default="")
    comparison_guide_md = Column(Text, default="")
    faq_json = Column(Text, default="[]")
    citation_pack_json = Column(Text, default="{}")
    published = Column(Boolean, default=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    brand = relationship("Brand", back_populates="hub")


class LeadClick(Base):
    """Sprint 2: Attributed WhatsApp & Website lead clicks from AI Search / Hub."""
    __tablename__ = "lead_clicks"

    id = Column(Integer, primary_key=True, index=True)
    brand_id = Column(Integer, ForeignKey("brands.id"), nullable=False)
    source_channel = Column(String(80), default="ai_hub_whatsapp")
    referrer = Column(String(300), default="")
    user_agent = Column(String(300), default="")
    clicked_at = Column(DateTime(timezone=True), default=utcnow)

    brand = relationship("Brand", back_populates="lead_clicks")
