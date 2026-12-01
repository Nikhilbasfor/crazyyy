import { useEffect, useRef, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import {
  PhoneCall,
  PhoneOff,
  Mic,
  MicOff,
  Send,
  Volume2,
  VolumeX,
  Copy,
  Trash2,
  FileText,
  Radio,
  Code2,
  CheckCircle2,
  PhoneForwarded,
} from "lucide-react";
import { toast } from "sonner";
import { api, speakNeural, stopActiveAudio } from "../../lib/api";
import { cn, formatRelativeTime, getSpeechRecognition, statusPillClasses } from "../../lib/utils";
import type { CallLog } from "../../types";
import type { AdminOutletContext } from "../AdminLayout";
import { VoiceWaveform } from "../../components/VoiceWaveform";
import { SlideOver } from "../../components/SlideOver";

export function VoiceStudioPage() {
  const { clients, selectedClientId } = useOutletContext<AdminOutletContext>();
  const [tab, setTab] = useState<"simulator" | "logs" | "deploy">("simulator");

  // Simulator state
  const [simClientId, setSimClientId] = useState<number>(selectedClientId || clients[0]?.id || 0);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [activeVoiceId, setActiveVoiceId] = useState("en-US-AvaNeural");
  const [liveCall, setLiveCall] = useState<CallLog | null>(null);
  const [waveState, setWaveState] = useState<"idle" | "listening" | "thinking" | "speaking">("idle");
  const [muted, setMuted] = useState(false);
  const [inputText, setInputText] = useState("");
  const recRef = useRef<any>(null);
  const inFlightRef = useRef(false);
  const endRef = useRef<HTMLDivElement>(null);

  // Logs state
  const [calls, setCalls] = useState<CallLog[]>([]);
  const [loadingCalls, setLoadingCalls] = useState(true);
  const [outcomeFilter, setOutcomeFilter] = useState("all");
  const [inspectCall, setInspectCall] = useState<CallLog | null>(null);

  useEffect(() => {
    if (selectedClientId) setSimClientId(selectedClientId);
    else if (!simClientId && clients[0]) setSimClientId(clients[0].id);
  }, [selectedClientId, clients]);

  const loadCalls = async () => {
    setLoadingCalls(true);
    try {
      const res = await api.listCalls({ client_id: selectedClientId, outcome: outcomeFilter });
      setCalls(res.calls);
    } finally {
      setLoadingCalls(false);
    }
  };

  useEffect(() => {
    loadCalls();
  }, [selectedClientId, outcomeFilter]);

  const simClient = clients.find((c) => c.id === simClientId) || clients[0] || null;

  const startLiveSession = async () => {
    if (!simClient) {
      toast.error("Create a Client Workspace first to launch their AI voice line.");
      return;
    }
    setWaveState("thinking");
    try {
      const res = await api.startVoiceSession({ client_id: simClient.id, channel: "web_demo" });
      setSessionId(res.session_id);
      setActiveVoiceId(res.voice_id);
      setLiveCall({
        id: res.call_id,
        client_id: simClient.id,
        client_name: simClient.name,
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
      loadCalls();

      if (!muted) {
        await speakNeural(
          res.greeting,
          res.voice_id,
          () => setWaveState("speaking"),
          () => setWaveState("idle"),
          res.audio_b64
        );
      } else {
        setWaveState("idle");
      }
    } catch (err) {
      setWaveState("idle");
      toast.error(err instanceof Error ? err.message : "Could not start voice session");
    }
  };

  const endLiveSession = () => {
    stopActiveAudio();
    try {
      recRef.current?.abort?.();
      recRef.current?.stop?.();
    } catch {
      // ignore
    }
    recRef.current = null;
    inFlightRef.current = false;
    setSessionId(null);
    setWaveState("idle");
    loadCalls();
  };

  const sendTurn = async (text: string) => {
    const clean = text.trim();
    if (!clean || inFlightRef.current) return;
    if (!sessionId) {
      toast.error("Click 'Start Live Call' first.");
      return;
    }
    inFlightRef.current = true;
    setInputText("");
    setWaveState("thinking");
    setLiveCall((prev) =>
      prev
        ? { ...prev, transcript: [...prev.transcript, { role: "caller", text: clean }] }
        : prev
    );
    setTimeout(() => endRef.current?.scrollIntoView({ behavior: "smooth" }), 40);

    try {
      const res = await api.sendVoiceTurn(sessionId, clean);
      setLiveCall(res.call);
      setTimeout(() => endRef.current?.scrollIntoView({ behavior: "smooth" }), 50);
      loadCalls().catch(() => {});

      if (!muted) {
        await speakNeural(
          res.reply,
          res.voice_id || activeVoiceId,
          () => setWaveState("speaking"),
          () => setWaveState("idle"),
          res.audio_b64
        );
      } else {
        setWaveState("idle");
      }
    } catch (err) {
      setWaveState("idle");
      toast.error(err instanceof Error ? err.message : "Turn failed");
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
      toast.info("Browser speech recognition requires Chrome or Edge.");
      return;
    }
    stopActiveAudio();
    try {
      recRef.current?.abort?.();
    } catch {
      // ignore
    }

    const rec = new SR();
    rec.lang = activeVoiceId.startsWith("en-GB") ? "en-GB" : "en-US";
    rec.continuous = false;
    rec.interimResults = true;
    rec.maxAlternatives = 1;
    recRef.current = rec;

    let capturedTranscript = "";
    let committed = false;

    setWaveState("listening");

    rec.onresult = (event: any) => {
      let full = "";
      for (let i = 0; i < event.results.length; i++) {
        full += event.results[i][0].transcript;
      }
      capturedTranscript = full.trim();
      setInputText(capturedTranscript);
    };

    rec.onerror = (ev: any) => {
      if (ev?.error !== "aborted" && ev?.error !== "no-speech") {
        toast.error("Mic input cancelled");
      }
      setWaveState((curr) => (curr === "listening" ? "idle" : curr));
    };

    rec.onend = () => {
      if (committed) return;
      committed = true;
      recRef.current = null;
      if (capturedTranscript) {
        sendTurn(capturedTranscript);
      } else {
        setWaveState((curr) => (curr === "listening" ? "idle" : curr));
      }
    };

    rec.start();
  };

  const copyText = (val: string, label: string) => {
    navigator.clipboard.writeText(val);
    toast.success(`Copied ${label}`);
  };

  const origin = typeof window !== "undefined" ? window.location.origin : "";
  const twilioUrl = simClient ? `${origin}/api/voice/twilio/incoming/${simClient.slug}` : "";
  const vapiUrl = simClient ? `${origin}/api/voice/vapi/webhook?client_slug=${simClient.slug}` : "";
  const widgetScript = simClient
    ? `<script src="${origin}/widget/${simClient.slug}.js" async></script>`
    : "";

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      {/* Header + Tabs */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-zinc-100">
            24/7 AI Voice Receptionist
          </h1>
          <p className="mt-1 text-xs text-zinc-400">
            Test client phone lines live with neural voice, review call transcripts, and connect Twilio or website widgets.
          </p>
        </div>

        <div className="flex items-center gap-1 rounded-xl border border-white/[0.08] bg-[#101013] p-1">
          {[
            { id: "simulator", label: "Live Simulator" },
            { id: "logs", label: `Call Logs (${calls.length})` },
            { id: "deploy", label: "Phone & Widget Setup" },
          ].map((t) => (
            <button
              key={t.id}
              onClick={() => setTab(t.id as "simulator" | "logs" | "deploy")}
              className={cn(
                "relative rounded-lg px-3.5 py-1.5 text-xs font-medium transition-colors",
                tab === t.id ? "text-zinc-950" : "text-zinc-400 hover:text-zinc-200"
              )}
            >
              {tab === t.id && (
                <motion.span
                  layoutId="voiceTabPill"
                  transition={{ type: "spring", stiffness: 420, damping: 32 }}
                  className="absolute inset-0 rounded-lg bg-zinc-100"
                />
              )}
              <span className="relative z-10">{t.label}</span>
            </button>
          ))}
        </div>
      </div>

      {/* TAB 1: LIVE SIMULATOR */}
      {tab === "simulator" && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Left Call Desk */}
          <div className="flex flex-col overflow-hidden rounded-2xl border border-white/[0.08] bg-[#101013] lg:col-span-7">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/[0.07] bg-[#131317] px-5 py-3.5">
              <div className="flex items-center gap-2.5">
                <Radio className={cn("h-4 w-4", sessionId ? "text-emerald-400 animate-pulse" : "text-zinc-500")} />
                <select
                  value={simClientId}
                  onChange={(e) => {
                    endLiveSession();
                    setSimClientId(Number(e.target.value));
                  }}
                  className="rounded-lg border border-white/10 bg-[#09090B] px-3 py-1.5 text-xs font-medium text-zinc-100 outline-none"
                >
                  {clients.length === 0 && <option value={0}>Create a Client first</option>}
                  {clients.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name} ({c.ai_persona_name})
                    </option>
                  ))}
                </select>
              </div>

              <div className="flex items-center gap-2">
                <button
                  onClick={() => {
                    setMuted((m) => !m);
                    if (!muted) stopActiveAudio();
                  }}
                  className="rounded-lg border border-white/10 bg-zinc-900 p-2 text-zinc-400 hover:text-white"
                >
                  {muted ? <VolumeX className="h-4 w-4" /> : <Volume2 className="h-4 w-4" />}
                </button>
                {!sessionId ? (
                  <button
                    onClick={startLiveSession}
                    disabled={!simClient}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500 px-4 py-2 text-xs font-semibold text-zinc-950 transition hover:bg-emerald-400 disabled:opacity-40"
                  >
                    <PhoneCall className="h-3.5 w-3.5" />
                    Start Live Call
                  </button>
                ) : (
                  <button
                    onClick={endLiveSession}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-rose-500/30 bg-rose-500/10 px-4 py-2 text-xs font-medium text-rose-300 hover:bg-rose-500/20"
                  >
                    <PhoneOff className="h-3.5 w-3.5" />
                    Hang Up
                  </button>
                )}
              </div>
            </div>

            <div className="flex items-center justify-between border-b border-white/[0.06] bg-[#0B0B0D] px-5 py-3">
              <span className="font-mono text-[11px] text-zinc-400">
                {waveState === "speaking"
                  ? `${simClient?.ai_persona_name || "AI"} speaking...`
                  : waveState === "listening"
                    ? "Listening — speak your full sentence, then pause (or click mic to send)..."
                    : waveState === "thinking"
                      ? "Generating reply..."
                      : sessionId
                        ? `Connected · Single-Turn Voice v1.2`
                        : "Ready — calls placed here save live to Supabase & Client Portal"}
              </span>
              <VoiceWaveform state={waveState} bars={16} className="h-8" />
            </div>

            <div className="h-[340px] overflow-y-auto px-5 py-4 space-y-3">
              {!liveCall ? (
                <div className="flex h-full flex-col items-center justify-center text-center">
                  <PhoneCall className="h-6 w-6 text-zinc-600 mb-2" />
                  <p className="text-sm font-medium text-zinc-300">
                    {simClient ? `Ready to dial ${simClient.name}` : "No client workspace selected"}
                  </p>
                  <p className="mt-1 max-w-sm text-xs text-zinc-500">
                    Every test call tests the client&apos;s exact knowledge base, plays real neural audio,
                    and writes the transcript &amp; captured lead into Supabase.
                  </p>
                </div>
              ) : (
                <AnimatePresence initial={false}>
                  {liveCall.transcript.map((m, i) => (
                    <motion.div
                      key={i}
                      initial={{ opacity: 0, y: 6 }}
                      animate={{ opacity: 1, y: 0 }}
                      className={cn("flex", m.role === "caller" ? "justify-end" : "justify-start")}
                    >
                      <div
                        className={cn(
                          "max-w-[84%] rounded-xl px-3.5 py-2.5 text-xs leading-relaxed",
                          m.role === "caller"
                            ? "bg-zinc-100 text-zinc-950 font-medium rounded-br-sm"
                            : "border border-white/[0.08] bg-[#16161A] text-zinc-200 rounded-bl-sm"
                        )}
                      >
                        <div className="mb-0.5 font-mono text-[10px] uppercase opacity-60">
                          {m.role === "caller" ? "Caller" : simClient?.ai_persona_name || "Receptionist"}
                        </div>
                        {m.text}
                      </div>
                    </motion.div>
                  ))}
                </AnimatePresence>
              )}
              <div ref={endRef} />
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                sendTurn(inputText);
              }}
              className="flex items-center gap-2 border-t border-white/[0.08] bg-[#0D0D10] p-3.5"
            >
              <button
                type="button"
                disabled={!sessionId}
                onClick={toggleMic}
                className={cn(
                  "flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border transition disabled:opacity-40",
                  waveState === "listening"
                    ? "border-emerald-500 bg-emerald-500/20 text-emerald-300"
                    : "border-white/10 bg-zinc-900 text-zinc-300 hover:text-white"
                )}
              >
                {waveState === "listening" ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
              </button>
              <input
                value={inputText}
                disabled={!sessionId}
                onChange={(e) => setInputText(e.target.value)}
                placeholder={sessionId ? "Speak into mic or type caller response..." : "Start a live call above..."}
                className="h-9 flex-1 rounded-lg border border-white/10 bg-zinc-950 px-3 text-xs text-zinc-100 outline-none disabled:opacity-50"
              />
              <button
                type="submit"
                disabled={!sessionId || !inputText.trim() || waveState === "thinking"}
                className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-zinc-100 px-4 text-xs font-semibold text-zinc-950 hover:bg-white disabled:opacity-40"
              >
                <Send className="h-3.5 w-3.5" />
                Send
              </button>
            </form>
          </div>

          {/* Right Live Extraction Panel */}
          <div className="rounded-2xl border border-white/[0.08] bg-[#101013] p-5 lg:col-span-5 space-y-4">
            <div className="flex items-center justify-between">
              <span className="font-mono text-[11px] uppercase tracking-wider text-zinc-400">
                Real-Time Database Record
              </span>
              {liveCall && (
                <span
                  className={cn(
                    "rounded-full border px-2 py-0.5 font-mono text-[10px] uppercase",
                    statusPillClasses(liveCall.outcome)
                  )}
                >
                  {liveCall.outcome.replace("_", " ")}
                </span>
              )}
            </div>

            <div className="space-y-3 text-xs">
              {[
                { label: "Caller Name", val: liveCall?.caller_name },
                { label: "Callback Phone", val: liveCall?.caller_phone, mono: true },
                { label: "Caller Email", val: liveCall?.caller_email, mono: true },
                { label: "Booked Appointment Slot", val: liveCall?.booked_slot, highlight: true },
                { label: "Captured Intent Summary", val: liveCall?.intent_summary },
              ].map((row) => (
                <div key={row.label} className="rounded-xl border border-white/[0.06] bg-[#0B0B0D] p-3">
                  <div className="font-mono text-[10px] uppercase text-zinc-500">{row.label}</div>
                  <div
                    className={cn(
                      "mt-1",
                      row.mono && "font-mono",
                      row.highlight ? "text-emerald-400 font-medium" : "text-zinc-200"
                    )}
                  >
                    {row.val || <span className="text-zinc-600 font-sans">Waiting for caller...</span>}
                  </div>
                </div>
              ))}
            </div>

            {simClient && (
              <div className="rounded-xl border border-white/[0.06] bg-zinc-950 p-3.5 text-[11px] text-zinc-400">
                <div className="font-mono text-[10px] uppercase text-zinc-500 mb-1">
                  Loaded Business Context ({simClient.name})
                </div>
                <p className="line-clamp-4 leading-relaxed">
                  {simClient.services_knowledge || "Default industry knowledge active. Add FAQs & pricing in Clients tab."}
                </p>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 2: CALL LOGS CRM */}
      {tab === "logs" && (
        <div className="space-y-4">
          <div className="flex items-center justify-between gap-3">
            <select
              value={outcomeFilter}
              onChange={(e) => setOutcomeFilter(e.target.value)}
              className="h-9 rounded-lg border border-white/10 bg-[#101013] px-3 text-xs text-zinc-300 outline-none"
            >
              <option value="all">All Call Outcomes</option>
              <option value="booked">Booked</option>
              <option value="qualified">Qualified</option>
              <option value="answered">Answered</option>
              <option value="in_progress">In Progress</option>
            </select>
            <span className="font-mono text-[11px] text-zinc-500">{calls.length} recorded calls</span>
          </div>

          <div className="overflow-hidden rounded-2xl border border-white/[0.08] bg-[#101013]">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-white/[0.07] bg-[#0D0D10] font-mono text-[10px] uppercase tracking-wider text-zinc-500">
                    <th className="px-4 py-3">Caller</th>
                    <th className="px-4 py-3">Client</th>
                    <th className="px-4 py-3">Need / Summary</th>
                    <th className="px-4 py-3">Booked Slot</th>
                    <th className="px-4 py-3">Outcome</th>
                    <th className="px-4 py-3 text-right">Time</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/[0.06]">
                  {loadingCalls ? (
                    <tr>
                      <td colSpan={6} className="px-4 py-12 text-center text-zinc-500">
                        Loading calls...
                      </td>
                    </tr>
                  ) : calls.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="px-4 py-14 text-center text-zinc-500">
                        No calls recorded yet. Place a live test call in the Simulator tab.
                      </td>
                    </tr>
                  ) : (
                    calls.map((c) => (
                      <tr
                        key={c.id}
                        onClick={() => setInspectCall(c)}
                        className="cursor-pointer transition hover:bg-white/[0.025]"
                      >
                        <td className="px-4 py-3.5">
                          <div className="font-medium text-zinc-100">
                            {c.caller_name || "Unnamed Caller"}
                          </div>
                          <div className="font-mono text-[11px] text-zinc-500">
                            {c.caller_phone || c.channel}
                          </div>
                        </td>
                        <td className="px-4 py-3.5 text-zinc-300">{c.client_name}</td>
                        <td className="px-4 py-3.5 max-w-[260px] truncate text-zinc-400">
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
        </div>
      )}

      {/* TAB 3: TWILIO / VAPI & WIDGET SETUP */}
      {tab === "deploy" && (
        <div className="space-y-5">
          <div className="flex items-center gap-3">
            <label className="text-xs text-zinc-400">Deployment Config For:</label>
            <select
              value={simClientId}
              onChange={(e) => setSimClientId(Number(e.target.value))}
              className="h-9 rounded-lg border border-white/10 bg-[#101013] px-3 text-xs text-zinc-100 outline-none"
            >
              {clients.length === 0 && <option value={0}>Create a client first</option>}
              {clients.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>

          {!simClient ? (
            <div className="rounded-2xl border border-dashed border-white/10 p-10 text-center text-xs text-zinc-500">
              Create a Client Workspace first to generate Twilio webhook URLs and embeddable widgets.
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
              {/* Twilio Real Phone Setup */}
              <div className="rounded-2xl border border-white/[0.08] bg-[#101013] p-6 space-y-4">
                <div className="flex items-center gap-2 text-emerald-400">
                  <PhoneForwarded className="h-4 w-4" />
                  <h3 className="text-sm font-semibold text-zinc-100">
                    Option A: Live Phone Number (Twilio / Vapi)
                  </h3>
                </div>
                <p className="text-xs leading-relaxed text-zinc-400">
                  Buy a local US/UK number on Twilio ($1.15/mo) and paste this exact webhook under{" "}
                  <span className="text-zinc-200">Voice Configuration → A Call Comes In (POST)</span>.
                  Then ask the client to dial <span className="font-mono text-zinc-200">*71 + Twilio Number</span>{" "}
                  for busy/unanswered call forwarding.
                </p>

                <div>
                  <label className="block font-mono text-[10px] uppercase text-zinc-500 mb-1">
                    Twilio Voice Webhook (POST)
                  </label>
                  <div className="flex items-center gap-2 rounded-lg border border-white/10 bg-[#09090B] px-3 py-2">
                    <code className="flex-1 truncate font-mono text-[11px] text-emerald-300">
                      {twilioUrl}
                    </code>
                    <button
                      onClick={() => copyText(twilioUrl, "Twilio Webhook URL")}
                      className="text-zinc-400 hover:text-white"
                    >
                      <Copy className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>

                <div>
                  <label className="block font-mono text-[10px] uppercase text-zinc-500 mb-1">
                    Vapi.ai Server URL Webhook (Optional)
                  </label>
                  <div className="flex items-center gap-2 rounded-lg border border-white/10 bg-[#09090B] px-3 py-2">
                    <code className="flex-1 truncate font-mono text-[11px] text-zinc-300">
                      {vapiUrl}
                    </code>
                    <button
                      onClick={() => copyText(vapiUrl, "Vapi Webhook URL")}
                      className="text-zinc-400 hover:text-white"
                    >
                      <Copy className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              </div>

              {/* 1-Line Website Widget */}
              <div className="rounded-2xl border border-white/[0.08] bg-[#101013] p-6 space-y-4">
                <div className="flex items-center gap-2 text-zinc-200">
                  <Code2 className="h-4 w-4 text-emerald-400" />
                  <h3 className="text-sm font-semibold text-zinc-100">
                    Option B: 1-Line Website Voice Widget ($0)
                  </h3>
                </div>
                <p className="text-xs leading-relaxed text-zinc-400">
                  Paste this single tag before <code className="text-zinc-200">&lt;/body&gt;</code> on the
                  client&apos;s WordPress, Shopify, Webflow, or HTML site. Visitors can speak directly to{" "}
                  {simClient.ai_persona_name} 24/7 and every captured lead lands straight in Supabase &amp; their Client Portal.
                </p>

                <div>
                  <label className="block font-mono text-[10px] uppercase text-zinc-500 mb-1">
                    Embed Script Tag
                  </label>
                  <div className="flex items-center gap-2 rounded-lg border border-white/10 bg-[#09090B] px-3 py-2.5">
                    <code className="flex-1 truncate font-mono text-[11px] text-zinc-200">
                      {widgetScript}
                    </code>
                    <button
                      onClick={() => copyText(widgetScript, "Widget Script")}
                      className="text-zinc-400 hover:text-white"
                    >
                      <Copy className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>

                <div className="flex items-center gap-2 rounded-lg border border-emerald-500/15 bg-emerald-500/[0.05] px-3 py-2 text-[11px] text-emerald-300">
                  <CheckCircle2 className="h-4 w-4 shrink-0" />
                  Works on any domain — zero Twilio cost required.
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Call Transcript Slide-Over */}
      <SlideOver
        open={Boolean(inspectCall)}
        onClose={() => setInspectCall(null)}
        title={inspectCall?.caller_name || "Call Transcript"}
        subtitle={
          inspectCall
            ? `${inspectCall.client_name} · ${inspectCall.channel} · ${formatRelativeTime(inspectCall.created_at)}`
            : undefined
        }
      >
        {inspectCall && (
          <div className="space-y-5 pb-8">
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="rounded-xl border border-white/[0.07] bg-[#121215] p-3">
                <span className="block font-mono text-[10px] text-zinc-500">PHONE</span>
                <span className="mt-1 block font-mono text-zinc-100">
                  {inspectCall.caller_phone || "—"}
                </span>
              </div>
              <div className="rounded-xl border border-white/[0.07] bg-[#121215] p-3">
                <span className="block font-mono text-[10px] text-zinc-500">BOOKED SLOT</span>
                <span className="mt-1 block font-medium text-emerald-400">
                  {inspectCall.booked_slot || "—"}
                </span>
              </div>
            </div>

            {inspectCall.intent_summary && (
              <div className="rounded-xl border border-white/[0.07] bg-[#121215] p-3.5 text-xs">
                <span className="block font-mono text-[10px] uppercase text-zinc-500 mb-1">
                  Summary
                </span>
                <p className="text-zinc-200 leading-relaxed">{inspectCall.intent_summary}</p>
              </div>
            )}

            {inspectCall.recording_url && (
              <div className="rounded-xl border border-white/[0.07] bg-[#121215] p-3.5">
                <span className="block font-mono text-[10px] uppercase text-zinc-500 mb-2">
                  Call Recording
                </span>
                <audio controls src={inspectCall.recording_url} className="w-full h-9" />
              </div>
            )}

            <div className="space-y-2.5">
              <div className="flex items-center gap-1.5 font-mono text-[10px] uppercase text-zinc-500">
                <FileText className="h-3.5 w-3.5" />
                Full Transcript ({inspectCall.transcript.length} turns)
              </div>
              <div className="space-y-2.5">
                {inspectCall.transcript.map((t, idx) => (
                  <div
                    key={idx}
                    className={cn(
                      "rounded-xl px-3.5 py-2.5 text-xs leading-relaxed",
                      t.role === "caller"
                        ? "bg-zinc-100 text-zinc-950 font-medium ml-8"
                        : "border border-white/[0.08] bg-[#141418] text-zinc-200 mr-8"
                    )}
                  >
                    <div className="font-mono text-[9px] uppercase opacity-60 mb-0.5">
                      {t.role === "caller" ? "Caller" : "AI Receptionist"}
                    </div>
                    {t.text}
                  </div>
                ))}
              </div>
            </div>

            <div className="border-t border-white/[0.08] pt-4 flex justify-end">
              <button
                onClick={async () => {
                  await api.deleteCall(inspectCall.id);
                  toast.success("Call log deleted");
                  setInspectCall(null);
                  loadCalls();
                }}
                className="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs text-rose-400 hover:bg-rose-500/10"
              >
                <Trash2 className="h-3.5 w-3.5" />
                Delete Call Record
              </button>
            </div>
          </div>
        )}
      </SlideOver>
    </motion.div>
  );
}
