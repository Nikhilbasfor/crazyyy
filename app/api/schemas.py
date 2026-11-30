from typing import List, Optional
from pydantic import BaseModel, Field


class AdminLoginRequest(BaseModel):
    username: str
    password: str


class PortalLoginRequest(BaseModel):
    passcode: str


class ClientCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    slug: Optional[str] = None
    industry: str = ""
    city: str = ""
    website: str = ""
    owner_name: str = ""
    owner_email: str = ""
    forwarding_phone: str = ""
    twilio_number: str = ""
    portal_passcode: Optional[str] = None
    monthly_retainer: float = 0.0
    currency: str = "USD"
    voice_enabled: bool = True
    ai_persona_name: str = "Ava"
    ai_voice_id: str = "en-US-AvaNeural"
    greeting_message: str = ""
    business_hours: str = "Mon–Sat, 8:00 AM – 6:00 PM"
    services_knowledge: str = ""
    booking_link: str = ""
    outbound_offer: str = ""
    sender_signature: str = ""
    notification_webhook: str = ""


class ClientUpdate(BaseModel):
    name: Optional[str] = None
    industry: Optional[str] = None
    city: Optional[str] = None
    website: Optional[str] = None
    owner_name: Optional[str] = None
    owner_email: Optional[str] = None
    forwarding_phone: Optional[str] = None
    twilio_number: Optional[str] = None
    portal_passcode: Optional[str] = None
    monthly_retainer: Optional[float] = None
    currency: Optional[str] = None
    voice_enabled: Optional[bool] = None
    ai_persona_name: Optional[str] = None
    ai_voice_id: Optional[str] = None
    greeting_message: Optional[str] = None
    business_hours: Optional[str] = None
    services_knowledge: Optional[str] = None
    booking_link: Optional[str] = None
    outbound_offer: Optional[str] = None
    sender_signature: Optional[str] = None
    notification_webhook: Optional[str] = None
    status: Optional[str] = None


class PortalKnowledgeUpdate(BaseModel):
    ai_persona_name: Optional[str] = None
    ai_voice_id: Optional[str] = None
    greeting_message: Optional[str] = None
    business_hours: Optional[str] = None
    services_knowledge: Optional[str] = None
    booking_link: Optional[str] = None
    forwarding_phone: Optional[str] = None


class ScrapeRequest(BaseModel):
    client_id: int
    niche: str = Field(..., min_length=2)
    location: str = Field(..., min_length=2)
    limit: int = Field(default=12, ge=3, le=40)
    campaign_name: Optional[str] = None
    offer_angle: Optional[str] = None


class ManualLeadCreate(BaseModel):
    client_id: int
    business_name: str
    contact_name: str = ""
    email: str = ""
    phone: str = ""
    website: str = ""
    city: str = ""
    category: str = ""
    website_summary: str = ""


class LeadUpdate(BaseModel):
    contact_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    email_subject: Optional[str] = None
    email_body: Optional[str] = None
    email_status: Optional[str] = None
    reply_snippet: Optional[str] = None


class PersonalizeRequest(BaseModel):
    lead_ids: List[int]
    offer_angle: Optional[str] = None


class DispatchRequest(BaseModel):
    lead_ids: List[int]
    smtp_account_id: int
    reply_to: Optional[str] = None


class SmtpAccountCreate(BaseModel):
    client_id: Optional[int] = None
    label: str
    from_name: str
    from_email: str
    smtp_host: str
    smtp_port: int = 587
    smtp_username: str
    smtp_password: str
    use_tls: bool = True
    daily_limit: int = 100
    delay_seconds: int = 30


class VoiceSessionStartRequest(BaseModel):
    client_id: Optional[int] = None
    client_slug: Optional[str] = None
    channel: str = "web_demo"
    caller_phone: str = ""


class VoiceTurnRequest(BaseModel):
    session_id: str
    message: str = Field(..., min_length=1, max_length=2000)


class PublicVoiceDemoRequest(BaseModel):
    business_name: str = Field(..., min_length=2, max_length=140)
    industry: str = "Home Services"
    city: str = "Austin, TX"
    services_knowledge: str = ""
    ai_persona_name: str = "Ava"
    ai_voice_id: str = "en-US-AvaNeural"
    transcript: List[dict] = Field(default_factory=list)
    message: str = Field(..., min_length=1, max_length=1500)


class TtsRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=1200)
    voice_id: str = "en-US-AvaNeural"


class SettingsUpdateRequest(BaseModel):
    apify_token: Optional[str] = None
    agency_name: Optional[str] = None
    default_webhook: Optional[str] = None
