import type {
  CallLog,
  Client,
  DiagnosticsResponse,
  Lead,
  NeuralVoice,
  OverviewResponse,
  SmtpAccount,
  TranscriptEntry,
} from "../types";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
    ...init,
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const errData = await res.json();
      if (errData?.detail) {
        message = typeof errData.detail === "string" ? errData.detail : JSON.stringify(errData.detail);
      }
    } catch {
      // ignore non-json error body
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

// Active audio handle so overlapping playback is prevented
let activeAudio: HTMLAudioElement | null = null;

export function stopActiveAudio() {
  if (activeAudio) {
    activeAudio.pause();
    activeAudio.currentTime = 0;
    activeAudio = null;
  }
  if (typeof window !== "undefined" && "speechSynthesis" in window) {
    window.speechSynthesis.cancel();
  }
}

export async function speakNeural(
  text: string,
  voiceId = "en-US-AvaNeural",
  onStart?: () => void,
  onEnd?: () => void
): Promise<void> {
  stopActiveAudio();
  if (!text.trim()) {
    onEnd?.();
    return;
  }

  try {
    const res = await fetch("/api/voice/tts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, voice_id: voiceId }),
    });
    if (!res.ok) throw new Error("TTS HTTP error");

    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const audio = new Audio(url);
    activeAudio = audio;

    await new Promise<void>((resolve) => {
      audio.onplay = () => onStart?.();
      audio.onended = () => {
        URL.revokeObjectURL(url);
        activeAudio = null;
        onEnd?.();
        resolve();
      };
      audio.onerror = () => {
        URL.revokeObjectURL(url);
        activeAudio = null;
        onEnd?.();
        resolve();
      };
      audio.play().catch(() => {
        URL.revokeObjectURL(url);
        activeAudio = null;
        onEnd?.();
        resolve();
      });
    });
  } catch {
    // Graceful browser Web Speech fallback if TTS endpoint is offline
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      const utter = new SpeechSynthesisUtterance(text);
      utter.rate = 1.03;
      utter.onstart = () => onStart?.();
      utter.onend = () => onEnd?.();
      utter.onerror = () => onEnd?.();
      window.speechSynthesis.speak(utter);
    } else {
      onEnd?.();
    }
  }
}

