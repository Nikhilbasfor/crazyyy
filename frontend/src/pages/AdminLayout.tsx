import { useEffect, useState } from "react";
import { Link, Outlet, useLocation, useNavigate } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import {
  LayoutGrid,
  Users,
  Mail,
  PhoneCall,
  Settings,
  LogOut,
  ExternalLink,
  Menu,
  X,
  ChevronDown,
} from "lucide-react";
import { toast } from "sonner";
import { api } from "../lib/api";
import { cn } from "../lib/utils";
import type { Client } from "../types";
import { BrandMark } from "../components/BrandMark";

export interface AdminOutletContext {
  clients: Client[];
  selectedClientId: number | null;
  setSelectedClientId: (id: number | null) => void;
  refreshClients: () => Promise<void>;
}

const NAV_ITEMS = [
  { path: "/admin", label: "Overview", icon: LayoutGrid, exact: true },
  { path: "/admin/clients", label: "Clients", icon: Users },
  { path: "/admin/outbound", label: "Outbound Engine", icon: Mail },
  { path: "/admin/voice", label: "Voice Receptionist", icon: PhoneCall },
  { path: "/admin/settings", label: "System & Health", icon: Settings },
];

export function AdminLayout() {
  const navigate = useNavigate();
  const location = useLocation();
  const [checking, setChecking] = useState(true);
  const [clients, setClients] = useState<Client[]>([]);
  const [selectedClientId, setSelectedClientId] = useState<number | null>(null);
  const [mobileOpen, setMobileOpen] = useState(false);

  const refreshClients = async () => {
    try {
      const res = await api.listClients();
      setClients(res.clients);
    } catch {
      // handled via auth check
    }
  };

  useEffect(() => {
    (async () => {
      try {
        const me = await api.me();
        if (!me.authenticated) {
          navigate("/login", { replace: true });
          return;
        }
        await refreshClients();
      } catch {
        navigate("/login", { replace: true });
      } finally {
        setChecking(false);
      }
    })();
  }, [navigate]);

  const handleLogout = async () => {
    await api.logout();
    toast.success("Signed out");
    navigate("/login", { replace: true });
  };

  if (checking) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#09090B]">
        <div className="flex items-center gap-3 text-xs font-mono text-zinc-400">
          <span className="h-2 w-2 animate-ping rounded-full bg-emerald-400" />
          Loading workspace...
        </div>
      </div>
    );
  }

  const activeClient = clients.find((c) => c.id === selectedClientId) || null;

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between bg-[#0C0C0E] px-3 py-4">
      <div>
        {/* Brand Header */}
        <div className="flex items-center justify-between px-2.5 pb-4">
          <Link to="/admin" className="flex items-center gap-2.5">
            <BrandMark />
            <div>
              <div className="text-sm font-semibold tracking-tight text-zinc-100 leading-none">
                Relay
              </div>
              <div className="mt-1 font-mono text-[10px] text-zinc-500">AGENCY CONSOLE</div>
            </div>
          </Link>
          <button
            onClick={() => setMobileOpen(false)}
            className="rounded-md p-1 text-zinc-400 hover:text-zinc-100 lg:hidden"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Workspace / Client Switcher */}
        <div className="mb-5 px-1">
          <label className="block px-1.5 pb-1.5 font-mono text-[10px] uppercase tracking-wider text-zinc-500">
            Client Scope
          </label>
          <div className="relative">
            <select
              value={selectedClientId ?? ""}
              onChange={(e) => setSelectedClientId(e.target.value ? Number(e.target.value) : null)}
              style={{ appearance: "none", WebkitAppearance: "none", MozAppearance: "none" }}
              className="h-9 w-full rounded-lg border border-white/[0.09] bg-[#141417] pl-3 pr-8 text-xs font-medium text-zinc-100 outline-none transition hover:border-white/20 focus:border-white/30"
            >
              <option value="">All Client Workspaces ({clients.length})</option>
              {clients.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
            <ChevronDown className="pointer-events-none absolute right-2.5 top-2.5 h-4 w-4 text-zinc-500" />
          </div>
          {activeClient && (
            <Link
              to={`/portal/${activeClient.slug}`}
              target="_blank"
              className="mt-2 flex items-center justify-between rounded-md border border-emerald-500/20 bg-emerald-500/[0.06] px-2.5 py-1.5 text-[11px] text-emerald-300 transition hover:bg-emerald-500/15"
            >
              <span className="truncate">Open Client Portal</span>
              <ExternalLink className="h-3 w-3 shrink-0" />
            </Link>
          )}
        </div>

        {/* Navigation Links */}
        <nav className="space-y-1">
          {NAV_ITEMS.map((item) => {
            const isActive = item.exact
              ? location.pathname === item.path
              : location.pathname.startsWith(item.path);
            const Icon = item.icon;
            return (
              <Link
                key={item.path}
                to={item.path}
                onClick={() => setMobileOpen(false)}
                className={cn(
                  "relative flex items-center gap-2.5 rounded-lg px-3 py-2 text-[13px] font-medium transition-colors",
                  isActive ? "text-zinc-100" : "text-zinc-400 hover:text-zinc-200"
                )}
              >
                {isActive && (
                  <motion.span
                    layoutId="adminSidebarPill"
                    transition={{ type: "spring", stiffness: 380, damping: 32 }}
                    className="absolute inset-0 rounded-lg border border-white/[0.09] bg-[#17171B]"
                  />
                )}
                <Icon className={cn("relative z-10 h-4 w-4", isActive ? "text-emerald-400" : "text-zinc-500")} />
                <span className="relative z-10">{item.label}</span>
              </Link>
            );
          })}
        </nav>
      </div>

      {/* Bottom Links */}
      <div className="space-y-1 border-t border-white/[0.07] pt-3">
        <Link
          to="/"
          className="flex items-center justify-between rounded-lg px-3 py-2 text-xs text-zinc-400 transition hover:bg-white/[0.04] hover:text-zinc-200"
        >
          <span>Public Showcase</span>
          <ExternalLink className="h-3.5 w-3.5" />
        </Link>
        <button
          onClick={handleLogout}
          className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-xs text-zinc-400 transition hover:bg-rose-500/10 hover:text-rose-300"
        >
          <LogOut className="h-3.5 w-3.5" />
          Sign Out
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[#09090B] text-zinc-100">
      {/* Desktop Sidebar */}
      <aside className="hidden w-60 shrink-0 border-r border-white/[0.07] lg:block sticky top-0 h-screen">
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      <AnimatePresence>
        {mobileOpen && (
          <div className="fixed inset-0 z-50 flex lg:hidden">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setMobileOpen(false)}
              className="fixed inset-0 bg-black/70"
            />
            <motion.aside
              initial={{ x: "-100%" }}
              animate={{ x: 0 }}
              exit={{ x: "-100%" }}
              transition={{ type: "spring", stiffness: 360, damping: 34 }}
              className="relative z-10 h-full w-64 border-r border-white/10"
            >
              {sidebarContent}
            </motion.aside>
          </div>
        )}
      </AnimatePresence>

      {/* Main Content Area */}
      <div className="flex flex-1 flex-col min-w-0">
        {/* Mobile Header */}
        <header className="flex h-14 items-center justify-between border-b border-white/[0.07] bg-[#0C0C0E] px-4 lg:hidden">
          <button
            onClick={() => setMobileOpen(true)}
            className="rounded-lg border border-white/10 p-1.5 text-zinc-300"
          >
            <Menu className="h-4 w-4" />
          </button>
          <div className="flex items-center gap-2">
            <BrandMark className="h-5 w-5" />
            <span className="text-sm font-semibold">Relay</span>
          </div>
          <Link to="/" className="text-xs text-zinc-400">
            Site
          </Link>
        </header>

        <main className="flex-1 px-5 py-6 sm:px-8 sm:py-8 max-w-[1440px] w-full mx-auto">
          <Outlet
            context={
              {
                clients,
                selectedClientId,
                setSelectedClientId,
                refreshClients,
              } satisfies AdminOutletContext
            }
          />
        </main>
      </div>
    </div>
  );
}
