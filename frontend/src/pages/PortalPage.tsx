import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { motion } from "framer-motion";
import {
  Lock,
  PhoneCall,
  Mail,
  CalendarCheck2,
  Sliders,
  Code2,
  Mic,
  MicOff,
  Send,
  Copy,
  LogOut,
  Save,
  PhoneOff,
  CheckCircle2,
} from "lucide-react";
import { toast } from "sonner";
import { api, speakNeural, stopActiveAudio } from "../lib/api";
import { cn, formatRelativeTime, getSpeechRecognition, statusPillClasses } from "../lib/utils";
import type { CallLog, Client, Lead, NeuralVoice } from "../types";
import { BrandMark } from "../components/BrandMark";
import { VoiceWaveform } from "../components/VoiceWaveform";
import { SlideOver } from "../components/SlideOver";

export function PortalPage() {
  const { slug = "" } = useParams();
  const [checking, setChecking] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [authenticated, setAuthenticated] = useState(false);
  const [portalMeta, setPortalMeta] = useState<{ client_name: string; industry: string; city: string } | null>(null);
  const [passcode, setPasscode] = useState("");
  const [loggingIn, setLoggingIn] = useState(false);

  const [client, setClient] = useState<Client | null>(null);
  const [leads, setLeads] = useState<Lead[]>([]);
  const [calls, setCalls] = useState<CallLog[]>([]);
  const [voices, setVoices] = useState<NeuralVoice[]>([]);
  const [tab, setTab] = useState<"calls" | "leads" | "train" | "connect">("calls");
  const [inspectCall, setInspectCall] = useState<CallLog | null>(null);

  // Client knowledge form
  const [kForm, setKForm] = useState({
    ai_persona_name: "",
    ai_voice_id: "en-US-AvaNeural",
    greeting_message: "",
    business_hours: "",
    services_knowledge: "",
    forwarding_phone: "",
  });
  const [savingK, setSavingK] = useState(false);

  // Live portal voice tester
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [liveCall, setLiveCall] = useState<CallLog | null>(null);
  const [waveState, setWaveState] = useState<"idle" | "listening" | "thinking" | "speaking">("idle");
  const [msgText, setMsgText] = useState("");
  const recRef = useRef<any>(null);
  const inFlightRef = useRef(false);

  const loadDashboard = async () => {
    const res = await api.portalDashboard(slug);
    setClient(res.client);
    setLeads(res.leads);
    setCalls(res.calls);
    setKForm({
      ai_persona_name: res.client.ai_persona_name || "Ava",
      ai_voice_id: res.client.ai_voice_id || "en-US-AvaNeural",
      greeting_message: res.client.greeting_message || "",
      business_hours: res.client.business_hours || "",
      services_knowledge: res.client.services_knowledge || "",
      forwarding_phone: res.client.forwarding_phone || "",
    });
  };

  useEffect(() => {
    (async () => {
      try {
        const status = await api.portalStatus(slug);
        setPortalMeta({
          client_name: status.client_name,
          industry: status.industry,
          city: status.city,
        });
        if (status.authenticated) {
          setAuthenticated(true);
          await loadDashboard();
        }
        api.listVoices().then((r) => setVoices(r.voices)).catch(() => {});
      } catch {
        setNotFound(true);
      } finally {
        setChecking(false);
      }
    })();
  }, [slug]);

  const handlePortalLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoggingIn(true);
    try {
      await api.portalLogin(slug, passcode);
      setAuthenticated(true);
      await loadDashboard();
      toast.success("Portal unlocked");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Invalid access code");
    } finally {
      setLoggingIn(false);
    }
  };

  const handleSaveKnowledge = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingK(true);
    try {
      const res = await api.portalUpdateKnowledge(slug, kForm);
      setClient(res.client);
      toast.success("Receptionist knowledge updated live");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to save");
    } finally {
      setSavingK(false);
    }
  };

  const startTestCall = async () => {
    setWaveState("thinking");
    try {
      const res = await api.startVoiceSession({ client_slug: slug, channel: "web_demo" });
      setSessionId(res.session_id);
      setLiveCall({
        id: res.call_id,
        session_id: res.session_id,
        channel: "web_demo",
        caller_name: "",
        caller_phone: "",
        caller_email: "",
        intent_summary: "",
        urgency: "medium",
        booked_slot: "",
        outcome: "in_progress",
        duration_seconds: 0,
        recording_url: "",
        transcript: [{ role: "assistant", text: res.greeting }],
        created_at: new Date().toISOString(),
      });
      await speakNeural(
        res.greeting,
        res.voice_id,
        () => setWaveState("speaking"),
        () => setWaveState("idle"),
        res.audio_b64
      );
    } catch {
      setWaveState("idle");
      toast.error("Could not start call");
    }
  };

  const sendTestTurn = async (text: string) => {
    if (!text.trim() || !sessionId || inFlightRef.current) return;
    inFlightRef.current = true;
    setMsgText("");
    setWaveState("thinking");
    try {
      const res = await api.sendVoiceTurn(sessionId, text.trim());
      setLiveCall(res.call);
      loadDashboard().catch(() => {});
      await speakNeural(
        res.reply,
        res.voice_id,
        () => setWaveState("speaking"),
        () => setWaveState("idle"),
        res.audio_b64
      );
    } catch {
      setWaveState("idle");
    } finally {
      inFlightRef.current = false;
    }
  };

  const toggleMic = () => {
    if (waveState === "listening") {
      try {
        recRef.current?.stop();
      } catch {
        // ignore
      }
      return;
    }
    if (inFlightRef.current) return;
    const SR = getSpeechRecognition();
    if (!SR) {
      toast.info("Live mic requires Chrome or Edge");
      return;
    }
    stopActiveAudio();
    const rec = new SR();
    rec.lang = "en-US";
    rec.continuous = false;
    rec.interimResults = true;
    recRef.current = rec;
    let captured = "";
    let committed = false;
    setWaveState("listening");
    rec.onresult = (e: any) => {
      let full = "";
      for (let i = 0; i < e.results.length; i++) full += e.results[i][0].transcript;
      captured = full.trim();
      setMsgText(captured);
    };
    rec.onerror = () => setWaveState((curr) => (curr === "listening" ? "idle" : curr));
    rec.onend = () => {
      if (committed) return;
      committed = true;
      recRef.current = null;
      if (captured) sendTestTurn(captured);
      else setWaveState((curr) => (curr === "listening" ? "idle" : curr));
    };
    rec.start();
  };

  if (checking) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#09090B] font-mono text-xs text-zinc-400">
        Loading client portal...
      </div>
    );
  }

  if (notFound) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-[#09090B] px-4 text-center">
        <BrandMark className="mb-4 h-8 w-8" />
        <h1 className="text-lg font-semibold text-zinc-100">Portal Not Found</h1>
        <p className="mt-1 text-xs text-zinc-400">
          No client workspace matches <span className="font-mono">/portal/{slug}</span>.
        </p>
        <Link to="/" className="mt-5 rounded-lg bg-zinc-100 px-4 py-2 text-xs font-semibold text-zinc-950">
          Return Home
        </Link>
      </div>
    );
  }

  if (!authenticated) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-[#09090B] bg-architectural-grid px-4">
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          className="w-full max-w-sm rounded-2xl border border-white/[0.09] bg-[#101013] p-7 shadow-2xl"
        >
          <div className="flex items-center gap-2.5">
            <BrandMark />
            <div>
              <h1 className="text-sm font-semibold text-zinc-100">{portalMeta?.client_name}</h1>
              <p className="text-[11px] text-zinc-500">
                {[portalMeta?.industry, portalMeta?.city].filter(Boolean).join(" · ") || "Client Portal"}
              </p>
            </div>
          </div>

          <form onSubmit={handlePortalLogin} className="mt-6 space-y-4">
            <div>
              <label className="block text-xs text-zinc-400 mb-1.5">Client Access Code</label>
              <input
                required
                value={passcode}
                onChange={(e) => setPasscode(e.target.value)}
                placeholder="Enter your 6-character code"
                className="h-10 w-full rounded-lg border border-white/10 bg-[#09090B] px-3 font-mono text-sm uppercase tracking-widest text-zinc-100 outline-none focus:border-white/30"
              />
            </div>
            <button
              type="submit"
              disabled={loggingIn}
              className="flex h-10 w-full items-center justify-center gap-2 rounded-lg bg-zinc-100 text-xs font-semibold text-zinc-950 hover:bg-white disabled:opacity-50"
            >
              <Lock className="h-3.5 w-3.5" />
              {loggingIn ? "Verifying..." : "Open Client Portal"}
            </button>
          </form>
        </motion.div>
      </div>
    );
  }

  const origin = typeof window !== "undefined" ? window.location.origin : "";
  const widgetSnippet = `<script src="${origin}/widget/${slug}.js" async></script>`;

  return (
    <div className="min-h-screen bg-[#09090B] text-zinc-100">
      {/* Client Branded Header */}
      <header className="sticky top-0 z-30 border-b border-white/[0.07] bg-[#0B0B0E]/90 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-6">
          <div className="flex items-center gap-3">
            <BrandMark />
            <div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-semibold text-zinc-100">{client?.name}</span>
                <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/25 bg-emerald-500/10 px-2 py-0.5 font-mono text-[10px] text-emerald-400">
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                  24/7 ACTIVE
                </span>
              </div>
              <div className="text-[11px] text-zinc-500">
                {[client?.industry, client?.city].filter(Boolean).join(" · ")}
              </div>
            </div>
          </div>

          <button
            onClick={async () => {
              await api.portalLogout(slug);
              setAuthenticated(false);
              toast.success("Logged out of portal");
            }}
            className="inline-flex items-center gap-1.5 rounded-lg border border-white/10 px-3 py-1.5 text-xs text-zinc-400 hover:text-zinc-100"
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign Out
          </button>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-6 py-8 space-y-6">
        {/* Executive Client KPIs */}
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {[
            { label: "Calls Answered 24/7", val: client?.metrics.calls_total ?? 0, icon: PhoneCall, emerald: true },
            { label: "Appointments Booked", val: client?.metrics.calls_booked ?? 0, icon: CalendarCheck2, emerald: true },
            { label: "Prospects Contacted", val: client?.metrics.emails_sent ?? 0, icon: Mail },
            { label: "Interested Replies", val: client?.metrics.replies ?? 0, icon: CheckCircle2, emerald: true },
          ].map((k) => {
            const Icon = k.icon;
            return (
              <div key={k.label} className="rounded-xl border border-white/[0.08] bg-[#101013] p-5">
                <div className="flex items-center justify-between text-xs text-zinc-400">
                  <span>{k.label}</span>
                  <Icon className="h-4 w-4 text-zinc-500" />
                </div>
                <div
                  className={cn(
                    "mt-2.5 text-2xl font-semibold tabular-nums",
                    k.emerald ? "text-emerald-400" : "text-zinc-100"
                  )}
                >
                  {k.val.toLocaleString()}
                </div>
              </div>
            );
          })}
        </div>

        {/* Portal Tabs */}
        <div className="flex flex-wrap gap-1 rounded-xl border border-white/[0.08] bg-[#101013] p-1 w-fit">
          {[
            { id: "calls", label: "Captured Calls & Bookings", icon: PhoneCall },
            { id: "leads", label: "Outbound Pipeline", icon: Mail },
            { id: "train", label: "Test & Train My AI", icon: Sliders },
            { id: "connect", label: "Connect Phone & Website", icon: Code2 },
          ].map((t) => (
            <button
              key={t.id}
              onClick={() => setTab(t.id as any)}
              className={cn(
                "relative rounded-lg px-3.5 py-2 text-xs font-medium transition-colors",
                tab === t.id ? "text-zinc-950" : "text-zinc-400 hover:text-zinc-200"
              )}
            >
              {tab === t.id && (
                <motion.span
                  layoutId="portalTabPill"
                  transition={{ type: "spring", stiffness: 420, damping: 32 }}
                  className="absolute inset-0 rounded-lg bg-zinc-100"
                />
              )}
              <span className="relative z-10">{t.label}</span>
            </button>
          ))}
        </div>

        {/* TAB 1: CALLS */}
        {tab === "calls" && (
          <div className="overflow-hidden rounded-2xl border border-white/[0.08] bg-[#101013]">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-white/[0.07] bg-[#0D0D10] font-mono text-[10px] uppercase text-zinc-500">
                    <th className="px-4 py-3">Caller</th>
                    <th className="px-4 py-3">Callback Phone</th>
                    <th className="px-4 py-3">Inquiry Summary</th>
                    <th className="px-4 py-3">Booked Slot</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3 text-right">When</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/[0.06]">
                  {calls.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="px-4 py-14 text-center text-zinc-500">
                        No calls logged yet. Try testing your receptionist in the &ldquo;Test &amp; Train My AI&rdquo; tab.
                      </td>
                    </tr>
                  ) : (
                    calls.map((c) => (
                      <tr
                        key={c.id}
                        onClick={() => setInspectCall(c)}
                        className="cursor-pointer hover:bg-white/[0.025]"
                      >
                        <td className="px-4 py-3.5 font-medium text-zinc-100">
                          {c.caller_name || "Inbound Caller"}
                        </td>
                        <td className="px-4 py-3.5 font-mono text-zinc-300">{c.caller_phone || "—"}</td>
                        <td className="px-4 py-3.5 max-w-[280px] truncate text-zinc-400">
                          {c.intent_summary || "—"}
                        </td>
                        <td className="px-4 py-3.5 font-medium text-emerald-400">
                          {c.booked_slot || "—"}
                        </td>
                        <td className="px-4 py-3.5">
                          <span
                            className={cn(
                              "rounded-full border px-2 py-0.5 font-mono text-[10px] uppercase",
                              statusPillClasses(c.outcome)
                            )}
                          >
                            {c.outcome}
                          </span>
                        </td>
                        <td className="px-4 py-3.5 text-right text-[11px] text-zinc-500">
                          {formatRelativeTime(c.created_at)}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* TAB 2: OUTBOUND LEADS */}
        {tab === "leads" && (
          <div className="overflow-hidden rounded-2xl border border-white/[0.08] bg-[#101013]">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-white/[0.07] bg-[#0D0D10] font-mono text-[10px] uppercase text-zinc-500">
                    <th className="px-4 py-3">Prospect Business</th>
                    <th className="px-4 py-3">City</th>
                    <th className="px-4 py-3">Outreach Subject</th>
                    <th className="px-4 py-3">Reply</th>
                    <th className="px-4 py-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/[0.06]">
                  {leads.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="px-4 py-14 text-center text-zinc-500">
                        Outbound prospecting campaigns for {client?.name} will appear here as they run.
                      </td>
                    </tr>
                  ) : (
                    leads.map((l) => (
                      <tr key={l.id}>
                        <td className="px-4 py-3.5">
                          <div className="font-medium text-zinc-100">{l.business_name}</div>
                          <div className="font-mono text-[11px] text-zinc-500">{l.email || "—"}</div>
                        </td>
                        <td className="px-4 py-3.5 text-zinc-400">{l.city || "—"}</td>
                        <td className="px-4 py-3.5 max-w-[240px] truncate text-zinc-300">
                          {l.email_subject || "—"}
                        </td>
                        <td className="px-4 py-3.5 max-w-[240px] truncate text-emerald-300">
                          {l.reply_snippet || "—"}
                        </td>
                        <td className="px-4 py-3.5">
                          <span
                            className={cn(
                              "rounded-full border px-2 py-0.5 font-mono text-[10px] uppercase",
                              statusPillClasses(l.email_status)
                            )}
                          >
                            {l.email_status}
                          </span>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* TAB 3: TEST & TRAIN MY AI */}
        {tab === "train" && (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <form
              onSubmit={handleSaveKnowledge}
              className="rounded-2xl border border-white/[0.08] bg-[#101013] p-6 space-y-4 lg:col-span-6"
            >
              <h2 className="text-sm font-semibold text-zinc-100">Receptionist Script &amp; FAQs</h2>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs text-zinc-400 mb-1">Assistant Name</label>
                  <input
                    value={kForm.ai_persona_name}
                    onChange={(e) => setKForm({ ...kForm, ai_persona_name: e.target.value })}
                    className="h-9 w-full rounded-lg border border-white/10 bg-[#09090B] px-3 text-xs text-zinc-100 outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs text-zinc-400 mb-1">Voice</label>
                  <select
                    value={kForm.ai_voice_id}
                    onChange={(e) => setKForm({ ...kForm, ai_voice_id: e.target.value })}
                    className="h-9 w-full rounded-lg border border-white/10 bg-[#09090B] px-2.5 text-xs text-zinc-100 outline-none"
                  >
                    {(voices.length
                      ? voices
                      : [{ id: "en-US-AvaNeural", label: "Ava (US Female)", locale: "en-US" }]
                    ).map((v) => (
                      <option key={v.id} value={v.id}>
                        {v.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              <div>
                <label className="block text-xs text-zinc-400 mb-1">Business Hours</label>
                <input
                  value={kForm.business_hours}
                  onChange={(e) => setKForm({ ...kForm, business_hours: e.target.value })}
                  className="h-9 w-full rounded-lg border border-white/10 bg-[#09090B] px-3 text-xs text-zinc-100 outline-none"
                />
              </div>
              <div>
                <label className="block text-xs text-zinc-400 mb-1">Opening Greeting</label>
                <input
                  value={kForm.greeting_message}
                  onChange={(e) => setKForm({ ...kForm, greeting_message: e.target.value })}
                  className="h-9 w-full rounded-lg border border-white/10 bg-[#09090B] px-3 text-xs text-zinc-100 outline-none"
                />
              </div>
              <div>
                <label className="block text-xs text-zinc-400 mb-1">Services, Pricing &amp; Policies</label>
                <textarea
                  rows={5}
                  value={kForm.services_knowledge}
                  onChange={(e) => setKForm({ ...kForm, services_knowledge: e.target.value })}
                  className="w-full rounded-lg border border-white/10 bg-[#09090B] p-3 text-xs text-zinc-100 outline-none"
                />
              </div>
              <button
                type="submit"
                disabled={savingK}
                className="inline-flex items-center gap-1.5 rounded-lg bg-zinc-100 px-4 py-2 text-xs font-semibold text-zinc-950 hover:bg-white"
              >
                <Save className="h-3.5 w-3.5" />
                {savingK ? "Updating..." : "Save Live Changes"}
              </button>
            </form>

            {/* Live Tester */}
            <div className="flex flex-col overflow-hidden rounded-2xl border border-white/[0.08] bg-[#101013] lg:col-span-6">
              <div className="flex items-center justify-between border-b border-white/[0.07] px-5 py-3.5">
                <span className="text-xs font-semibold text-zinc-200">
                  Live Test Call ({kForm.ai_persona_name || "Ava"})
                </span>
                {!sessionId ? (
                  <button
                    onClick={startTestCall}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500 px-3.5 py-1.5 text-xs font-semibold text-zinc-950"
                  >
                    <PhoneCall className="h-3.5 w-3.5" />
                    Call My Receptionist
                  </button>
                ) : (
                  <button
                    onClick={() => {
                      stopActiveAudio();
                      setSessionId(null);
                      setWaveState("idle");
                    }}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-1.5 text-xs text-rose-300"
                  >
                    <PhoneOff className="h-3.5 w-3.5" />
                    End
                  </button>
                )}
              </div>

              <div className="flex items-center justify-between border-b border-white/[0.06] bg-[#0B0B0D] px-5 py-2.5">
                <span className="font-mono text-[11px] text-zinc-400">
                  {waveState === "idle" ? (sessionId ? "Connected" : "Ready") : `${waveState}...`}
                </span>
                <VoiceWaveform state={waveState} bars={14} className="h-7" />
              </div>

              <div className="h-[260px] overflow-y-auto p-4 space-y-2.5">
                {!liveCall ? (
                  <p className="py-16 text-center text-xs text-zinc-500">
                    Click &ldquo;Call My Receptionist&rdquo; to hear how {kForm.ai_persona_name || "Ava"} handles your customers.
                  </p>
                ) : (
                  liveCall.transcript.map((m, i) => (
                    <div
                      key={i}
                      className={cn(
                        "max-w-[85%] rounded-xl px-3 py-2 text-xs",
                        m.role === "caller"
                          ? "ml-auto bg-zinc-100 text-zinc-950 font-medium"
                          : "border border-white/[0.08] bg-[#16161A] text-zinc-200"
                      )}
                    >
                      {m.text}
                    </div>
                  ))
                )}
              </div>

              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  sendTestTurn(msgText);
                }}
                className="flex items-center gap-2 border-t border-white/[0.08] p-3"
              >
                <button
                  type="button"
                  disabled={!sessionId}
                  onClick={toggleMic}
                  className="flex h-9 w-9 items-center justify-center rounded-lg border border-white/10 bg-zinc-900 text-zinc-300 disabled:opacity-40"
                >
                  {waveState === "listening" ? <MicOff className="h-4 w-4 text-emerald-400" /> : <Mic className="h-4 w-4" />}
                </button>
                <input
                  disabled={!sessionId}
                  value={msgText}
                  onChange={(e) => setMsgText(e.target.value)}
                  placeholder="Speak or type as a customer..."
                  className="h-9 flex-1 rounded-lg border border-white/10 bg-zinc-950 px-3 text-xs text-zinc-100 outline-none disabled:opacity-40"
                />
                <button
                  type="submit"
                  disabled={!sessionId || !msgText.trim()}
                  className="flex h-9 items-center gap-1 rounded-lg bg-zinc-100 px-3 text-xs font-semibold text-zinc-950 disabled:opacity-40"
                >
                  <Send className="h-3.5 w-3.5" />
                </button>
              </form>
            </div>
          </div>
        )}

        {/* TAB 4: CONNECT PHONE & WEBSITE */}
        {tab === "connect" && (
          <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
            <div className="rounded-2xl border border-white/[0.08] bg-[#101013] p-6 space-y-3">
              <h3 className="text-sm font-semibold text-zinc-100">1. Forward Missed Phone Calls</h3>
              <p className="text-xs leading-relaxed text-zinc-400">
                Keep your existing business phone number. Simply enable conditional call forwarding
                (when busy or unanswered) to your dedicated AI line:
              </p>
              <div className="rounded-xl border border-white/10 bg-[#09090B] p-4 font-mono text-sm text-emerald-400">
                {client?.twilio_number || "Assigned upon activation by your account manager"}
              </div>
              <p className="text-[11px] text-zinc-500">
                On most US/UK mobile &amp; office lines, dial <code className="text-zinc-300">*71 [AI Number]</code> and press Call to activate unanswered call forwarding in 10 seconds.
              </p>
            </div>

            <div className="rounded-2xl border border-white/[0.08] bg-[#101013] p-6 space-y-3">
              <h3 className="text-sm font-semibold text-zinc-100">2. Add to Your Website (1 Line)</h3>
              <p className="text-xs leading-relaxed text-zinc-400">
                Paste this single snippet into your website footer so visitors can speak to your 24/7
                AI receptionist directly from your site:
              </p>
              <div className="flex items-center gap-2 rounded-xl border border-white/10 bg-[#09090B] p-3.5">
                <code className="flex-1 truncate font-mono text-[11px] text-zinc-200">
                  {widgetSnippet}
                </code>
                <button
                  onClick={() => {
                    navigator.clipboard.writeText(widgetSnippet);
                    toast.success("Copied website widget code");
                  }}
                  className="text-zinc-400 hover:text-white"
                >
                  <Copy className="h-4 w-4" />
                </button>
              </div>
            </div>
          </div>
        )}
      </main>

      <SlideOver
        open={Boolean(inspectCall)}
        onClose={() => setInspectCall(null)}
        title={inspectCall?.caller_name || "Call Details"}
        subtitle={inspectCall?.booked_slot || inspectCall?.caller_phone || ""}
      >
        {inspectCall && (
          <div className="space-y-4">
            {inspectCall.intent_summary && (
              <div className="rounded-xl border border-white/[0.07] bg-[#121215] p-3.5 text-xs text-zinc-200">
                {inspectCall.intent_summary}
              </div>
            )}
            <div className="space-y-2">
              {inspectCall.transcript.map((t, i) => (
                <div
                  key={i}
                  className={cn(
                    "rounded-xl px-3.5 py-2.5 text-xs leading-relaxed",
                    t.role === "caller"
                      ? "ml-8 bg-zinc-100 text-zinc-950 font-medium"
                      : "mr-8 border border-white/[0.08] bg-[#141418] text-zinc-200"
                  )}
                >
                  {t.text}
                </div>
              ))}
            </div>
          </div>
        )}
      </SlideOver>
    </div>
  );
}
