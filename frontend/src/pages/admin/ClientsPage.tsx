import { useEffect, useState } from "react";
import { Link, useOutletContext } from "react-router-dom";
import { motion } from "framer-motion";
import {
  Plus,
  ExternalLink,
  Copy,
  Edit3,
  Trash2,
  Volume2,
  Code2,
  KeyRound,
  Building2,
} from "lucide-react";
import { toast } from "sonner";
import { api, speakNeural } from "../../lib/api";
import { cn, formatMoney, statusPillClasses } from "../../lib/utils";
import type { Client, NeuralVoice } from "../../types";
import type { AdminOutletContext } from "../AdminLayout";
import { SlideOver } from "../../components/SlideOver";

const EMPTY_FORM = {
  name: "",
  industry: "",
  city: "",
  website: "",
  owner_name: "",
  owner_email: "",
  forwarding_phone: "",
  twilio_number: "",
  portal_passcode: "",
  monthly_retainer: 750,
  currency: "USD",
  ai_persona_name: "Ava",
  ai_voice_id: "en-US-AvaNeural",
  greeting_message: "",
  business_hours: "Mon–Sat, 8:00 AM – 6:00 PM",
  services_knowledge: "",
  booking_link: "",
  outbound_offer: "",
  sender_signature: "",
  notification_webhook: "",
};

