import { useRef, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Mic,
  MicOff,
  PhoneCall,
  PhoneOff,
  Send,
  Volume2,
  VolumeX,
  CheckCircle2,
  Calendar,
  User,
  Phone,
  Sparkles,
} from "lucide-react";
import { toast } from "sonner";
import { api, speakNeural, stopActiveAudio } from "../lib/api";
import { cn, getSpeechRecognition, statusPillClasses } from "../lib/utils";
import type { TranscriptEntry } from "../types";
import { VoiceWaveform } from "./VoiceWaveform";

const PRESETS = [
  {
    label: "Roofing",
    business_name: "Summit Ridge Roofing",
    industry: "Residential & Commercial Roofing",
    city: "Austin, TX",
    voice: "en-US-AvaNeural",
    knowledge:
      "Free 21-point roof inspection, emergency storm leak tarping within 2 hours, full shingle & metal replacement, insurance claim assistance. Mon-Sat 7am-7pm.",
    samplePrompts: [
      "Hi, my roof is leaking after last night's storm. Can someone inspect tomorrow?",
      "My name is David Miller, phone 512-555-0194. Tomorrow at 10 AM works.",
    ],
  },
  {
    label: "Dental",
    business_name: "Harborview Dental Studio",
    industry: "Cosmetic & Family Dentistry",
    city: "London, UK",
    voice: "en-GB-SoniaNeural",
    knowledge:
      "New patient exams £85, emergency same-day toothache slots, Invisalign consultations free, teeth whitening £295. Open Mon-Sat 8:30am-6pm.",
    samplePrompts: [
      "Do you have any same-day appointments for a chipped tooth?",
      "I'm Claire Davies, 07700 900412. 3 PM today would be ideal.",
    ],
  },
  {
    label: "HVAC",
    business_name: "Northstar Heating & Air",
    industry: "24/7 HVAC Repair & Installation",
    city: "Dallas, TX",
    voice: "en-US-AndrewNeural",
    knowledge:
      "$79 diagnostic dispatch (waived with repair), 24/7 no-cooling emergency techs, seasonal tune-ups $99, 0% financing on new AC units.",
    samplePrompts: [
      "My AC stopped blowing cold air and it's 95 degrees in the house.",
      "Name is Sarah Chen, 214-555-0148. Please send someone this afternoon.",
    ],
  },
];

