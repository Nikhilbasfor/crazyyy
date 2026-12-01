import { useEffect, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { motion } from "framer-motion";
import {
  Search,
  Sparkles,
  Send,
  Download,
  Plus,
  Server,
  Trash2,
  CheckCircle2,
  ExternalLink,
  RefreshCw,
  Globe,
  MessageSquareReply,
} from "lucide-react";
import { toast } from "sonner";
import { api } from "../../lib/api";
import { cn, formatRelativeTime, statusPillClasses } from "../../lib/utils";
import type { Lead, SmtpAccount } from "../../types";
import type { AdminOutletContext } from "../AdminLayout";
import { SlideOver } from "../../components/SlideOver";

export function OutboundPage() {
  const { clients, selectedClientId } = useOutletContext<AdminOutletContext>();
  const [tab, setTab] = useState<"pipeline" | "smtp">("pipeline");

  // Scraper state
  const [scrapeClientId, setScrapeClientId] = useState<number>(selectedClientId || clients[0]?.id || 0);
  const [niche, setNiche] = useState("");
  const [location, setLocation] = useState("");
  const [limit, setLimit] = useState(12);
  const [scraping, setScraping] = useState(false);

  // Leads state
  const [leads, setLeads] = useState<Lead[]>([]);
  const [loadingLeads, setLoadingLeads] = useState(true);
  const [statusFilter, setStatusFilter] = useState("all");
  const [searchTerm, setSearchTerm] = useState("");
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [personalizing, setPersonalizing] = useState(false);
  const [dispatching, setDispatching] = useState(false);

  // Lead Inspector Drawer
  const [activeLead, setActiveLead] = useState<Lead | null>(null);
  const [editSubject, setEditSubject] = useState("");
  const [editBody, setEditBody] = useState("");
  const [editEmail, setEditEmail] = useState("");
  const [editReply, setEditReply] = useState("");
  const [savingLead, setSavingLead] = useState(false);

  // Manual Lead Drawer
  const [manualOpen, setManualOpen] = useState(false);
  const [manualForm, setManualForm] = useState({
    business_name: "",
    contact_name: "",
    email: "",
    phone: "",
    website: "",
    city: "",
    category: "",
  });

  // SMTP Accounts state
  const [smtpAccounts, setSmtpAccounts] = useState<SmtpAccount[]>([]);
  const [selectedSmtpId, setSelectedSmtpId] = useState<number>(0);
  const [smtpOpen, setSmtpOpen] = useState(false);
  const [testingSmtpId, setTestingSmtpId] = useState<number | null>(null);
  const [smtpForm, setSmtpForm] = useState({
    label: "Brevo HTTPS API (300/day Free)",
    from_name: "",
    from_email: "",
    smtp_host: "api.brevo.com",
    smtp_port: 443,
    smtp_username: "api-key",
    smtp_password: "",
    use_tls: true,
    daily_limit: 250,
    delay_seconds: 20,
  });

  useEffect(() => {
    if (selectedClientId) setScrapeClientId(selectedClientId);
    else if (!scrapeClientId && clients[0]) setScrapeClientId(clients[0].id);
  }, [selectedClientId, clients]);

  const loadLeads = async () => {
    setLoadingLeads(true);
    try {
      const res = await api.listLeads({
        client_id: selectedClientId,
        status: statusFilter,
        search: searchTerm,
      });
      setLeads(res.leads);
    } finally {
      setLoadingLeads(false);
    }
  };

  const loadSmtp = async () => {
    try {
      const res = await api.listSmtp();
      setSmtpAccounts(res.accounts);
      if (res.accounts.length && !selectedSmtpId) {
        setSelectedSmtpId(res.accounts[0].id);
      }
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    loadLeads();
  }, [selectedClientId, statusFilter]);

  useEffect(() => {
    loadSmtp();
  }, []);

  const handleScrape = async (e: React.FormEvent) => {
    e.preventDefault();
    const cid = scrapeClientId || clients[0]?.id;
    if (!cid) {
      toast.error("Create a Client Workspace first before scraping leads.");
      return;
    }
    if (!niche.trim() || !location.trim()) {
      toast.error("Enter both a target niche and a city/region.");
      return;
    }

    setScraping(true);
    const toastId = toast.loading(`Scraping "${niche}" in ${location} & crawling websites for emails...`);
    try {
      const res = await api.scrapeLeads({
        client_id: cid,
        niche: niche.trim(),
        location: location.trim(),
        limit,
      });
      toast.success(
        `Extracted ${res.scraped_count} businesses (${res.emails_found} emails found) via ${res.provider}`,
        { id: toastId }
      );
      if (res.warnings?.length) {
        toast.info(res.warnings[0]);
      }
      await loadLeads();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Scrape failed", { id: toastId });
    } finally {
      setScraping(false);
    }
  };

  const toggleSelect = (id: number) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const toggleSelectAll = () => {
    if (selectedIds.length === leads.length) setSelectedIds([]);
    else setSelectedIds(leads.map((l) => l.id));
  };

  const handlePersonalize = async (ids: number[]) => {
    if (!ids.length) {
      toast.error("Select at least one lead.");
      return;
    }
    setPersonalizing(true);
    const tid = toast.loading(`Gemini is writing personalized 1-to-1 emails for ${ids.length} lead(s)...`);
    try {
      const res = await api.personalizeLeads(ids);
      toast.success(`Drafted ${res.updated_count} personalized cold email(s)`, { id: tid });
      await loadLeads();
      if (activeLead && res.leads.length === 1 && res.leads[0].id === activeLead.id) {
        openLeadInspector(res.leads[0]);
      }
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Personalization failed", { id: tid });
    } finally {
      setPersonalizing(false);
    }
  };

  const handleDispatch = async (ids: number[]) => {
    if (!ids.length) {
      toast.error("Select leads with drafted emails first.");
      return;
    }
    if (!selectedSmtpId) {
      toast.error("Add an SMTP sending inbox in the 'Sending Inboxes' tab first.");
      setTab("smtp");
      return;
    }
    setDispatching(true);
    try {
      const res = await api.dispatchEmails(ids, selectedSmtpId);
      toast.success(
        `Queued ${res.queued_count} email(s) via ${res.smtp_label} (${res.delay_seconds}s pacing)`
      );
      setSelectedIds([]);
      await loadLeads();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Dispatch failed");
    } finally {
      setDispatching(false);
    }
  };

  const openLeadInspector = (lead: Lead) => {
    setActiveLead(lead);
    setEditEmail(lead.email || "");
    setEditSubject(lead.email_subject || "");
    setEditBody(lead.email_body || "");
    setEditReply(lead.reply_snippet || "");
  };

  const handleSaveLead = async (markReplied = false) => {
    if (!activeLead) return;
    setSavingLead(true);
    try {
      const payload: Partial<Lead> = {
        email: editEmail,
        email_subject: editSubject,
        email_body: editBody,
        reply_snippet: editReply,
      };
      if (markReplied) payload.email_status = "replied";
      else if (editSubject && editBody && activeLead.email_status === "scraped") {
        payload.email_status = "drafted";
      }
      const res = await api.updateLead(activeLead.id, payload);
      setActiveLead(res.lead);
      toast.success(markReplied ? "Lead marked as Replied" : "Lead draft saved");
      await loadLeads();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Update failed");
    } finally {
      setSavingLead(false);
    }
  };

  const handleAddManualLead = async (e: React.FormEvent) => {
    e.preventDefault();
    const cid = scrapeClientId || clients[0]?.id;
    if (!cid) {
      toast.error("Create a client workspace first.");
      return;
    }
    try {
      await api.addManualLead({ client_id: cid, ...manualForm });
      toast.success("Prospect added to pipeline");
      setManualOpen(false);
      setManualForm({ business_name: "", contact_name: "", email: "", phone: "", website: "", city: "", category: "" });
      await loadLeads();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to add lead");
    }
  };

  const applySmtpPreset = (provider: "brevo_api" | "resend_api" | "gmail") => {
    if (provider === "brevo_api") {
      setSmtpForm((f) => ({
        ...f,
        label: "Brevo HTTPS API (300/day Free)",
        smtp_host: "api.brevo.com",
        smtp_port: 443,
        smtp_username: "api-key",
        use_tls: true,
        daily_limit: 250,
        delay_seconds: 20,
      }));
    } else if (provider === "resend_api") {
      setSmtpForm((f) => ({
        ...f,
        label: "Resend HTTPS API (100/day Free)",
        smtp_host: "api.resend.com",
        smtp_port: 443,
        smtp_username: "api-key",
        use_tls: true,
        daily_limit: 100,
        delay_seconds: 25,
      }));
    } else {
      setSmtpForm((f) => ({
        ...f,
        label: "Gmail App Password (SMTP)",
        smtp_host: "smtp.gmail.com",
        smtp_port: 587,
        smtp_username: f.from_email || "",
        use_tls: true,
        daily_limit: 50,
        delay_seconds: 60,
      }));
    }
  };

  const handleSaveSmtp = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await api.createSmtp({ ...smtpForm, client_id: selectedClientId });
      toast.success(`Inbox "${res.account.label}" added`);
      setSmtpOpen(false);
      await loadSmtp();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Could not save SMTP account");
    }
  };

  const handleTestSmtp = async (id: number) => {
    setTestingSmtpId(id);
    try {
      const res = await api.testSmtp(id);
      if (res.ok) toast.success(res.message);
      else toast.error(res.message);
      await loadSmtp();
    } finally {
      setTestingSmtpId(null);
    }
  };

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      {/* Header + Tabs */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-zinc-100">Outbound Lead Engine</h1>
          <p className="mt-1 text-xs text-zinc-400">
            Scrape live businesses, extract emails, personalize 1-to-1 copy with Gemini, and dispatch safely.
          </p>
        </div>

        <div className="flex items-center gap-1 rounded-xl border border-white/[0.08] bg-[#101013] p-1">
          {[
            { id: "pipeline", label: "Scraper & Pipeline" },
            { id: "smtp", label: `Sending Inboxes (${smtpAccounts.length})` },
          ].map((t) => (
            <button
              key={t.id}
              onClick={() => setTab(t.id as "pipeline" | "smtp")}
              className={cn(
                "relative rounded-lg px-3.5 py-1.5 text-xs font-medium transition-colors",
                tab === t.id ? "text-zinc-950" : "text-zinc-400 hover:text-zinc-200"
              )}
            >
              {tab === t.id && (
                <motion.span
                  layoutId="outboundTabPill"
                  transition={{ type: "spring", stiffness: 420, damping: 32 }}
                  className="absolute inset-0 rounded-lg bg-zinc-100"
                />
              )}
              <span className="relative z-10">{t.label}</span>
            </button>
          ))}
        </div>
      </div>

      {tab === "pipeline" ? (
        <div className="space-y-5">
          {/* Live Scraper Control Bar */}
          <form
            onSubmit={handleScrape}
            className="rounded-2xl border border-white/[0.08] bg-[#101013] p-5"
          >
            <div className="mb-3 flex items-center justify-between">
              <div className="flex items-center gap-2 font-mono text-[11px] uppercase tracking-wider text-emerald-400">
                <Globe className="h-3.5 w-3.5" />
                Live Business Discovery &amp; Email Extractor
              </div>
              <span className="text-[11px] text-zinc-500">
                Google Maps (Apify) + Zero-Cost Web Crawler
              </span>
            </div>

            <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
              <div className="md:col-span-3">
                <label className="block text-[11px] text-zinc-400 mb-1">Client Workspace</label>
                <select
                  value={scrapeClientId}
                  onChange={(e) => setScrapeClientId(Number(e.target.value))}
                  className="h-10 w-full rounded-lg border border-white/10 bg-[#09090B] px-3 text-xs text-zinc-100 outline-none"
                >
                  {clients.length === 0 && <option value={0}>No clients yet</option>}
                  {clients.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="md:col-span-3">
                <label className="block text-[11px] text-zinc-400 mb-1">Target Niche / Industry</label>
                <input
                  value={niche}
                  onChange={(e) => setNiche(e.target.value)}
                  placeholder="e.g. Roofing contractors, Dentists"
                  className="h-10 w-full rounded-lg border border-white/10 bg-[#09090B] px-3 text-xs text-zinc-100 outline-none focus:border-white/30"
                />
              </div>

              <div className="md:col-span-3">
                <label className="block text-[11px] text-zinc-400 mb-1">Target City / Country</label>
                <input
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                  placeholder="e.g. Austin, TX or London, UK"
                  className="h-10 w-full rounded-lg border border-white/10 bg-[#09090B] px-3 text-xs text-zinc-100 outline-none focus:border-white/30"
                />
              </div>

              <div className="md:col-span-1">
                <label className="block text-[11px] text-zinc-400 mb-1">Max</label>
                <input
                  type="number"
                  min={3}
                  max={35}
                  value={limit}
                  onChange={(e) => setLimit(Number(e.target.value))}
                  className="h-10 w-full rounded-lg border border-white/10 bg-[#09090B] px-2.5 text-center font-mono text-xs text-zinc-100 outline-none"
                />
              </div>

              <div className="flex items-end md:col-span-2">
                <button
                  type="submit"
                  disabled={scraping}
                  className="flex h-10 w-full items-center justify-center gap-1.5 rounded-lg bg-emerald-500 px-4 text-xs font-semibold text-zinc-950 transition hover:bg-emerald-400 disabled:opacity-50"
                >
                  {scraping ? (
                    <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Search className="h-3.5 w-3.5" />
                  )}
                  {scraping ? "Crawling..." : "Extract Leads"}
                </button>
              </div>
            </div>
          </form>

          {/* Action Toolbar */}
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-zinc-500" />
                <input
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && loadLeads()}
                  placeholder="Search business or email..."
                  className="h-9 w-56 rounded-lg border border-white/10 bg-[#101013] pl-8 pr-3 text-xs text-zinc-100 outline-none focus:border-white/25"
                />
              </div>

              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="h-9 rounded-lg border border-white/10 bg-[#101013] px-3 text-xs text-zinc-300 outline-none"
              >
                <option value="all">All Statuses</option>
                <option value="scraped">Scraped</option>
                <option value="drafted">Drafted</option>
                <option value="queued">Queued</option>
                <option value="sent">Sent</option>
                <option value="replied">Replied</option>
                <option value="no_email">No Email</option>
                <option value="failed">Failed</option>
              </select>

              <button
                onClick={() => setManualOpen(true)}
                className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-white/10 bg-[#101013] px-3 text-xs text-zinc-300 hover:border-white/25 hover:text-white"
              >
                <Plus className="h-3.5 w-3.5" />
                Add Lead
              </button>

              <a
                href={`/api/outbound/leads/export.csv${selectedClientId ? `?client_id=${selectedClientId}` : ""}`}
                className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-white/10 bg-[#101013] px-3 text-xs text-zinc-300 hover:border-white/25 hover:text-white"
              >
                <Download className="h-3.5 w-3.5" />
                CSV
              </a>
            </div>

            {/* Batch Actions */}
            <div className="flex flex-wrap items-center gap-2">
              {selectedIds.length > 0 && (
                <span className="font-mono text-[11px] text-zinc-400">
                  {selectedIds.length} selected
                </span>
              )}

              <button
                onClick={() => handlePersonalize(selectedIds)}
                disabled={personalizing || selectedIds.length === 0}
                className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-white/15 bg-zinc-900 px-3.5 text-xs font-medium text-zinc-100 transition hover:bg-zinc-800 disabled:opacity-40"
              >
                <Sparkles className={cn("h-3.5 w-3.5 text-emerald-400", personalizing && "animate-spin")} />
                Write AI Emails
              </button>

              {smtpAccounts.length > 0 && (
                <select
                  value={selectedSmtpId}
                  onChange={(e) => setSelectedSmtpId(Number(e.target.value))}
                  className="h-9 rounded-lg border border-white/10 bg-[#101013] px-2.5 text-xs text-zinc-300 outline-none"
                >
                  {smtpAccounts.map((a) => (
                    <option key={a.id} value={a.id}>
                      Via {a.label} ({a.sent_today}/{a.daily_limit})
                    </option>
                  ))}
                </select>
              )}

              <button
                onClick={() => handleDispatch(selectedIds)}
                disabled={dispatching || selectedIds.length === 0}
                className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-zinc-100 px-3.5 text-xs font-semibold text-zinc-950 transition hover:bg-white disabled:opacity-40"
              >
                <Send className="h-3.5 w-3.5" />
                Send Selected
              </button>
            </div>
          </div>

          {/* Leads Table */}
          <div className="overflow-hidden rounded-2xl border border-white/[0.08] bg-[#101013]">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-white/[0.07] bg-[#0D0D10] font-mono text-[10px] uppercase tracking-wider text-zinc-500">
                    <th className="w-10 px-4 py-3">
                      <input
                        type="checkbox"
                        checked={leads.length > 0 && selectedIds.length === leads.length}
                        onChange={toggleSelectAll}
                        className="accent-emerald-400"
                      />
                    </th>
                    <th className="px-4 py-3">Business</th>
                    <th className="px-4 py-3">Email &amp; Phone</th>
                    <th className="px-4 py-3">AI Draft Subject</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3 text-right">Added</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/[0.06]">
                  {loadingLeads ? (
                    <tr>
                      <td colSpan={6} className="px-4 py-12 text-center text-zinc-500">
                        Loading leads...
                      </td>
                    </tr>
                  ) : leads.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="px-4 py-14 text-center text-zinc-500">
                        No leads in this view yet. Enter a niche and city above to scrape real businesses.
                      </td>
                    </tr>
                  ) : (
                    leads.map((l) => (
                      <tr
                        key={l.id}
                        className="group cursor-pointer transition hover:bg-white/[0.025]"
                        onClick={() => openLeadInspector(l)}
                      >
                        <td className="px-4 py-3.5" onClick={(e) => e.stopPropagation()}>
                          <input
                            type="checkbox"
                            checked={selectedIds.includes(l.id)}
                            onChange={() => toggleSelect(l.id)}
                            className="accent-emerald-400"
                          />
                        </td>
                        <td className="px-4 py-3.5">
                          <div className="font-medium text-zinc-100">{l.business_name}</div>
                          <div className="mt-0.5 text-[11px] text-zinc-500">
                            {[l.category, l.city, l.rating ? `${l.rating}★` : ""].filter(Boolean).join(" · ")}
                          </div>
                        </td>
                        <td className="px-4 py-3.5">
                          <div className="font-mono text-[11px] text-zinc-200">
                            {l.email || <span className="text-zinc-600">No email found</span>}
                          </div>
                          {l.phone && <div className="mt-0.5 font-mono text-[10px] text-zinc-500">{l.phone}</div>}
                        </td>
                        <td className="px-4 py-3.5 max-w-[260px]">
                          {l.email_subject ? (
                            <span className="block truncate text-zinc-300">{l.email_subject}</span>
                          ) : (
                            <span className="text-zinc-600">Click to personalize with Gemini</span>
                          )}
                        </td>
                        <td className="px-4 py-3.5">
                          <span
                            className={cn(
                              "inline-flex rounded-full border px-2 py-0.5 font-mono text-[10px] uppercase",
                              statusPillClasses(l.email_status)
                            )}
                          >
                            {l.email_status.replace("_", " ")}
                          </span>
                        </td>
                        <td className="px-4 py-3.5 text-right text-[11px] text-zinc-500">
                          {formatRelativeTime(l.created_at)}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      ) : (
        /* Tab 2: Multi-Inbox SMTP Sending Accounts */
        <div className="space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-white/[0.08] bg-[#101013] p-5">
            <div>
              <h2 className="text-sm font-semibold text-zinc-100">Connected SMTP Sending Inboxes</h2>
              <p className="mt-1 text-xs text-zinc-400">
                Use Brevo&apos;s free tier (300 emails/day free forever) or Gmail App Passwords with safe pacing delays.
              </p>
            </div>
            <button
              onClick={() => setSmtpOpen(true)}
              className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-zinc-100 px-4 text-xs font-semibold text-zinc-950 hover:bg-white"
            >
              <Plus className="h-3.5 w-3.5" />
              Connect Sending Inbox
            </button>
          </div>

          {smtpAccounts.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-white/10 bg-[#101013] py-14 text-center">
              <Server className="mx-auto h-5 w-5 text-zinc-500 mb-2" />
              <p className="text-sm font-medium text-zinc-200">No SMTP inbox connected yet</p>
              <p className="mt-1 text-xs text-zinc-500">
                Connect a free Brevo SMTP relay or Gmail App Password to send personalized emails directly.
              </p>
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {smtpAccounts.map((acc) => (
                <div
                  key={acc.id}
                  className="rounded-2xl border border-white/[0.08] bg-[#101013] p-5 space-y-3"
                >
                  <div className="flex items-start justify-between">
                    <div>
                      <div className="flex items-center gap-2">
                        <h3 className="text-sm font-semibold text-zinc-100">{acc.label}</h3>
                        <span
                          className={cn(
                            "rounded-full border px-2 py-0.5 font-mono text-[10px] uppercase",
                            statusPillClasses(acc.status)
                          )}
                        >
                          {acc.status}
                        </span>
                      </div>
                      <p className="mt-0.5 font-mono text-[11px] text-zinc-400">
                        {acc.from_name} &lt;{acc.from_email}&gt;
                      </p>
                    </div>
                    <button
                      onClick={async () => {
                        await api.deleteSmtp(acc.id);
                        toast.success("SMTP account removed");
                        loadSmtp();
                      }}
                      className="rounded-lg p-1.5 text-zinc-500 hover:bg-rose-500/10 hover:text-rose-400"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>

                  <div className="grid grid-cols-3 gap-2 rounded-xl border border-white/[0.06] bg-[#0B0B0D] p-3 font-mono text-[11px]">
                    <div>
                      <span className="block text-[9px] text-zinc-500">HOST</span>
                      <span className="truncate block text-zinc-300">{acc.smtp_host}</span>
                    </div>
                    <div>
                      <span className="block text-[9px] text-zinc-500">TODAY</span>
                      <span className="text-emerald-400">
                        {acc.sent_today} / {acc.daily_limit}
                      </span>
                    </div>
                    <div>
                      <span className="block text-[9px] text-zinc-500">PACING</span>
                      <span className="text-zinc-300">{acc.delay_seconds}s gap</span>
                    </div>
                  </div>

                  {acc.last_error && (
                    <div className="rounded-lg border border-rose-500/20 bg-rose-500/10 px-3 py-2 text-[11px] text-rose-300">
                      {acc.last_error}
                    </div>
                  )}

                  <button
                    onClick={() => handleTestSmtp(acc.id)}
                    disabled={testingSmtpId === acc.id}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-white/10 bg-zinc-900 px-3 py-1.5 text-xs text-zinc-200 hover:border-white/25"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                    {testingSmtpId === acc.id ? "Testing handshake..." : "Test SMTP Connection"}
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Lead & Email Composer Slide-Over */}
      <SlideOver
        open={Boolean(activeLead)}
        onClose={() => setActiveLead(null)}
        title={activeLead?.business_name || "Lead Details"}
        subtitle={
          activeLead
            ? `${activeLead.category || "Business"} · ${activeLead.city || ""}`
            : undefined
        }
        widthClass="max-w-xl"
      >
        {activeLead && (
          <div className="space-y-5 pb-8">
            {/* Prospect Meta */}
            <div className="rounded-xl border border-white/[0.07] bg-[#121215] p-4 space-y-2 text-xs">
              <div className="flex items-center justify-between">
                <span className="text-zinc-500">Status</span>
                <span
                  className={cn(
                    "rounded-full border px-2 py-0.5 font-mono text-[10px] uppercase",
                    statusPillClasses(activeLead.email_status)
                  )}
                >
                  {activeLead.email_status}
                </span>
              </div>
              {activeLead.website && (
                <div className="flex items-center justify-between gap-2">
                  <span className="text-zinc-500">Website</span>
                  <a
                    href={activeLead.website.startsWith("http") ? activeLead.website : `https://${activeLead.website}`}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 font-mono text-[11px] text-emerald-400 hover:underline truncate"
                  >
                    {activeLead.website}
                    <ExternalLink className="h-3 w-3 shrink-0" />
                  </a>
                </div>
              )}
              {activeLead.phone && (
                <div className="flex items-center justify-between">
                  <span className="text-zinc-500">Phone</span>
                  <span className="font-mono text-zinc-200">{activeLead.phone}</span>
                </div>
              )}
              {activeLead.website_summary && (
                <div className="border-t border-white/[0.06] pt-2 mt-2">
                  <span className="block font-mono text-[10px] uppercase text-zinc-500 mb-1">
                    Crawled Site Context
                  </span>
                  <p className="text-[11px] leading-relaxed text-zinc-400">
                    {activeLead.website_summary}
                  </p>
                </div>
              )}
            </div>

            {/* Email Editor */}
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <label className="text-xs font-semibold text-zinc-200">Personalized Cold Email</label>
                <button
                  type="button"
                  disabled={personalizing}
                  onClick={() => handlePersonalize([activeLead.id])}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 text-[11px] font-medium text-emerald-300 hover:bg-emerald-500/20"
                >
                  <Sparkles className="h-3 w-3" />
                  {personalizing ? "Generating..." : "Generate with Gemini"}
                </button>
              </div>

              <div>
                <label className="block text-[11px] text-zinc-400 mb-1">Recipient Email</label>
                <input
                  value={editEmail}
                  onChange={(e) => setEditEmail(e.target.value)}
                  placeholder="owner@business.com"
                  className="h-9 w-full rounded-lg border border-white/10 bg-zinc-950 px-3 font-mono text-xs text-zinc-100 outline-none focus:border-white/30"
                />
              </div>

              <div>
                <label className="block text-[11px] text-zinc-400 mb-1">Subject Line</label>
                <input
                  value={editSubject}
                  onChange={(e) => setEditSubject(e.target.value)}
                  placeholder="quick question about..."
                  className="h-9 w-full rounded-lg border border-white/10 bg-zinc-950 px-3 text-xs text-zinc-100 outline-none focus:border-white/30"
                />
              </div>

              <div>
                <label className="block text-[11px] text-zinc-400 mb-1">Body</label>
                <textarea
                  rows={7}
                  value={editBody}
                  onChange={(e) => setEditBody(e.target.value)}
                  className="w-full rounded-lg border border-white/10 bg-zinc-950 p-3 text-xs leading-relaxed text-zinc-100 outline-none focus:border-white/30"
                />
              </div>
            </div>

            {/* Reply Logger */}
            <div className="space-y-2 border-t border-white/[0.08] pt-4">
              <label className="flex items-center gap-1.5 text-xs font-medium text-zinc-300">
                <MessageSquareReply className="h-3.5 w-3.5 text-emerald-400" />
                Log Prospect Reply (visible in Client Portal)
              </label>
              <textarea
                rows={2}
                value={editReply}
                onChange={(e) => setEditReply(e.target.value)}
                placeholder="Paste positive reply here, e.g. 'Yes, call me Thursday at 2pm...'"
                className="w-full rounded-lg border border-white/10 bg-zinc-950 p-2.5 text-xs text-zinc-100 outline-none"
              />
            </div>

            {activeLead.error_message && (
              <div className="rounded-lg border border-rose-500/20 bg-rose-500/10 p-3 text-xs text-rose-300">
                Last error: {activeLead.error_message}
              </div>
            )}

            <div className="flex flex-wrap items-center justify-between gap-2 border-t border-white/[0.08] pt-4">
              <button
                onClick={async () => {
                  await api.deleteLead(activeLead.id);
                  toast.success("Lead deleted");
                  setActiveLead(null);
                  loadLeads();
                }}
                className="inline-flex items-center gap-1 rounded-lg px-2.5 py-2 text-xs text-rose-400 hover:bg-rose-500/10"
              >
                <Trash2 className="h-3.5 w-3.5" />
                Delete
              </button>

              <div className="flex items-center gap-2">
                <button
                  disabled={savingLead}
                  onClick={() => handleSaveLead(true)}
                  className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs font-medium text-emerald-300 hover:bg-emerald-500/20"
                >
                  Mark Replied
                </button>
                <button
                  disabled={savingLead}
                  onClick={() => handleSaveLead(false)}
                  className="rounded-lg border border-white/15 bg-zinc-900 px-3.5 py-2 text-xs font-medium text-zinc-100 hover:bg-zinc-800"
                >
                  Save Draft
                </button>
                <button
                  disabled={dispatching || !editEmail || !editSubject || !editBody}
                  onClick={async () => {
                    await handleSaveLead(false);
                    await handleDispatch([activeLead.id]);
                  }}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-zinc-100 px-4 py-2 text-xs font-semibold text-zinc-950 hover:bg-white disabled:opacity-40"
                >
                  <Send className="h-3.5 w-3.5" />
                  Send Now
                </button>
              </div>
            </div>
          </div>
        )}
      </SlideOver>

      {/* Manual Lead Slide-Over */}
      <SlideOver
        open={manualOpen}
        onClose={() => setManualOpen(false)}
        title="Add Prospect Manually"
        subtitle="Add any target company to generate personalized Gemini copy."
      >
        <form onSubmit={handleAddManualLead} className="space-y-3.5">
          <div>
            <label className="block text-xs text-zinc-400 mb-1">Business Name *</label>
            <input
              required
              value={manualForm.business_name}
              onChange={(e) => setManualForm({ ...manualForm, business_name: e.target.value })}
              className="h-9 w-full rounded-lg border border-white/10 bg-zinc-950 px-3 text-xs text-zinc-100 outline-none"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-zinc-400 mb-1">Email</label>
              <input
                type="email"
                value={manualForm.email}
                onChange={(e) => setManualForm({ ...manualForm, email: e.target.value })}
                className="h-9 w-full rounded-lg border border-white/10 bg-zinc-950 px-3 text-xs text-zinc-100 outline-none"
              />
            </div>
            <div>
              <label className="block text-xs text-zinc-400 mb-1">Phone</label>
              <input
                value={manualForm.phone}
                onChange={(e) => setManualForm({ ...manualForm, phone: e.target.value })}
                className="h-9 w-full rounded-lg border border-white/10 bg-zinc-950 px-3 text-xs text-zinc-100 outline-none"
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-zinc-400 mb-1">City</label>
              <input
                value={manualForm.city}
                onChange={(e) => setManualForm({ ...manualForm, city: e.target.value })}
                className="h-9 w-full rounded-lg border border-white/10 bg-zinc-950 px-3 text-xs text-zinc-100 outline-none"
              />
            </div>
            <div>
              <label className="block text-xs text-zinc-400 mb-1">Category</label>
              <input
                value={manualForm.category}
                onChange={(e) => setManualForm({ ...manualForm, category: e.target.value })}
                className="h-9 w-full rounded-lg border border-white/10 bg-zinc-950 px-3 text-xs text-zinc-100 outline-none"
              />
            </div>
          </div>
          <div>
            <label className="block text-xs text-zinc-400 mb-1">Website</label>
            <input
              value={manualForm.website}
              onChange={(e) => setManualForm({ ...manualForm, website: e.target.value })}
              placeholder="https://..."
              className="h-9 w-full rounded-lg border border-white/10 bg-zinc-950 px-3 text-xs text-zinc-100 outline-none"
            />
          </div>
          <div className="flex justify-end gap-2 pt-4">
            <button
              type="button"
              onClick={() => setManualOpen(false)}
              className="rounded-lg border border-white/10 px-4 py-2 text-xs text-zinc-300"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="rounded-lg bg-zinc-100 px-4 py-2 text-xs font-semibold text-zinc-950"
            >
              Add Prospect
            </button>
          </div>
        </form>
      </SlideOver>

      {/* Connect SMTP / HTTPS API Slide-Over */}
      <SlideOver
        open={smtpOpen}
        onClose={() => setSmtpOpen(false)}
        title="Connect Sending Inbox"
        subtitle="Recommended on Render Free Tier: Brevo HTTPS API (300/day free, port 443 — never blocked)."
      >
        <form onSubmit={handleSaveSmtp} className="space-y-4">
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => applySmtpPreset("brevo_api")}
              className="rounded-md border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 text-[11px] font-medium text-emerald-300"
            >
              Brevo HTTPS API (300/day Free · Recommended)
            </button>
            <button
              type="button"
              onClick={() => applySmtpPreset("resend_api")}
              className="rounded-md border border-white/10 bg-zinc-900 px-2.5 py-1 text-[11px] text-zinc-300"
            >
              Resend HTTPS API (100/day Free)
            </button>
            <button
              type="button"
              onClick={() => applySmtpPreset("gmail")}
              className="rounded-md border border-white/10 bg-zinc-900 px-2.5 py-1 text-[11px] text-zinc-300"
            >
              Gmail SMTP (IPv4)
            </button>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="col-span-2">
              <label className="block text-xs text-zinc-400 mb-1">Inbox Label *</label>
              <input
                required
                value={smtpForm.label}
                onChange={(e) => setSmtpForm({ ...smtpForm, label: e.target.value })}
                placeholder="Brevo Primary"
                className="h-9 w-full rounded-lg border border-white/10 bg-zinc-950 px-3 text-xs text-zinc-100 outline-none"
              />
            </div>
            <div>
              <label className="block text-xs text-zinc-400 mb-1">From Name *</label>
              <input
                required
                value={smtpForm.from_name}
                onChange={(e) => setSmtpForm({ ...smtpForm, from_name: e.target.value })}
                placeholder="Alex from Relay"
                className="h-9 w-full rounded-lg border border-white/10 bg-zinc-950 px-3 text-xs text-zinc-100 outline-none"
              />
            </div>
            <div>
              <label className="block text-xs text-zinc-400 mb-1">From Email *</label>
              <input
                required
                type="email"
                value={smtpForm.from_email}
                onChange={(e) => setSmtpForm({ ...smtpForm, from_email: e.target.value })}
                placeholder="alex@domain.com"
                className="h-9 w-full rounded-lg border border-white/10 bg-zinc-950 px-3 text-xs text-zinc-100 outline-none"
              />
            </div>
            <div>
              <label className="block text-xs text-zinc-400 mb-1">SMTP Host *</label>
              <input
                required
                value={smtpForm.smtp_host}
                onChange={(e) => setSmtpForm({ ...smtpForm, smtp_host: e.target.value })}
                className="h-9 w-full rounded-lg border border-white/10 bg-zinc-950 px-3 font-mono text-xs text-zinc-100 outline-none"
              />
            </div>
            <div>
              <label className="block text-xs text-zinc-400 mb-1">SMTP Port *</label>
              <input
                required
                type="number"
                value={smtpForm.smtp_port}
                onChange={(e) => setSmtpForm({ ...smtpForm, smtp_port: Number(e.target.value) })}
                className="h-9 w-full rounded-lg border border-white/10 bg-zinc-950 px-3 font-mono text-xs text-zinc-100 outline-none"
              />
            </div>
            <div>
              <label className="block text-xs text-zinc-400 mb-1">SMTP Username *</label>
              <input
                required
                autoComplete="off"
                value={smtpForm.smtp_username}
                onChange={(e) => setSmtpForm({ ...smtpForm, smtp_username: e.target.value })}
                className="h-9 w-full rounded-lg border border-white/10 bg-zinc-950 px-3 font-mono text-xs text-zinc-100 outline-none"
              />
            </div>
            <div>
              <label className="block text-xs text-zinc-400 mb-1">SMTP Password / Key *</label>
              <input
                required
                type="password"
                autoComplete="new-password"
                value={smtpForm.smtp_password}
                onChange={(e) => setSmtpForm({ ...smtpForm, smtp_password: e.target.value })}
                className="h-9 w-full rounded-lg border border-white/10 bg-zinc-950 px-3 font-mono text-xs text-zinc-100 outline-none"
              />
            </div>
            <div>
              <label className="block text-xs text-zinc-400 mb-1">Daily Send Cap</label>
              <input
                type="number"
                value={smtpForm.daily_limit}
                onChange={(e) => setSmtpForm({ ...smtpForm, daily_limit: Number(e.target.value) })}
                className="h-9 w-full rounded-lg border border-white/10 bg-zinc-950 px-3 font-mono text-xs text-zinc-100 outline-none"
              />
            </div>
            <div>
              <label className="block text-xs text-zinc-400 mb-1">Delay Between Sends (sec)</label>
              <input
                type="number"
                value={smtpForm.delay_seconds}
                onChange={(e) => setSmtpForm({ ...smtpForm, delay_seconds: Number(e.target.value) })}
                className="h-9 w-full rounded-lg border border-white/10 bg-zinc-950 px-3 font-mono text-xs text-zinc-100 outline-none"
              />
            </div>
          </div>

          <div className="flex justify-end gap-2 pt-3">
            <button
              type="button"
              onClick={() => setSmtpOpen(false)}
              className="rounded-lg border border-white/10 px-4 py-2 text-xs text-zinc-300"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="rounded-lg bg-zinc-100 px-5 py-2 text-xs font-semibold text-zinc-950"
            >
              Save Sending Inbox
            </button>
          </div>
        </form>
      </SlideOver>
    </motion.div>
  );
}