export function ClientsPage() {
  const { clients, refreshClients, setSelectedClientId } = useOutletContext<AdminOutletContext>();
  const [voices, setVoices] = useState<NeuralVoice[]>([]);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api.listVoices().then((r) => setVoices(r.voices)).catch(() => {});
  }, []);

  const openCreate = () => {
    setEditingId(null);
    setForm(EMPTY_FORM);
    setDrawerOpen(true);
  };

  const openEdit = (c: Client) => {
    setEditingId(c.id);
    setForm({
      name: c.name,
      industry: c.industry,
      city: c.city,
      website: c.website,
      owner_name: c.owner_name,
      owner_email: c.owner_email,
      forwarding_phone: c.forwarding_phone,
      twilio_number: c.twilio_number,
      portal_passcode: c.portal_passcode || "",
      monthly_retainer: c.monthly_retainer || 0,
      currency: c.currency || "USD",
      ai_persona_name: c.ai_persona_name || "Ava",
      ai_voice_id: c.ai_voice_id || "en-US-AvaNeural",
      greeting_message: c.greeting_message || "",
      business_hours: c.business_hours || "",
      services_knowledge: c.services_knowledge || "",
      booking_link: c.booking_link || "",
      outbound_offer: c.outbound_offer || "",
      sender_signature: c.sender_signature || "",
      notification_webhook: c.notification_webhook || "",
    });
    setDrawerOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.name.trim()) return;
    setSaving(true);
    try {
      if (editingId) {
        await api.updateClient(editingId, form);
        toast.success("Client workspace updated");
      } else {
        const res = await api.createClient(form);
        toast.success(`Workspace created — Portal code: ${res.client.portal_passcode}`);
        setSelectedClientId(res.client.id);
      }
      await refreshClients();
      setDrawerOpen(false);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to save client");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (c: Client) => {
    if (!window.confirm(`Delete "${c.name}" and all its scraped leads & call logs?`)) return;
    try {
      await api.deleteClient(c.id);
      toast.success("Client deleted");
      await refreshClients();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Delete failed");
    }
  };

  const copyPortalCreds = (c: Client) => {
    const url = `${window.location.origin}/portal/${c.slug}`;
    navigator.clipboard.writeText(`Portal URL: ${url}\nAccess Code: ${c.portal_passcode || ""}`);
    toast.success("Copied Client Portal link & passcode");
  };

  const copyWidgetTag = (c: Client) => {
    const snippet = `<script src="${window.location.origin}/widget/${c.slug}.js" async></script>`;
    navigator.clipboard.writeText(snippet);
    toast.success("Copied 1-line website voice widget script");
  };

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-zinc-100">Client Workspaces</h1>
          <p className="mt-1 text-xs text-zinc-400">
            Every client gets an isolated lead pipeline, 24/7 AI voice receptionist, website widget, and branded portal.
          </p>
        </div>

        <button
          onClick={openCreate}
          className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-zinc-100 px-4 text-xs font-semibold text-zinc-950 transition hover:bg-white"
        >
          <Plus className="h-3.5 w-3.5" />
          Add Client Workspace
        </button>
      </div>

      {clients.length === 0 ? (
        <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-white/[0.12] bg-[#101013] py-16 text-center px-4">
          <div className="rounded-xl border border-white/10 bg-zinc-900 p-3 text-zinc-400 mb-3">
            <Building2 className="h-5 w-5" />
          </div>
          <h2 className="text-sm font-semibold text-zinc-100">No client workspaces yet</h2>
          <p className="mt-1 max-w-md text-xs text-zinc-500">
            Add your first paying client (or create a demo workspace for a prospect you are pitching) to unlock their portal, outbound scraper, and AI voice line.
          </p>
          <button
            onClick={openCreate}
            className="mt-5 inline-flex items-center gap-1.5 rounded-lg bg-zinc-100 px-4 py-2 text-xs font-semibold text-zinc-950 hover:bg-white"
          >
            <Plus className="h-3.5 w-3.5" />
            Create Client Workspace
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {clients.map((c) => (
            <div
              key={c.id}
              className="flex flex-col justify-between rounded-2xl border border-white/[0.08] bg-[#101013] p-5 transition hover:border-white/[0.16]"
            >
              <div>
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="text-base font-semibold text-zinc-100">{c.name}</h3>
                      <span
                        className={cn(
                          "rounded-full border px-2 py-0.5 font-mono text-[10px] uppercase",
                          statusPillClasses(c.status)
                        )}
                      >
                        {c.status}
                      </span>
                    </div>
                    <p className="mt-0.5 text-xs text-zinc-400">
                      {[c.industry, c.city].filter(Boolean).join(" · ") || "General Services"}
                    </p>
                  </div>

                  <div className="text-right">
                    <div className="font-mono text-sm font-semibold text-zinc-100 tabular-nums">
                      {formatMoney(c.monthly_retainer || 0, c.currency || "USD")}
                      <span className="text-[10px] font-normal text-zinc-500">/mo</span>
                    </div>
                    <div className="mt-0.5 font-mono text-[10px] text-zinc-500">
                      Voice: {c.ai_persona_name}
                    </div>
                  </div>
                </div>

                {/* Live Client Metrics */}
                <div className="mt-4 grid grid-cols-4 gap-2 rounded-xl border border-white/[0.06] bg-[#0B0B0D] p-3 text-center">
                  <div>
                    <div className="font-mono text-sm font-semibold text-zinc-100 tabular-nums">
                      {c.metrics.leads_total}
                    </div>
                    <div className="text-[10px] text-zinc-500">Leads</div>
                  </div>
                  <div>
                    <div className="font-mono text-sm font-semibold text-zinc-100 tabular-nums">
                      {c.metrics.emails_sent}
                    </div>
                    <div className="text-[10px] text-zinc-500">Sent</div>
                  </div>
                  <div>
                    <div className="font-mono text-sm font-semibold text-emerald-400 tabular-nums">
                      {c.metrics.calls_total}
                    </div>
                    <div className="text-[10px] text-zinc-500">Calls</div>
                  </div>
                  <div>
                    <div className="font-mono text-sm font-semibold text-emerald-400 tabular-nums">
                      {c.metrics.calls_booked}
                    </div>
                    <div className="text-[10px] text-zinc-500">Booked</div>
                  </div>
                </div>

                {/* Portal Passcode Strip */}
                <div className="mt-3 flex items-center justify-between rounded-lg border border-white/[0.06] bg-zinc-950 px-3 py-2 text-[11px]">
                  <div className="flex items-center gap-2 text-zinc-400 truncate">
                    <KeyRound className="h-3.5 w-3.5 text-zinc-500 shrink-0" />
                    <span className="font-mono truncate">/portal/{c.slug}</span>
                  </div>
                  <span className="font-mono text-emerald-400 shrink-0 ml-2">
                    PIN: {c.portal_passcode}
                  </span>
                </div>
              </div>

              {/* Actions */}
              <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-white/[0.07] pt-3.5">
                <div className="flex items-center gap-1.5">
                  <Link
                    to={`/portal/${c.slug}`}
                    target="_blank"
                    className="inline-flex items-center gap-1.5 rounded-lg bg-zinc-100 px-3 py-1.5 text-xs font-semibold text-zinc-950 transition hover:bg-white"
                  >
                    Open Portal
                    <ExternalLink className="h-3 w-3" />
                  </Link>
                  <button
                    onClick={() => copyPortalCreds(c)}
                    className="inline-flex items-center gap-1 rounded-lg border border-white/[0.09] bg-zinc-900 px-2.5 py-1.5 text-xs text-zinc-300 hover:border-white/25 hover:text-white"
                    title="Copy portal link and passcode"
                  >
                    <Copy className="h-3 w-3" />
                    Portal Info
                  </button>
                  <button
                    onClick={() => copyWidgetTag(c)}
                    className="inline-flex items-center gap-1 rounded-lg border border-white/[0.09] bg-zinc-900 px-2.5 py-1.5 text-xs text-zinc-300 hover:border-white/25 hover:text-white"
                    title="Copy embeddable website widget script"
                  >
                    <Code2 className="h-3 w-3" />
                    Widget
                  </button>
                </div>

                <div className="flex items-center gap-1">
                  <button
                    onClick={() => openEdit(c)}
                    className="rounded-lg p-1.5 text-zinc-400 hover:bg-white/[0.06] hover:text-zinc-100"
                    title="Edit workspace"
                  >
                    <Edit3 className="h-4 w-4" />
                  </button>
                  <button
                    onClick={() => handleDelete(c)}
                    className="rounded-lg p-1.5 text-zinc-500 hover:bg-rose-500/10 hover:text-rose-400"
                    title="Delete workspace"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Create / Edit Client Slide-Over */}
      <SlideOver
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        title={editingId ? "Edit Client Workspace" : "New Client Workspace"}
        subtitle="Configure business profile, 24/7 AI voice script, and outbound offer."
        widthClass="max-w-2xl"
      >
        <form onSubmit={handleSave} className="space-y-6 pb-8">
          {/* Core Business Details */}
          <div className="space-y-3">
            <h3 className="font-mono text-[11px] uppercase tracking-wider text-zinc-400">
              1. Business &amp; Retainer
            </h3>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label className="block text-xs text-zinc-400 mb-1">Business Name *</label>
                <input
                  required
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                  placeholder="e.g. Summit Ridge Roofing"
                  className="h-9 w-full rounded-lg border border-white/10 bg-zinc-950 px-3 text-xs text-zinc-100 outline-none focus:border-white/30"
                />
              </div>
              <div>
                <label className="block text-xs text-zinc-400 mb-1">Industry / Niche</label>
                <input
                  value={form.industry}
                  onChange={(e) => setForm({ ...form, industry: e.target.value })}
                  placeholder="e.g. Roofing Contractor, Dental Clinic"
                  className="h-9 w-full rounded-lg border border-white/10 bg-zinc-950 px-3 text-xs text-zinc-100 outline-none focus:border-white/30"
                />
              </div>
              <div>
                <label className="block text-xs text-zinc-400 mb-1">City / Region</label>
                <input
                  value={form.city}
                  onChange={(e) => setForm({ ...form, city: e.target.value })}
                  placeholder="e.g. Austin, TX"
                  className="h-9 w-full rounded-lg border border-white/10 bg-zinc-950 px-3 text-xs text-zinc-100 outline-none focus:border-white/30"
                />
              </div>
              <div>
                <label className="block text-xs text-zinc-400 mb-1">Client Website</label>
                <input
                  value={form.website}
                  onChange={(e) => setForm({ ...form, website: e.target.value })}
                  placeholder="https://..."
                  className="h-9 w-full rounded-lg border border-white/10 bg-zinc-950 px-3 text-xs text-zinc-100 outline-none focus:border-white/30"
                />
              </div>
              <div>
                <label className="block text-xs text-zinc-400 mb-1">Owner Name</label>
                <input
                  value={form.owner_name}
                  onChange={(e) => setForm({ ...form, owner_name: e.target.value })}
                  placeholder="e.g. Mike Harrison"
                  className="h-9 w-full rounded-lg border border-white/10 bg-zinc-950 px-3 text-xs text-zinc-100 outline-none focus:border-white/30"
                />
              </div>
              <div>
                <label className="block text-xs text-zinc-400 mb-1">Owner Email (Reply-To)</label>
                <input
                  type="email"
                  value={form.owner_email}
                  onChange={(e) => setForm({ ...form, owner_email: e.target.value })}
                  placeholder="mike@company.com"
                  className="h-9 w-full rounded-lg border border-white/10 bg-zinc-950 px-3 text-xs text-zinc-100 outline-none focus:border-white/30"
                />
              </div>
              <div>
                <label className="block text-xs text-zinc-400 mb-1">Monthly Retainer</label>
                <div className="flex gap-2">
                  <select
                    value={form.currency}
                    onChange={(e) => setForm({ ...form, currency: e.target.value })}
                    className="h-9 w-20 rounded-lg border border-white/10 bg-zinc-950 px-2 text-xs text-zinc-100 outline-none"
                  >
                    <option value="USD">USD</option>
                    <option value="GBP">GBP</option>
                    <option value="EUR">EUR</option>
                    <option value="INR">INR</option>
                    <option value="AED">AED</option>
                  </select>
                  <input
                    type="number"
                    value={form.monthly_retainer}
                    onChange={(e) => setForm({ ...form, monthly_retainer: Number(e.target.value) })}
                    className="h-9 flex-1 rounded-lg border border-white/10 bg-zinc-950 px-3 text-xs text-zinc-100 outline-none focus:border-white/30"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs text-zinc-400 mb-1">Portal Passcode (auto if blank)</label>
                <input
                  value={form.portal_passcode}
                  onChange={(e) => setForm({ ...form, portal_passcode: e.target.value })}
                  placeholder="e.g. APEX26"
                  className="h-9 w-full rounded-lg border border-white/10 bg-zinc-950 px-3 font-mono text-xs uppercase text-zinc-100 outline-none focus:border-white/30"
                />
              </div>
            </div>
          </div>

          {/* Service 2: AI Voice Receptionist */}
          <div className="space-y-3 border-t border-white/[0.08] pt-5">
            <h3 className="font-mono text-[11px] uppercase tracking-wider text-emerald-400">
              2. 24/7 AI Voice Receptionist Profile
            </h3>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label className="block text-xs text-zinc-400 mb-1">Receptionist Persona Name</label>
                <input
                  value={form.ai_persona_name}
                  onChange={(e) => setForm({ ...form, ai_persona_name: e.target.value })}
                  placeholder="Ava"
                  className="h-9 w-full rounded-lg border border-white/10 bg-zinc-950 px-3 text-xs text-zinc-100 outline-none focus:border-white/30"
                />
              </div>
              <div>
                <label className="block text-xs text-zinc-400 mb-1">Neural Voice</label>
                <div className="flex gap-1.5">
                  <select
                    value={form.ai_voice_id}
                    onChange={(e) => setForm({ ...form, ai_voice_id: e.target.value })}
                    className="h-9 flex-1 rounded-lg border border-white/10 bg-zinc-950 px-2.5 text-xs text-zinc-100 outline-none"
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
                  <button
                    type="button"
                    onClick={() =>
                      speakNeural(
                        `Hi, thanks for calling ${form.name || "our office"}. This is ${form.ai_persona_name || "Ava"}. How can I help you today?`,
                        form.ai_voice_id
                      )
                    }
                    className="flex h-9 w-9 items-center justify-center rounded-lg border border-white/10 bg-zinc-900 text-zinc-300 hover:text-white"
                    title="Preview neural voice"
                  >
                    <Volume2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
              <div>
                <label className="block text-xs text-zinc-400 mb-1">Business Hours</label>
                <input
                  value={form.business_hours}
                  onChange={(e) => setForm({ ...form, business_hours: e.target.value })}
                  className="h-9 w-full rounded-lg border border-white/10 bg-zinc-950 px-3 text-xs text-zinc-100 outline-none"
                />
              </div>
              <div>
                <label className="block text-xs text-zinc-400 mb-1">Assigned Twilio Number (optional)</label>
                <input
                  value={form.twilio_number}
                  onChange={(e) => setForm({ ...form, twilio_number: e.target.value })}
                  placeholder="+1 (512) 555-0100"
                  className="h-9 w-full rounded-lg border border-white/10 bg-zinc-950 px-3 font-mono text-xs text-zinc-100 outline-none"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs text-zinc-400 mb-1">Opening Greeting Line</label>
              <input
                value={form.greeting_message}
                onChange={(e) => setForm({ ...form, greeting_message: e.target.value })}
                placeholder="Auto-generated if left blank..."
                className="h-9 w-full rounded-lg border border-white/10 bg-zinc-950 px-3 text-xs text-zinc-100 outline-none"
              />
            </div>

            <div>
              <label className="block text-xs text-zinc-400 mb-1">
                Services, Pricing &amp; FAQ Knowledge Base
              </label>
              <textarea
                rows={4}
                value={form.services_knowledge}
                onChange={(e) => setForm({ ...form, services_knowledge: e.target.value })}
                placeholder="Describe services, pricing estimates, emergency dispatch rules, service radius..."
                className="w-full rounded-lg border border-white/10 bg-zinc-950 p-3 text-xs text-zinc-100 outline-none focus:border-white/30"
              />
            </div>
          </div>

          {/* Service 1: Outbound & Alerts */}
          <div className="space-y-3 border-t border-white/[0.08] pt-5">
            <h3 className="font-mono text-[11px] uppercase tracking-wider text-zinc-400">
              3. Cold Outbound Offer &amp; Lead Alerts
            </h3>
            <div>
              <label className="block text-xs text-zinc-400 mb-1">
                Outbound Pitch / Value Proposition (used by Gemini)
              </label>
              <textarea
                rows={3}
                value={form.outbound_offer}
                onChange={(e) => setForm({ ...form, outbound_offer: e.target.value })}
                placeholder="e.g. We install commercial roof maintenance plans that extend roof life by 10+ years with zero upfront inspection cost."
                className="w-full rounded-lg border border-white/10 bg-zinc-950 p-3 text-xs text-zinc-100 outline-none focus:border-white/30"
              />
            </div>
            <div>
              <label className="block text-xs text-zinc-400 mb-1">
                Instant Booking Webhook URL (Slack / Discord / Zapier / n8n — optional)
              </label>
              <input
                value={form.notification_webhook}
                onChange={(e) => setForm({ ...form, notification_webhook: e.target.value })}
                placeholder="https://discord.com/api/webhooks/..."
                className="h-9 w-full rounded-lg border border-white/10 bg-zinc-950 px-3 font-mono text-xs text-zinc-100 outline-none"
              />
            </div>
          </div>

          <div className="flex justify-end gap-2 border-t border-white/[0.08] pt-4">
            <button
              type="button"
              onClick={() => setDrawerOpen(false)}
              className="rounded-lg border border-white/10 px-4 py-2 text-xs text-zinc-300 hover:bg-white/5"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="rounded-lg bg-zinc-100 px-5 py-2 text-xs font-semibold text-zinc-950 hover:bg-white disabled:opacity-50"
            >
              {saving ? "Saving..." : editingId ? "Save Changes" : "Create Workspace"}
            </button>
          </div>
        </form>
      </SlideOver>
    </motion.div>
  );
}
