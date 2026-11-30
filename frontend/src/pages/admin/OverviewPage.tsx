import { useEffect, useState } from "react";
import { Link, useOutletContext } from "react-router-dom";
import { motion } from "framer-motion";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  ArrowUpRight,
  Users,
  Mail,
  PhoneCall,
  CalendarCheck2,
  Plus,
  RefreshCw,
} from "lucide-react";
import { api } from "../../lib/api";
import { cn, formatMoney, formatRelativeTime, statusPillClasses } from "../../lib/utils";
import type { OverviewResponse } from "../../types";
import type { AdminOutletContext } from "../AdminLayout";

export function OverviewPage() {
  const { clients, selectedClientId } = useOutletContext<AdminOutletContext>();
  const [data, setData] = useState<OverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      const res = await api.overview(selectedClientId);
      setData(res);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [selectedClientId]);

  const activeClient = clients.find((c) => c.id === selectedClientId);
  const kpis = data?.kpis;

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35 }}
      className="space-y-6"
    >
      {/* Page Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-zinc-100">
            {activeClient ? activeClient.name : "Agency Operations"}
          </h1>
          <p className="mt-1 text-xs text-zinc-400">
            {activeClient
              ? `${activeClient.industry || "Client Workspace"} · ${activeClient.city || "Active"}`
              : "Real-time telemetry across all outbound pipelines and 24/7 AI voice lines."}
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={load}
            className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-white/[0.09] bg-[#121215] px-3 text-xs font-medium text-zinc-300 transition hover:border-white/20 hover:text-white"
          >
            <RefreshCw className={cn("h-3.5 w-3.5", loading && "animate-spin")} />
            Refresh
          </button>
          <Link
            to="/admin/clients"
            className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-zinc-100 px-3.5 text-xs font-semibold text-zinc-950 transition hover:bg-white"
          >
            <Plus className="h-3.5 w-3.5" />
            New Client
          </Link>
        </div>
      </div>

      {/* Onboarding Prompt when 0 clients */}
      {!loading && clients.length === 0 && (
        <div className="rounded-2xl border border-emerald-500/20 bg-emerald-500/[0.04] p-6">
          <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
            <div>
              <div className="font-mono text-[11px] uppercase tracking-wider text-emerald-400">
                Ready for First Deployment
              </div>
              <h2 className="mt-1 text-lg font-semibold text-zinc-100">
                Create your first client workspace to launch both engines
              </h2>
              <p className="mt-1 max-w-xl text-xs leading-relaxed text-zinc-400">
                Add a client (or your own agency workspace) to generate their dedicated Client Portal,
                scrape live prospects, personalize cold emails with Gemini, and test their 24/7 AI voice receptionist.
              </p>
            </div>
            <Link
              to="/admin/clients"
              className="inline-flex shrink-0 items-center gap-2 rounded-lg bg-emerald-500 px-4 py-2.5 text-xs font-semibold text-zinc-950 transition hover:bg-emerald-400"
            >
              Create First Workspace
              <ArrowUpRight className="h-4 w-4" />
            </Link>
          </div>
        </div>
      )}

      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {[
          {
            label: "Monthly Retainer MRR",
            value: formatMoney(kpis?.mrr ?? 0),
            sub: `${kpis?.active_clients ?? 0} active client${kpis?.active_clients === 1 ? "" : "s"}`,
            icon: Users,
            accent: "text-zinc-100",
          },
          {
            label: "Prospects Scraped",
            value: (kpis?.total_leads ?? 0).toLocaleString(),
            sub: `${kpis?.emails_with_addr ?? 0} with verified email`,
            icon: Mail,
            accent: "text-zinc-100",
          },
          {
            label: "Outbound Dispatched",
            value: (kpis?.emails_sent ?? 0).toLocaleString(),
            sub: `${kpis?.emails_replied ?? 0} replies (${kpis?.reply_rate ?? 0}%)`,
            icon: ArrowUpRight,
            accent: "text-emerald-400",
          },
          {
            label: "AI Calls Answered",
            value: (kpis?.total_calls ?? 0).toLocaleString(),
            sub: `${kpis?.booked_calls ?? 0} qualified / booked (${kpis?.capture_rate ?? 0}%)`,
            icon: PhoneCall,
            accent: "text-emerald-400",
          },
        ].map((card) => {
          const Icon = card.icon;
          return (
            <div
              key={card.label}
              className="rounded-xl border border-white/[0.08] bg-[#101013] p-5 transition hover:border-white/[0.15]"
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-zinc-400">{card.label}</span>
                <Icon className="h-4 w-4 text-zinc-500" />
              </div>
              <div className={cn("mt-3 text-2xl font-semibold tracking-tight tabular-nums", card.accent)}>
                {card.value}
              </div>
              <div className="mt-1 text-[11px] text-zinc-500">{card.sub}</div>
            </div>
          );
        })}
      </div>

      {/* 14-Day Activity Chart */}
      <div className="rounded-2xl border border-white/[0.08] bg-[#101013] p-5 sm:p-6">
        <div className="mb-5 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-zinc-100">14-Day Pipeline &amp; Voice Activity</h2>
            <p className="text-xs text-zinc-500">Live volume stored in Supabase PostgreSQL</p>
          </div>
          <div className="flex items-center gap-4 text-[11px] text-zinc-400">
            <span className="flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-zinc-200" /> Leads Scraped
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-emerald-400" /> Calls &amp; Sent
            </span>
          </div>
        </div>

        <div className="relative h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={data?.activity_series || []} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
              <defs>
                <linearGradient id="fillLeads" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#E4E4E7" stopOpacity={0.22} />
                  <stop offset="95%" stopColor="#E4E4E7" stopOpacity={0} />
                </linearGradient>
                <linearGradient id="fillCalls" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#10B981" stopOpacity={0.28} />
                  <stop offset="95%" stopColor="#10B981" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" vertical={false} />
              <XAxis
                dataKey="date"
                stroke="#71717A"
                fontSize={11}
                tickLine={false}
                axisLine={false}
              />
              <YAxis
                stroke="#71717A"
                fontSize={11}
                tickLine={false}
                axisLine={false}
                allowDecimals={false}
                domain={[0, (dataMax: number) => Math.max(dataMax || 0, 5)]}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: "#141417",
                  border: "1px solid rgba(255,255,255,0.12)",
                  borderRadius: "10px",
                  fontSize: "12px",
                  color: "#FAFAFA",
                }}
              />
              <Area
                type="monotone"
                dataKey="leads"
                name="Leads Scraped"
                stroke="#E4E4E7"
                strokeWidth={1.75}
                fillOpacity={1}
                fill="url(#fillLeads)"
              />
              <Area
                type="monotone"
                dataKey="calls"
                name="AI Calls"
                stroke="#10B981"
                strokeWidth={2}
                fillOpacity={1}
                fill="url(#fillCalls)"
              />
              <Area
                type="monotone"
                dataKey="sent"
                name="Emails Sent"
                stroke="#F59E0B"
                strokeWidth={1.5}
                fillOpacity={0}
              />
            </AreaChart>
          </ResponsiveContainer>
          {!loading &&
            (data?.kpis.total_leads ?? 0) === 0 &&
            (data?.kpis.total_calls ?? 0) === 0 && (
              <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
                <div className="rounded-lg border border-white/[0.08] bg-[#111114]/90 px-3.5 py-2 text-xs text-zinc-400 backdrop-blur-sm">
                  Live daily telemetry will plot automatically once your first lead or voice call is logged.
                </div>
              </div>
            )}
        </div>
      </div>

      {/* Recent Activity Split */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Recent AI Voice Calls */}
        <div className="rounded-2xl border border-white/[0.08] bg-[#101013] p-5">
          <div className="mb-4 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <CalendarCheck2 className="h-4 w-4 text-emerald-400" />
              <h3 className="text-sm font-semibold text-zinc-100">Recent AI Receptionist Calls</h3>
            </div>
            <Link to="/admin/voice" className="text-xs text-zinc-400 hover:text-zinc-100">
              View all →
            </Link>
          </div>

          {!data?.recent_calls.length ? (
            <p className="py-10 text-center text-xs text-zinc-500">
              No voice calls logged yet. Run a live call test in Voice Receptionist.
            </p>
          ) : (
            <div className="divide-y divide-white/[0.06]">
              {data.recent_calls.map((c) => (
                <div key={c.id} className="flex items-start justify-between gap-3 py-3">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="truncate text-sm font-medium text-zinc-100">
                        {c.caller_name}
                      </span>
                      <span className="text-[11px] text-zinc-500">· {c.client_name}</span>
                    </div>
                    <p className="mt-0.5 truncate text-xs text-zinc-400">
                      {c.intent_summary || c.booked_slot || "Inbound voice conversation"}
                    </p>
                  </div>
                  <div className="flex flex-col items-end gap-1 shrink-0">
                    <span
                      className={cn(
                        "rounded-full border px-2 py-0.5 font-mono text-[10px] uppercase",
                        statusPillClasses(c.outcome)
                      )}
                    >
                      {c.outcome}
                    </span>
                    <span className="text-[10px] text-zinc-500">{formatRelativeTime(c.created_at)}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Recent Scraped & Contacted Leads */}
        <div className="rounded-2xl border border-white/[0.08] bg-[#101013] p-5">
          <div className="mb-4 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Mail className="h-4 w-4 text-zinc-300" />
              <h3 className="text-sm font-semibold text-zinc-100">Latest Outbound Prospects</h3>
            </div>
            <Link to="/admin/outbound" className="text-xs text-zinc-400 hover:text-zinc-100">
              Open pipeline →
            </Link>
          </div>

          {!data?.recent_leads.length ? (
            <p className="py-10 text-center text-xs text-zinc-500">
              No leads scraped yet. Run your first Google Maps &amp; Web scrape in Outbound Engine.
            </p>
          ) : (
            <div className="divide-y divide-white/[0.06]">
              {data.recent_leads.map((l) => (
                <div key={l.id} className="flex items-start justify-between gap-3 py-3">
                  <div className="min-w-0">
                    <div className="truncate text-sm font-medium text-zinc-100">{l.business_name}</div>
                    <div className="mt-0.5 truncate font-mono text-[11px] text-zinc-400">
                      {l.email || "No email extracted"} · {l.city}
                    </div>
                  </div>
                  <div className="flex flex-col items-end gap-1 shrink-0">
                    <span
                      className={cn(
                        "rounded-full border px-2 py-0.5 font-mono text-[10px] uppercase",
                        statusPillClasses(l.email_status)
                      )}
                    >
                      {l.email_status}
                    </span>
                    <span className="text-[10px] text-zinc-500">{formatRelativeTime(l.created_at)}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </motion.div>
  );
}
