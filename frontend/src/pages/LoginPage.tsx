import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { ArrowLeft, Lock } from "lucide-react";
import { toast } from "sonner";
import { api } from "../lib/api";
import { BrandMark } from "../components/BrandMark";

export function LoginPage() {
  const navigate = useNavigate();
  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      await api.login(username, password);
      toast.success("Welcome back to Relay Command Center");
      navigate("/admin", { replace: true });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="relative flex min-h-screen flex-col items-center justify-center bg-[#09090B] bg-architectural-grid px-4">
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_center,rgba(16,185,129,0.06),transparent_55%)]" />

      <Link
        to="/"
        className="absolute left-6 top-6 inline-flex items-center gap-1.5 text-xs text-zinc-400 transition hover:text-zinc-100"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        Back to showcase
      </Link>

      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.45, ease: [0.16, 1, 0.3, 1] }}
        className="relative w-full max-w-sm rounded-2xl border border-white/[0.09] bg-[#101013] p-7 shadow-2xl"
      >
        <div className="flex items-center gap-2.5">
          <BrandMark />
          <div>
            <h1 className="text-sm font-semibold tracking-tight text-zinc-100">Relay Admin Console</h1>
            <p className="text-[11px] text-zinc-500">Agency master command center</p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label className="block text-xs font-medium text-zinc-400 mb-1.5">Username</label>
            <input
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
              autoComplete="username"
              className="h-10 w-full rounded-lg border border-white/[0.1] bg-[#09090B] px-3 text-sm text-zinc-100 outline-none transition focus:border-white/30"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-zinc-400 mb-1.5">Password</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              autoComplete="current-password"
              placeholder="Enter admin password"
              className="h-10 w-full rounded-lg border border-white/[0.1] bg-[#09090B] px-3 text-sm text-zinc-100 outline-none transition focus:border-white/30"
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            className="flex h-10 w-full items-center justify-center gap-2 rounded-lg bg-zinc-100 text-sm font-semibold text-zinc-950 transition hover:bg-white disabled:opacity-50"
          >
            <Lock className="h-3.5 w-3.5" />
            {loading ? "Signing in..." : "Sign in to Workspace"}
          </button>
        </form>
      </motion.div>
    </div>
  );
}