export function LivePublicVoiceDemo() {
  const [presetIdx, setPresetIdx] = useState(0);
  const [bizName, setBizName] = useState(PRESETS[0].business_name);
  const [industry, setIndustry] = useState(PRESETS[0].industry);
  const [city, setCity] = useState(PRESETS[0].city);
  const [voiceId, setVoiceId] = useState(PRESETS[0].voice);
  const [knowledge, setKnowledge] = useState(PRESETS[0].knowledge);

  const [inCall, setInCall] = useState(false);
  const [muted, setMuted] = useState(false);
  const [waveState, setWaveState] = useState<"idle" | "listening" | "thinking" | "speaking">("idle");
  const [transcript, setTranscript] = useState<TranscriptEntry[]>([]);
  const [inputText, setInputText] = useState("");
  const [extracted, setExtracted] = useState({
    caller_name: "",
    caller_phone: "",
    caller_email: "",
    intent_summary: "",
    urgency: "medium",
    booked_slot: "",
    outcome: "in_progress",
  });

  const recRef = useRef<any>(null);
  const inFlightRef = useRef(false);
  const logEndRef = useRef<HTMLDivElement>(null);

  const selectPreset = (idx: number) => {
    const p = PRESETS[idx];
    setPresetIdx(idx);
    setBizName(p.business_name);
    setIndustry(p.industry);
    setCity(p.city);
    setVoiceId(p.voice);
    setKnowledge(p.knowledge);
    endCall();
  };

  const startCall = async () => {
    const greeting = `Hi, thank you for calling ${bizName}. This is Ava, the 24/7 receptionist. How can I help you today?`;
    setInCall(true);
    setTranscript([{ role: "assistant", text: greeting }]);
    setExtracted({
      caller_name: "",
      caller_phone: "",
      caller_email: "",
      intent_summary: "",
      urgency: "medium",
      booked_slot: "",
      outcome: "in_progress",
    });

    if (!muted) {
      setWaveState("speaking");
      await speakNeural(
        greeting,
        voiceId,
        () => setWaveState("speaking"),
        () => setWaveState("idle")
      );
    }
  };

  const endCall = () => {
    stopActiveAudio();
    try {
      recRef.current?.stop();
    } catch {
      // ignore
    }
    setInCall(false);
    setWaveState("idle");
  };

  const sendMessage = async (text: string) => {
    const clean = text.trim();
    if (!clean || inFlightRef.current) return;
    inFlightRef.current = true;
    if (!inCall) setInCall(true);

    const nextHistory: TranscriptEntry[] = [...transcript, { role: "caller", text: clean }];
    setTranscript(nextHistory);
    setInputText("");
    setWaveState("thinking");
    setTimeout(() => logEndRef.current?.scrollIntoView({ behavior: "smooth" }), 40);

    try {
      const res = await api.publicVoiceDemoTurn({
        business_name: bizName || "Your Business",
        industry,
        city,
        services_knowledge: knowledge,
        ai_persona_name: "Ava",
        ai_voice_id: voiceId,
        transcript: nextHistory.slice(0, -1),
        message: clean,
      });

      const updatedHistory: TranscriptEntry[] = [...nextHistory, { role: "assistant", text: res.reply }];
      setTranscript(updatedHistory);
      setExtracted((prev) => ({
        caller_name: res.extracted.caller_name || prev.caller_name,
        caller_phone: res.extracted.caller_phone || prev.caller_phone,
        caller_email: res.extracted.caller_email || prev.caller_email,
        intent_summary: res.extracted.intent_summary || prev.intent_summary,
        urgency: res.extracted.urgency || prev.urgency,
        booked_slot: res.extracted.booked_slot || prev.booked_slot,
        outcome: res.extracted.outcome || prev.outcome,
      }));
      setTimeout(() => logEndRef.current?.scrollIntoView({ behavior: "smooth" }), 50);

      if (!muted) {
        await speakNeural(
          res.reply,
          res.voice_id || voiceId,
          () => setWaveState("speaking"),
          () => setWaveState("idle"),
          res.audio_b64
        );
      } else {
        setWaveState("idle");
      }
    } catch (err) {
      setWaveState("idle");
      toast.error(err instanceof Error ? err.message : "Could not reach AI receptionist.");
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
      toast.info("Live mic requires Chrome or Edge — you can also type below.");
      return;
    }

    stopActiveAudio();
    try {
      recRef.current?.abort?.();
    } catch {
      // ignore
    }

    const rec = new SR();
    rec.lang = voiceId.startsWith("en-GB") ? "en-GB" : "en-US";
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
        toast.error("Microphone capture cancelled or blocked.");
      }
      setWaveState((curr) => (curr === "listening" ? "idle" : curr));
    };
    rec.onend = () => {
      if (committed) return;
      committed = true;
      recRef.current = null;
      if (capturedTranscript) {
        sendMessage(capturedTranscript);
      } else {
        setWaveState((curr) => (curr === "listening" ? "idle" : curr));
      }
    };
    rec.start();
  };

  const currentPreset = PRESETS[presetIdx];

  return (
    <div className="rounded-2xl border border-white/[0.09] bg-[#101012] shadow-[0_24px_80px_rgba(0,0,0,0.6)] overflow-hidden">
      {/* Top Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/[0.08] bg-[#131316] px-5 py-3.5">
        <div className="flex items-center gap-2.5">
          <span className="relative flex h-2.5 w-2.5">
            <span
              className={cn(
                "absolute inline-flex h-full w-full rounded-full opacity-75",
                inCall ? "animate-ping bg-emerald-400" : "bg-zinc-600"
              )}
            />
            <span
              className={cn(
                "relative inline-flex h-2.5 w-2.5 rounded-full",
                inCall ? "bg-emerald-500" : "bg-zinc-500"
              )}
            />
          </span>
          <span className="font-mono text-xs uppercase tracking-wider text-zinc-300">
            Interactive Voice Receptionist Sandbox
          </span>
        </div>

        {/* Industry switcher pills with Framer Motion layoutId */}
        <div className="flex items-center gap-1 rounded-lg border border-white/[0.08] bg-[#0B0B0D] p-1">
          {PRESETS.map((p, i) => (
            <button
              key={p.label}
              onClick={() => selectPreset(i)}
              className={cn(
                "relative rounded-md px-3 py-1 text-xs font-medium transition-colors",
                presetIdx === i ? "text-zinc-950" : "text-zinc-400 hover:text-zinc-200"
              )}
            >
              {presetIdx === i && (
                <motion.span
                  layoutId="demoPresetPill"
                  transition={{ type: "spring", stiffness: 420, damping: 32 }}
                  className="absolute inset-0 rounded-md bg-zinc-100"
                />
              )}
              <span className="relative z-10">{p.label}</span>
            </button>
          ))}
        </div>
      </div>

      {/* Main Split Workspace */}
      <div className="grid grid-cols-1 lg:grid-cols-12">
        {/* Left: Live Call Simulator */}
        <div className="flex flex-col border-b border-white/[0.08] lg:col-span-7 lg:border-b-0 lg:border-r">
          {/* Editable Business Name Header */}
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/[0.06] px-5 py-3.5">
            <div className="flex-1 min-w-[200px]">
              <label className="block font-mono text-[10px] uppercase tracking-wider text-zinc-500">
                Simulating Phone Line For
              </label>
              <input
                value={bizName}
                onChange={(e) => setBizName(e.target.value)}
                className="mt-0.5 w-full bg-transparent text-sm font-semibold text-zinc-100 outline-none placeholder:text-zinc-600"
                placeholder="Type any client business name..."
              />
            </div>

            <div className="flex items-center gap-2">
              <button
                onClick={() => {
                  setMuted((m) => !m);
                  if (!muted) stopActiveAudio();
                }}
                className="rounded-lg border border-white/[0.08] bg-zinc-900/90 p-2 text-zinc-400 transition hover:border-white/20 hover:text-zinc-100"
                title={muted ? "Unmute neural voice" : "Mute voice"}
              >
                {muted ? <VolumeX className="h-4 w-4" /> : <Volume2 className="h-4 w-4" />}
              </button>

              {!inCall ? (
                <motion.button
                  whileHover={{ scale: 1.015 }}
                  whileTap={{ scale: 0.98 }}
                  onClick={startCall}
                  className="inline-flex items-center gap-2 rounded-lg bg-emerald-500 px-3.5 py-2 text-xs font-semibold text-zinc-950 transition hover:bg-emerald-400"
                >
                  <PhoneCall className="h-3.5 w-3.5" />
                  Answer Test Call
                </motion.button>
              ) : (
                <motion.button
                  whileTap={{ scale: 0.97 }}
                  onClick={endCall}
                  className="inline-flex items-center gap-2 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3.5 py-2 text-xs font-medium text-rose-300 transition hover:bg-rose-500/20"
                >
                  <PhoneOff className="h-3.5 w-3.5" />
                  End Call
                </motion.button>
              )}
            </div>
          </div>

          {/* Acoustic Waveform Strip */}
          <div className="flex items-center justify-between border-b border-white/[0.06] bg-[#0C0C0E] px-5 py-3">
            <div className="flex items-center gap-2">
              <span className="font-mono text-[11px] text-zinc-400">
                {waveState === "speaking"
                  ? "Ava speaking (Neural Audio)..."
                  : waveState === "listening"
                    ? "Listening to your microphone..."
                    : waveState === "thinking"
                      ? "Processing caller intent..."
                      : inCall
                        ? "Line active — speak or type below"
                        : "Click 'Answer Test Call' to start"}
              </span>
            </div>
            <VoiceWaveform state={waveState} bars={16} className="h-8" />
          </div>

          {/* Live Transcript Log */}
          <div className="h-[260px] overflow-y-auto px-5 py-4 space-y-3">
            {transcript.length === 0 ? (
              <div className="flex h-full flex-col items-center justify-center text-center px-4">
                <div className="rounded-full border border-white/[0.08] bg-zinc-900/70 p-3 text-zinc-400 mb-3">
                  <PhoneCall className="h-5 w-5" />
                </div>
                <p className="text-sm font-medium text-zinc-200">Hear your 24/7 receptionist live</p>
                <p className="mt-1 max-w-sm text-xs text-zinc-500 leading-relaxed">
                  Click <span className="text-zinc-300">Answer Test Call</span> or click a caller prompt below.
                  Gemini answers with natural human voice and extracts the booking live on the right.
                </p>
              </div>
            ) : (
              <AnimatePresence initial={false}>
                {transcript.map((item, i) => (
                  <motion.div
                    key={i}
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.22 }}
                    className={cn("flex", item.role === "caller" ? "justify-end" : "justify-start")}
                  >
                    <div
                      className={cn(
                        "max-w-[85%] rounded-xl px-3.5 py-2.5 text-[13px] leading-relaxed",
                        item.role === "caller"
                          ? "bg-zinc-100 text-zinc-950 font-medium rounded-br-sm"
                          : "border border-white/[0.08] bg-[#161619] text-zinc-200 rounded-bl-sm"
                      )}
                    >
                      <div
                        className={cn(
                          "mb-0.5 font-mono text-[10px] uppercase tracking-wider",
                          item.role === "caller" ? "text-zinc-500" : "text-emerald-400/90"
                        )}
                      >
                        {item.role === "caller" ? "Caller" : `Ava · ${bizName}`}
                      </div>
                      {item.text}
                    </div>
                  </motion.div>
                ))}
              </AnimatePresence>
            )}
            <div ref={logEndRef} />
          </div>

          {/* Quick Caller Prompts + Mic / Text Input */}
          <div className="border-t border-white/[0.08] bg-[#0D0D10] p-3.5 space-y-2.5">
            <div className="flex flex-wrap gap-1.5">
              {currentPreset.samplePrompts.map((prompt, idx) => (
                <button
                  key={idx}
                  onClick={() => sendMessage(prompt)}
                  disabled={waveState === "thinking"}
                  className="truncate max-w-full rounded-md border border-white/[0.08] bg-zinc-900/70 px-2.5 py-1 text-[11px] text-zinc-400 transition hover:border-white/20 hover:text-zinc-100 disabled:opacity-50"
                >
                  “{prompt}”
                </button>
              ))}
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                sendMessage(inputText);
              }}
              className="flex items-center gap-2"
            >
              <button
                type="button"
                onClick={toggleMic}
                className={cn(
                  "flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border transition",
                  waveState === "listening"
                    ? "border-emerald-500 bg-emerald-500/20 text-emerald-300"
                    : "border-white/[0.1] bg-zinc-900 text-zinc-300 hover:border-white/25 hover:text-white"
                )}
                title="Speak into microphone"
              >
                {waveState === "listening" ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
              </button>

              <input
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                placeholder="Speak via mic or type as a calling customer..."
                className="h-9 flex-1 rounded-lg border border-white/[0.08] bg-zinc-950 px-3 text-xs text-zinc-100 placeholder:text-zinc-500 outline-none focus:border-white/25"
              />

              <button
                type="submit"
                disabled={!inputText.trim() || waveState === "thinking"}
                className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-zinc-100 px-3.5 text-xs font-semibold text-zinc-950 transition hover:bg-white disabled:opacity-40"
              >
                <Send className="h-3.5 w-3.5" />
                Send
              </button>
            </form>
          </div>
        </div>

        {/* Right: Real-Time CRM Capture Telemetry */}
        <div className="flex flex-col justify-between bg-[#0C0C0E] p-5 lg:col-span-5">
          <div>
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Sparkles className="h-3.5 w-3.5 text-emerald-400" />
                <span className="font-mono text-[11px] uppercase tracking-wider text-zinc-400">
                  Live CRM Lead Extraction
                </span>
              </div>
              <span
                className={cn(
                  "rounded-full border px-2 py-0.5 font-mono text-[10px] uppercase",
                  statusPillClasses(extracted.outcome)
                )}
              >
                {extracted.outcome.replace("_", " ")}
              </span>
            </div>

            <p className="mt-2 text-xs text-zinc-500 leading-relaxed">
              As the caller speaks, Relay structures the booking and dispatches an instant SMS / Portal alert to the client.
            </p>

            <div className="mt-5 space-y-2.5">
              <div className="rounded-xl border border-white/[0.07] bg-[#121215] p-3">
                <div className="flex items-center gap-2 text-[11px] text-zinc-500">
                  <User className="h-3.5 w-3.5" /> Caller Name
                </div>
                <div className="mt-1 text-sm font-medium text-zinc-100">
                  {extracted.caller_name || <span className="text-zinc-600 font-normal">Listening...</span>}
                </div>
              </div>

              <div className="rounded-xl border border-white/[0.07] bg-[#121215] p-3">
                <div className="flex items-center gap-2 text-[11px] text-zinc-500">
                  <Phone className="h-3.5 w-3.5" /> Callback Number
                </div>
                <div className="mt-1 font-mono text-sm text-zinc-100">
                  {extracted.caller_phone || <span className="text-zinc-600 font-sans text-xs">Not captured yet</span>}
                </div>
              </div>

              <div className="rounded-xl border border-white/[0.07] bg-[#121215] p-3">
                <div className="flex items-center gap-2 text-[11px] text-zinc-500">
                  <Calendar className="h-3.5 w-3.5" /> Requested Slot
                </div>
                <div className="mt-1 text-sm font-medium text-emerald-400">
                  {extracted.booked_slot || <span className="text-zinc-600 font-normal text-xs">Awaiting time preference</span>}
                </div>
              </div>

              <div className="rounded-xl border border-white/[0.07] bg-[#121215] p-3">
                <div className="flex items-center justify-between text-[11px] text-zinc-500">
                  <span>Job / Inquiry Summary</span>
                  <span className="font-mono uppercase text-[10px] text-zinc-400">
                    {extracted.urgency} priority
                  </span>
                </div>
                <div className="mt-1 text-xs leading-relaxed text-zinc-300">
                  {extracted.intent_summary || <span className="text-zinc-600">Call summary populates automatically...</span>}
                </div>
              </div>
            </div>
          </div>

          <div className="mt-5 flex items-center gap-2 rounded-lg border border-emerald-500/15 bg-emerald-500/[0.04] px-3 py-2.5 text-[11px] text-emerald-300/90">
            <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
            <span>Every booked call syncs automatically to the client&apos;s portal &amp; webhook.</span>
          </div>
        </div>
      </div>
    </div>
  );
}
