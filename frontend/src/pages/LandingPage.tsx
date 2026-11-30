import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import {
  ArrowRight,
  ArrowUpRight,
  PhoneIncoming,
  Mail,
  ShieldCheck,
  Clock,
  Globe,
  Check,
  Sliders,
} from "lucide-react";
import { BrandMark } from "../components/BrandMark";
import { LivePublicVoiceDemo } from "../components/LivePublicVoiceDemo";
import { formatMoney } from "../lib/utils";

const EASE = [0.16, 1, 0.3, 1] as const;

export function LandingPage() {
  const navigate = useNavigate();
  const [missedPerWeek, setMissedPerWeek] = useState(14);
  const [avgJobValue, setAvgJobValue] = useState(650);
  const [portalSlug, setPortalSlug] = useState("");

  const monthlyRecovered = Math.round(missedPerWeek * 4.3 * 0.35 * avgJobValue);
  const annualRecovered = monthlyRecovered * 12;

  const openPortal = (e: React.FormEvent) => {
    e.preventDefault();
    const cleaned = portalSlug.trim().toLowerCase().replace(/[^a-z0-9-]/g, "");
    if (cleaned) navigate(`/portal/${cleaned}`);
  };

  return (
    <div className="min-h-screen bg-[#09090B] text-zinc-100">
      {/* Minimalist Top Bar */}
      <header className="sticky top-0 z-40 border-b border-white/[0.07] bg-[#09090B]/85 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-6">
          <Link to="/" className="flex items-center gap-2.5">
            <BrandMark />
            <span className="text-sm font-semibold tracking-tight text-zinc-100">Relay</span>
            <span className="hidden rounded border border-white/[0.08] bg-zinc-900 px-1.5 py-0.5 font-mono text-[10px] text-zinc-400 sm:inline-block">
              OPS v1.0
            </span>
          </Link>

          <nav className="hidden items-center gap-7 text-xs font-medium text-zinc-400 md:flex">
            <a href="#live-demo" className="transition hover:text-zinc-100">
              Live Receptionist
            </a>
            <a href="#systems" className="transition hover:text-zinc-100">
              Two-Engine Architecture
            </a>
            <a href="#roi" className="transition hover:text-zinc-100">
              ROI Calculator
            </a>
            <a href="#client-portal" className="transition hover:text-zinc-100">
              Client Portal
            </a>
          </nav>

          <div className="flex items-center gap-2.5">
            <Link
              to="/login"
              className="rounded-lg border border-white/[0.1] bg-zinc-900/80 px-3.5 py-2 text-xs font-medium text-zinc-200 transition hover:border-white/25 hover:text-white"
            >
              Agency Login
            </Link>
            <a
              href="#live-demo"
              className="inline-flex items-center gap-1.5 rounded-lg bg-zinc-100 px-3.5 py-2 text-xs font-semibold text-zinc-950 transition hover:bg-white"
            >
              Test Voice AI
              <ArrowUpRight className="h-3.5 w-3.5" />
            </a>
          </div>
        </div>
      </header>

      {/* Editorial Hero */}
      <section className="relative overflow-hidden border-b border-white/[0.07] bg-architectural-grid">
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_top,rgba(16,185,129,0.07),transparent_58%)]" />
        <div className="relative mx-auto max-w-6xl px-6 pb-20 pt-20 md:pt-28">
          <motion.div
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.65, ease: EASE }}
            className="max-w-3xl"
          >
            <div className="inline-flex items-center gap-2 rounded-full border border-white/[0.09] bg-[#111114] px-3 py-1 text-xs text-zinc-300">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
              <span className="font-mono text-[11px] tracking-wide text-zinc-300">
                24/7 VOICE RECEPTIONIST &amp; AUTONOMOUS OUTBOUND ENGINE
              </span>
            </div>

            <h1 className="mt-6 text-4xl font-medium tracking-tight text-zinc-100 sm:text-6xl leading-[1.06]">
              Answer every call.{" "}
              <span className="font-editorial italic font-normal text-zinc-300">
                Book every qualified lead.
              </span>
            </h1>

            <p className="mt-5 max-w-2xl text-base leading-relaxed text-zinc-400 sm:text-lg">
              Relay deploys two revenue engines for local and B2B service businesses: a human-sounding
              24/7 AI receptionist that turns missed phone calls into booked jobs, and a personalized
              outbound pipeline that fills calendars automatically.
            </p>

            <div className="mt-8 flex flex-wrap items-center gap-3">
              <a
                href="#live-demo"
                className="inline-flex items-center gap-2 rounded-lg bg-zinc-100 px-5 py-2.5 text-sm font-semibold text-zinc-950 transition hover:bg-white"
              >
                Try the Live Receptionist
                <ArrowRight className="h-4 w-4" />
              </a>
              <Link
                to="/login"
                className="inline-flex items-center gap-2 rounded-lg border border-white/[0.12] bg-[#111114] px-5 py-2.5 text-sm font-medium text-zinc-200 transition hover:border-white/25 hover:text-white"
              >
                Open Command Center
              </Link>
            </div>
          </motion.div>

          {/* Key Operational Guarantees Strip */}
          <motion.div
            initial={{ opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.7, delay: 0.12, ease: EASE }}
            className="mt-14 grid grid-cols-2 gap-px overflow-hidden rounded-xl border border-white/[0.08] bg-white/[0.08] sm:grid-cols-4"
          >
            {[
              { label: "Pickup Speed", value: "< 1 Ring", sub: "24/7 incl. nights & weekends" },
              { label: "Client Setup", value: "2 Minutes", sub: "Call forwarding or 1-line script" },
              { label: "Outbound Copy", value: "1-to-1 AI", sub: "Crawls every prospect site" },
              { label: "Client Visibility", value: "Live Portal", sub: "Transcripts, replies & bookings" },
            ].map((stat) => (
              <div key={stat.label} className="bg-[#0D0D10] p-4 sm:p-5">
                <div className="font-mono text-[10px] uppercase tracking-wider text-zinc-500">
                  {stat.label}
                </div>
                <div className="mt-1.5 text-xl font-semibold tracking-tight text-zinc-100 tabular-nums">
                  {stat.value}
                </div>
                <div className="mt-0.5 text-[11px] text-zinc-500">{stat.sub}</div>
              </div>
            ))}
          </motion.div>
        </div>
      </section>

      {/* Live Interactive Voice Sandbox */}
      <section id="live-demo" className="mx-auto max-w-6xl px-6 py-20">
        <div className="mb-8 flex flex-col justify-between gap-4 md:flex-row md:items-end">
          <div>
            <span className="font-mono text-[11px] uppercase tracking-widest text-emerald-400">
              01 / Live Demonstration
            </span>
            <h2 className="mt-2 text-3xl font-medium tracking-tight text-zinc-100 sm:text-4xl">
              Test the receptionist{" "}
              <span className="font-editorial italic font-normal text-zinc-400">right now</span>
            </h2>
          </div>
          <p className="max-w-md text-sm text-zinc-400">
            Type any company name or choose an industry preset. Speak into your microphone and watch
            Relay qualify the caller and structure the job booking in real time.
          </p>
        </div>

        <LivePublicVoiceDemo />
      </section>

      {/* Two-Engine Architecture Section */}
      <section id="systems" className="border-t border-white/[0.07] bg-[#0B0B0E]">
        <div className="mx-auto max-w-6xl px-6 py-20">
          <span className="font-mono text-[11px] uppercase tracking-widest text-zinc-500">
            02 / Service Architecture
          </span>
          <h2 className="mt-2 max-w-2xl text-3xl font-medium tracking-tight text-zinc-100 sm:text-4xl">
            Two revenue engines,{" "}
            <span className="font-editorial italic font-normal text-zinc-400">
              managed from one command center
            </span>
          </h2>

          <div className="mt-10 grid grid-cols-1 gap-6 lg:grid-cols-2">
            {/* Service 1 Card */}
            <motion.div
              whileHover={{ y: -3 }}
              transition={{ duration: 0.25 }}
              className="flex flex-col justify-between rounded-2xl border border-white/[0.08] bg-[#101013] p-7"
            >
              <div>
                <div className="flex items-center justify-between">
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-white/[0.1] bg-zinc-900 text-emerald-400">
                    <PhoneIncoming className="h-5 w-5" />
                  </div>
                  <span className="font-mono text-[11px] uppercase tracking-wider text-zinc-500">
                    Inbound Capture
                  </span>
                </div>

                <h3 className="mt-5 text-xl font-semibold tracking-tight text-zinc-100">
                  24/7 AI Voice Receptionist
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-zinc-400">
                  When a client is on a job site or closed for the evening, unanswered calls forward
                  seamlessly to their AI receptionist via Twilio or their website widget.
                </p>

                <ul className="mt-6 space-y-3 border-t border-white/[0.07] pt-5 text-sm text-zinc-300">
                  {[
                    "Answers within one ring using natural neural voices",
                    "Trained on client services, hours, pricing ranges & service areas",
                    "Captures caller name, callback number, urgency, and time slot",
                    "Logs full transcripts and pushes instant alerts to the client",
                  ].map((line) => (
                    <li key={line} className="flex items-start gap-2.5">
                      <Check className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
                      <span>{line}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="mt-7 rounded-xl border border-white/[0.06] bg-[#0B0B0D] p-3.5 font-mono text-[11px] text-zinc-400">
                <span className="text-emerald-400">POST</span> /api/voice/twilio/incoming/
                <span className="text-zinc-200">{`{client-slug}`}</span>
              </div>
            </motion.div>

            {/* Service 2 Card */}
            <motion.div
              whileHover={{ y: -3 }}
              transition={{ duration: 0.25 }}
              className="flex flex-col justify-between rounded-2xl border border-white/[0.08] bg-[#101013] p-7"
            >
              <div>
                <div className="flex items-center justify-between">
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-white/[0.1] bg-zinc-900 text-zinc-100">
                    <Mail className="h-5 w-5" />
                  </div>
                  <span className="font-mono text-[11px] uppercase tracking-wider text-zinc-500">
                    Outbound Acquisition
                  </span>
                </div>

                <h3 className="mt-5 text-xl font-semibold tracking-tight text-zinc-100">
                  Automated Lead Scraper &amp; Cold Outbound
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-zinc-400">
                  Discovers targeted B2B prospects by niche and city, crawls their live websites for
                  verified emails, writes bespoke 1-to-1 cold outreach, and dispatches with safe daily pacing.
                </p>

                <ul className="mt-6 space-y-3 border-t border-white/[0.07] pt-5 text-sm text-zinc-300">
                  {[
                    "Google Maps & live website crawler extracts business emails",
                    "Gemini reads each prospect website to write human 1-to-1 copy",
                    "Multi-inbox SMTP dispatcher with daily caps & delay intervals",
                    "Replies route directly to the client inbox and Client Portal",
                  ].map((line) => (
                    <li key={line} className="flex items-start gap-2.5">
                      <Check className="mt-0.5 h-4 w-4 shrink-0 text-zinc-200" />
                      <span>{line}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="mt-7 rounded-xl border border-white/[0.06] bg-[#0B0B0D] p-3.5 font-mono text-[11px] text-zinc-400">
                Niche + City → Email Crawler → Gemini Draft → Paced SMTP Dispatch
              </div>
            </motion.div>
          </div>
        </div>
      </section>

      {/* Interactive Missed-Call Revenue Recovery Calculator */}
      <section id="roi" className="border-t border-white/[0.07]">
        <div className="mx-auto max-w-6xl px-6 py-20">
          <div className="grid grid-cols-1 items-center gap-10 lg:grid-cols-12">
            <div className="lg:col-span-5">
              <span className="font-mono text-[11px] uppercase tracking-widest text-zinc-500">
                03 / Business Case
              </span>
              <h2 className="mt-2 text-3xl font-medium tracking-tight text-zinc-100">
                What missed calls{" "}
                <span className="font-editorial italic font-normal text-zinc-400">actually cost</span>
              </h2>
              <p className="mt-3 text-sm leading-relaxed text-zinc-400">
                62% of calls to local contractors and clinics go unanswered during peak hours. Most
                callers never leave a voicemail — they call the next listing on Google.
              </p>

              <div className="mt-6 space-y-2.5 text-xs text-zinc-400">
                <div className="flex items-center gap-2">
                  <Clock className="h-4 w-4 text-zinc-500" />
                  Conservative assumption: 35% of saved calls convert to paying jobs.
                </div>
                <div className="flex items-center gap-2">
                  <ShieldCheck className="h-4 w-4 text-zinc-500" />
                  Clients pay for results while keeping their existing business number.
                </div>
              </div>
            </div>

            <div className="rounded-2xl border border-white/[0.09] bg-[#101013] p-6 sm:p-8 lg:col-span-7">
              <div className="flex items-center gap-2 text-xs font-medium text-zinc-300 mb-6">
                <Sliders className="h-4 w-4 text-emerald-400" />
                Adjust client metrics
              </div>

              <div className="space-y-6">
                <div>
                  <div className="flex justify-between text-xs mb-2">
                    <span className="text-zinc-400">Missed / After-Hours Calls per Week</span>
                    <span className="font-mono font-semibold text-zinc-100 tabular-nums">
                      {missedPerWeek} calls / wk
                    </span>
                  </div>
                  <input
                    type="range"
                    min={3}
                    max={60}
                    value={missedPerWeek}
                    onChange={(e) => setMissedPerWeek(Number(e.target.value))}
                    className="w-full accent-emerald-400 cursor-pointer"
                  />
                </div>

                <div>
                  <div className="flex justify-between text-xs mb-2">
                    <span className="text-zinc-400">Average Value per Booked Job / Patient</span>
                    <span className="font-mono font-semibold text-zinc-100 tabular-nums">
                      {formatMoney(avgJobValue)}
                    </span>
                  </div>
                  <input
                    type="range"
                    min={100}
                    max={5000}
                    step={50}
                    value={avgJobValue}
                    onChange={(e) => setAvgJobValue(Number(e.target.value))}
                    className="w-full accent-emerald-400 cursor-pointer"
                  />
                </div>
              </div>

              <div className="mt-8 grid grid-cols-1 gap-4 border-t border-white/[0.08] pt-6 sm:grid-cols-2">
                <div className="rounded-xl border border-white/[0.07] bg-[#0B0B0D] p-4">
                  <div className="font-mono text-[10px] uppercase tracking-wider text-zinc-500">
                    Recovered Monthly Revenue
                  </div>
                  <motion.div
                    key={monthlyRecovered}
                    initial={{ opacity: 0.6, y: 4 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="mt-1 text-3xl font-semibold tracking-tight text-emerald-400 tabular-nums"
                  >
                    {formatMoney(monthlyRecovered)}
                  </motion.div>
                </div>

                <div className="rounded-xl border border-white/[0.07] bg-[#0B0B0D] p-4">
                  <div className="font-mono text-[10px] uppercase tracking-wider text-zinc-500">
                    Recovered Annual Value
                  </div>
                  <motion.div
                    key={annualRecovered}
                    initial={{ opacity: 0.6, y: 4 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="mt-1 text-3xl font-semibold tracking-tight text-zinc-100 tabular-nums"
                  >
                    {formatMoney(annualRecovered)}
                  </motion.div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Client Portal Access Section */}
      <section id="client-portal" className="border-t border-white/[0.07] bg-[#0B0B0E]">
        <div className="mx-auto max-w-6xl px-6 py-16">
          <div className="flex flex-col justify-between gap-6 rounded-2xl border border-white/[0.09] bg-[#101013] p-7 md:flex-row md:items-center">
            <div className="max-w-lg">
              <div className="flex items-center gap-2 font-mono text-[11px] uppercase tracking-wider text-zinc-400">
                <Globe className="h-3.5 w-3.5 text-emerald-400" />
                Client Portal Access
              </div>
              <h3 className="mt-2 text-xl font-semibold tracking-tight text-zinc-100">
                Already an active Relay client?
              </h3>
              <p className="mt-1 text-sm text-zinc-400">
                Enter your company portal slug to review live AI call transcripts, booked appointments,
                and outbound campaign results.
              </p>
            </div>

            <form onSubmit={openPortal} className="flex w-full max-w-sm items-center gap-2">
              <div className="flex flex-1 items-center rounded-lg border border-white/[0.1] bg-[#09090B] px-3">
                <span className="font-mono text-xs text-zinc-600">/portal/</span>
                <input
                  value={portalSlug}
                  onChange={(e) => setPortalSlug(e.target.value)}
                  placeholder="your-company"
                  className="h-10 w-full bg-transparent pl-1 text-xs text-zinc-100 outline-none placeholder:text-zinc-600"
                />
              </div>
              <button
                type="submit"
                className="h-10 rounded-lg bg-zinc-100 px-4 text-xs font-semibold text-zinc-950 transition hover:bg-white"
              >
                Open
              </button>
            </form>
          </div>
        </div>
      </section>

      {/* Minimalist Footer */}
      <footer className="border-t border-white/[0.07] py-8">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-4 px-6 text-xs text-zinc-500 sm:flex-row">
          <div className="flex items-center gap-2">
            <BrandMark className="h-5 w-5" />
            <span className="font-medium text-zinc-300">Relay Operations</span>
          </div>
          <div className="flex items-center gap-6">
            <Link to="/login" className="hover:text-zinc-300 transition">
              Admin Console
            </Link>
            <a href="#live-demo" className="hover:text-zinc-300 transition">
              Voice Sandbox
            </a>
            <span className="font-mono text-[11px] text-zinc-600">24/7 Autonomous Revenue Stack</span>
          </div>
        </div>
      </footer>
    </div>
  );
}