export const api = {
  // Auth
  me: () => request<{ authenticated: boolean; username: string | null }>("/api/auth/me"),
  login: (username: string, password: string) =>
    request<{ ok: boolean; username: string }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }),
  logout: () => request<{ ok: boolean }>("/api/auth/logout", { method: "POST" }),

  // Overview
  overview: (clientId?: number | null) =>
    request<OverviewResponse>(clientId ? `/api/overview?client_id=${clientId}` : "/api/overview"),

  // Clients
  listClients: () => request<{ clients: Client[] }>("/api/clients"),
  createClient: (payload: Partial<Client>) =>
    request<{ client: Client }>("/api/clients", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateClient: (id: number, payload: Partial<Client>) =>
    request<{ client: Client }>(`/api/clients/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteClient: (id: number) =>
    request<{ ok: boolean }>(`/api/clients/${id}`, { method: "DELETE" }),

  // Outbound
  scrapeLeads: (payload: {
    client_id: number;
    niche: string;
    location: string;
    limit: number;
    campaign_name?: string;
    offer_angle?: string;
  }) =>
    request<{
      campaign_id: number;
      campaign_name: string;
      provider: string;
      warnings: string[];
      scraped_count: number;
      emails_found: number;
      skipped_duplicates: number;
      leads: Lead[];
    }>("/api/outbound/scrape", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listLeads: (params?: { client_id?: number | null; status?: string; search?: string }) => {
    const qs = new URLSearchParams();
    if (params?.client_id) qs.set("client_id", String(params.client_id));
    if (params?.status && params.status !== "all") qs.set("status", params.status);
    if (params?.search) qs.set("search", params.search);
    const q = qs.toString();
    return request<{ leads: Lead[] }>(`/api/outbound/leads${q ? `?${q}` : ""}`);
  },

  addManualLead: (payload: {
    client_id: number;
    business_name: string;
    contact_name?: string;
    email?: string;
    phone?: string;
    website?: string;
    city?: string;
    category?: string;
    website_summary?: string;
  }) =>
    request<{ lead: Lead }>("/api/outbound/leads", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateLead: (id: number, payload: Partial<Lead>) =>
    request<{ lead: Lead }>(`/api/outbound/leads/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  deleteLead: (id: number) =>
    request<{ ok: boolean }>(`/api/outbound/leads/${id}`, { method: "DELETE" }),

  personalizeLeads: (lead_ids: number[], offer_angle?: string) =>
    request<{ updated_count: number; leads: Lead[]; errors: Array<{ lead_id: number; error: string }> }>(
      "/api/outbound/personalize",
      {
        method: "POST",
        body: JSON.stringify({ lead_ids, offer_angle }),
      }
    ),

  dispatchEmails: (lead_ids: number[], smtp_account_id: number, reply_to?: string) =>
    request<{ ok: boolean; queued_count: number; smtp_label: string; delay_seconds: number }>(
      "/api/outbound/dispatch",
      {
        method: "POST",
        body: JSON.stringify({ lead_ids, smtp_account_id, reply_to }),
      }
    ),

  // SMTP
  listSmtp: () => request<{ accounts: SmtpAccount[] }>("/api/outbound/smtp"),
  createSmtp: (payload: {
    client_id?: number | null;
    label: string;
    from_name: string;
    from_email: string;
    smtp_host: string;
    smtp_port: number;
    smtp_username: string;
    smtp_password: string;
    use_tls: boolean;
    daily_limit: number;
    delay_seconds: number;
  }) =>
    request<{ account: SmtpAccount }>("/api/outbound/smtp", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  testSmtp: (id: number) =>
    request<{ ok: boolean; message: string }>(`/api/outbound/smtp/${id}/test`, { method: "POST" }),
  deleteSmtp: (id: number) =>
    request<{ ok: boolean }>(`/api/outbound/smtp/${id}`, { method: "DELETE" }),

  // Voice
  listVoices: () => request<{ voices: NeuralVoice[] }>("/api/voice/voices"),
  publicVoiceDemoTurn: (payload: {
    business_name: string;
    industry: string;
    city: string;
    services_knowledge: string;
    ai_persona_name: string;
    ai_voice_id: string;
    transcript: TranscriptEntry[];
    message: string;
  }) =>
    request<{
      reply: string;
      voice_id: string;
      should_end_call: boolean;
      extracted: {
        caller_name: string;
        caller_phone: string;
        caller_email: string;
        intent_summary: string;
        urgency: string;
        booked_slot: string;
        outcome: string;
      };
    }>("/api/voice/public-demo/turn", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  startVoiceSession: (payload: { client_id?: number; client_slug?: string; channel?: string }) =>
    request<{
      session_id: string;
      call_id: number;
      client_name: string;
      persona_name: string;
      voice_id: string;
      greeting: string;
    }>("/api/voice/session/start", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  sendVoiceTurn: (session_id: string, message: string) =>
    request<{
      reply: string;
      voice_id: string;
      should_end_call: boolean;
      call: CallLog;
    }>("/api/voice/session/turn", {
      method: "POST",
      body: JSON.stringify({ session_id, message }),
    }),

  listCalls: (params?: { client_id?: number | null; outcome?: string }) => {
    const qs = new URLSearchParams();
    if (params?.client_id) qs.set("client_id", String(params.client_id));
    if (params?.outcome && params.outcome !== "all") qs.set("outcome", params.outcome);
    const q = qs.toString();
    return request<{ calls: CallLog[] }>(`/api/voice/calls${q ? `?${q}` : ""}`);
  },

  deleteCall: (id: number) =>
    request<{ ok: boolean }>(`/api/voice/calls/${id}`, { method: "DELETE" }),

  // Portal
  portalStatus: (slug: string) =>
    request<{
      exists: boolean;
      client_name: string;
      industry: string;
      city: string;
      authenticated: boolean;
    }>(`/api/auth/portal/${slug}/status`),

  portalLogin: (slug: string, passcode: string) =>
    request<{ ok: boolean; client_name: string; slug: string }>(`/api/auth/portal/${slug}/login`, {
      method: "POST",
      body: JSON.stringify({ passcode }),
    }),

  portalLogout: (slug: string) =>
    request<{ ok: boolean }>(`/api/auth/portal/${slug}/logout`, { method: "POST" }),

  portalDashboard: (slug: string) =>
    request<{ client: Client; leads: Lead[]; calls: CallLog[] }>(`/api/portal/${slug}/dashboard`),

  portalUpdateKnowledge: (slug: string, payload: Partial<Client>) =>
    request<{ ok: boolean; client: Client }>(`/api/portal/${slug}/knowledge`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  // System
  diagnostics: () => request<DiagnosticsResponse>("/api/system/diagnostics"),
  updateSettings: (payload: { apify_token?: string; agency_name?: string; default_webhook?: string }) =>
    request<{ ok: boolean }>("/api/system/settings", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
