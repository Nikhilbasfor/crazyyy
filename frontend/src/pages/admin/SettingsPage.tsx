import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { Database, Cpu, Globe, Volume2, RefreshCw, Save, CheckCircle2, AlertCircle } from "lucide-react";
import { toast } from "sonner";
import { api } from "../../lib/api";
import { cn } from "../../lib/utils";
import type { DiagnosticsResponse } from "../../types";

export function SettingsPage() {
  const [diag, setDiag] = useState<DiagnosticsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [agencyName, setAgencyName] = useState("Relay");
  const [apifyToken, setApifyToken] = useState("");
  const [saving, setSaving] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const res = await api.diagnostics();
      setDiag(res);
      setAgencyName(res.settings.agency_name || "Relay");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.updateSettings({
        agency_name: agencyName,
        ...(apifyToken.trim() ? { apify_token: apifyToken.trim() } : {}),
      });
      toast.success("Runtime settings saved to Supabase");
      setApifyToken("");
      await load();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to save settings");
    } finally {
      setSaving(false);
    }
  };

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-zinc-100">System &amp; Diagnostics</h1>
          <p className="mt-1 text-xs text-zinc-400">
            Live infrastructure status for your zero-cost agency stack.
          </p>
        </div>
        <button
          onClick={load}
          className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-white/10 bg-[#101013] px-3 text-xs text-zinc-300 hover:text-white"
        >
          <RefreshCw className={cn("h-3.5 w-3.5", loading && "animate-spin")} />
          Re-test Connections
        </button>
      </div>

      {/* Live Infrastructure Cards */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {[
          {
            title: "Database Engine",
            icon: Database,
            ok: diag?.database.ok,
            headline: diag?.database.engine || "Checking...",
            sub: diag?.database.ok
              ? `Live ping: ${diag.database.latency_ms}ms`
              : diag?.database.detail || "Checking...",
          },
          {
            title: "Gemini AI Brain",
            icon: Cpu,
            ok: diag?.gemini.ok,
            headline: diag?.gemini.model || "gemini-2.5-flash",
            sub: diag?.gemini.ok
              ? `Verified API · ${diag.gemini.latency_ms}ms`
              : diag?.gemini.detail || "Checking...",
          },
          {
            title: "Lead Extraction Engine",
            icon: Globe,
            ok: true,
            headline: diag?.apify.configured ? "Apify Google Maps Active" : "Free Web + OSM Crawler",
            sub: diag?.apify.fallback || "Automatic zero-cost fallback enabled",
          },
          {
            title: "Neural Voice Synthesis",
            icon: Volume2,
            ok: diag?.tts.ok ?? true,
            headline: diag?.tts.engine || "Microsoft Edge Neural TTS",
            sub: `${diag?.smtp_accounts ?? 0} SMTP sending inbox(es) configured`,
          },
        ].map((card) => {
          const Icon = card.icon;
          return (
            <div
              key={card.title}
              className="rounded-2xl border border-white/[0.08] bg-[#101013] p-5 flex items-start justify-between gap-4"
            >
              <div>
                <div className="flex items-center gap-2 text-xs text-zinc-400">
                  <Icon className="h-4 w-4 text-zinc-500" />
                  {card.title}
                </div>
                <div className="mt-2 text-sm font-semibold text-zinc-100">{card.headline}</div>
                <div className="mt-1 font-mono text-[11px] text-zinc-500">{card.sub}</div>
              </div>
              {card.ok ? (
                <CheckCircle2 className="h-5 w-5 shrink-0 text-emerald-400" />
              ) : (
                <AlertCircle className="h-5 w-5 shrink-0 text-rose-400" />
              )}
            </div>
          );
        })}
      </div>

      {/* Runtime Configuration Form */}
      <form
        onSubmit={handleSave}
        className="max-w-xl rounded-2xl border border-white/[0.08] bg-[#101013] p-6 space-y-4"
      >
        <h2 className="text-sm font-semibold text-zinc-100">Agency &amp; Scraper Overrides</h2>
        <div>
          <label className="block text-xs text-zinc-400 mb-1">Agency Display Name</label>
          <input
            value={agencyName}
            onChange={(e) => setAgencyName(e.target.value)}
            className="h-9 w-full rounded-lg border border-white/10 bg-[#09090B] px-3 text-xs text-zinc-100 outline-none focus:border-white/30"
          />
        </div>

        <div>
          <label className="block text-xs text-zinc-400 mb-1">
            Apify API Token Override (optional — currently{" "}
            <span className="font-mono text-zinc-300">
              {diag?.settings.apify_token_masked || "not set"}
            </span>
            )
          </label>
          <input
            type="password"
            value={apifyToken}
            onChange={(e) => setApifyToken(e.target.value)}
            placeholder="apify_api_..."
            className="h-9 w-full rounded-lg border border-white/10 bg-[#09090B] px-3 font-mono text-xs text-zinc-100 outline-none focus:border-white/30"
          />
        </div>

        <button
          type="submit"
          disabled={saving}
          className="inline-flex items-center gap-1.5 rounded-lg bg-zinc-100 px-4 py-2 text-xs font-semibold text-zinc-950 hover:bg-white disabled:opacity-50"
        >
          <Save className="h-3.5 w-3.5" />
          {saving ? "Saving..." : "Save Configuration"}
        </button>
      </form>
    </motion.div>
  );
}
