export interface ClientMetrics {
  leads_total: number;
  emails_sent: number;
  replies: number;
  calls_total: number;
  calls_booked: number;
}

export interface Client {
  id: number;
  name: string;
  slug: string;
  industry: string;
  city: string;
  website: string;
  owner_name: string;
  owner_email: string;
  forwarding_phone: string;
  twilio_number: string;
  portal_passcode?: string;
  monthly_retainer: number;
  currency: string;
  voice_enabled: boolean;
  ai_persona_name: string;
  ai_voice_id: string;
  greeting_message: string;
  business_hours: string;
  services_knowledge: string;
  booking_link: string;
  outbound_offer: string;
  sender_signature: string;
  notification_webhook?: string;
  status: string;
  created_at: string | null;
  metrics: ClientMetrics;
}

export interface Lead {
  id: number;
  client_id: number;
  client_name?: string;
  campaign_id?: number | null;
  business_name: string;
  contact_name: string;
  email: string;
  phone: string;
  website: string;
  address?: string;
  city: string;
  category: string;
  rating?: number | null;
  review_count?: number | null;
  website_summary?: string;
  source?: string;
  email_subject: string;
  email_body: string;
  email_status: string;
  smtp_account_id?: number | null;
  sent_at: string | null;
  replied_at?: string | null;
  reply_snippet: string;
  error_message?: string;
  created_at: string | null;
}

export interface SmtpAccount {
  id: number;
  client_id: number | null;
  label: string;
  from_name: string;
  from_email: string;
  smtp_host: string;
  smtp_port: number;
  smtp_username: string;
  use_tls: boolean;
  daily_limit: number;
  sent_today: number;
  delay_seconds: number;
  status: string;
  last_error: string;
  created_at: string | null;
}

export interface TranscriptEntry {
  role: "caller" | "assistant";
  text: string;
  timestamp?: string;
}

export interface CallLog {
  id: number;
  client_id?: number;
  client_name?: string;
  client_slug?: string;
  session_id: string;
  channel: string;
  caller_name: string;
  caller_phone: string;
  caller_email: string;
  intent_summary: string;
  urgency: string;
  booked_slot: string;
  outcome: string;
  duration_seconds: number;
  recording_url: string;
  notified?: boolean;
  transcript: TranscriptEntry[];
  created_at: string | null;
}

export interface NeuralVoice {
  id: string;
  label: string;
  locale: string;
}

export interface OverviewResponse {
  kpis: {
    active_clients: number;
    total_clients: number;
    mrr: number;
    total_leads: number;
    emails_with_addr: number;
    emails_sent: number;
    emails_replied: number;
    reply_rate: number;
    total_calls: number;
    booked_calls: number;
    capture_rate: number;
    smtp_accounts: number;
  };
  activity_series: Array<{
    date: string;
    iso: string;
    leads: number;
    sent: number;
    calls: number;
  }>;
  recent_calls: Array<{
    id: number;
    client_id: number;
    client_name: string;
    caller_name: string;
    caller_phone: string;
    intent_summary: string;
    booked_slot: string;
    outcome: string;
    channel: string;
    created_at: string | null;
  }>;
  recent_leads: Array<{
    id: number;
    client_id: number;
    client_name: string;
    business_name: string;
    email: string;
    city: string;
    email_status: string;
    created_at: string | null;
  }>;
}

export interface DiagnosticsResponse {
  database: {
    ok: boolean;
    engine: string;
    latency_ms: number;
    detail: string;
  };
  gemini: {
    ok: boolean;
    model?: string;
    latency_ms?: number;
    detail?: string;
  };
  apify: {
    configured: boolean;
    fallback: string;
  };
  tts: {
    ok: boolean;
    engine: string;
  };
  smtp_accounts: number;
  settings: {
    agency_name: string;
    apify_token_masked: string;
  };
}
