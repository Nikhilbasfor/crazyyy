import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatMoney(amount: number, currency = "USD") {
  try {
    return new Intl.NumberFormat(currency === "INR" ? "en-IN" : "en-US", {
      style: "currency",
      currency,
      maximumFractionDigits: 0,
    }).format(amount);
  } catch {
    return `$${Math.round(amount).toLocaleString()}`;
  }
}

export function formatRelativeTime(iso: string | null | undefined) {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";
  const diffSec = Math.floor((Date.now() - date.getTime()) / 1000);
  if (diffSec < 60) return "just now";
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`;
  if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}h ago`;
  if (diffSec < 604800) return `${Math.floor(diffSec / 86400)}d ago`;
  return date.toLocaleDateString("en-US", { month: "short", day: "numeric" });
}

export function statusPillClasses(status: string): string {
  switch (status) {
    case "booked":
    case "replied":
    case "active":
      return "bg-emerald-500/10 text-emerald-400 border-emerald-500/20";
    case "qualified":
    case "sent":
      return "bg-zinc-100/10 text-zinc-100 border-zinc-100/20";
    case "drafted":
    case "queued":
    case "in_progress":
    case "onboarding":
      return "bg-amber-500/10 text-amber-400 border-amber-500/20";
    case "failed":
    case "bounced":
    case "error":
    case "emergency":
      return "bg-rose-500/10 text-rose-400 border-rose-500/20";
    default:
      return "bg-zinc-800/80 text-zinc-400 border-white/10";
  }
}

export function getSpeechRecognition(): (new () => any) | null {
  if (typeof window === "undefined") return null;
  const w = window as unknown as Record<string, any>;
  return w.SpeechRecognition || w.webkitSpeechRecognition || null;
}
