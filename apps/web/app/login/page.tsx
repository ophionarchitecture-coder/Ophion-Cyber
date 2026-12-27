"use client";
import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Shield } from "lucide-react";
import { api } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true); setError(null);
    try {
      await api("/api/v1/auth/login", { method: "POST", body: JSON.stringify({ email, password }) });
      router.push("/app");
      router.refresh();
    } catch (err: any) {
      setError(err?.detail || err?.title || "Sign-in failed.");
    } finally { setLoading(false); }
  }

  return (
    <div className="min-h-screen bg-bg grid-bg flex items-center justify-center px-6">
      <div className="w-full max-w-md">
        <Link href="/" className="flex items-center gap-3 mb-8 justify-center">
          <div className="flex h-10 w-10 items-center justify-center rounded-md border border-accent/40 bg-accent/10 text-accent"><Shield size={18} /></div>
          <span className="font-display text-xl tracking-[0.18em]">OPHION</span>
        </Link>
        <div className="card p-8 shadow-glow">
          <div className="pill mb-4">Secure sign in</div>
          <h1 className="font-display text-3xl font-semibold">Welcome back.</h1>
          <p className="mt-2 text-sm text-muted">Sign in to your OPHION workspace. Accounts are created by team invitation.</p>
          {error && <div className="mt-5 rounded-md border border-danger/30 bg-danger/5 px-4 py-3 text-sm text-danger">{error}</div>}
          <form onSubmit={onSubmit} className="mt-6 space-y-4">
            <div><label className="label">Email</label><input className="input" type="email" value={email} onChange={e=>setEmail(e.target.value)} required autoComplete="email" /></div>
            <div><label className="label">Password</label><input className="input" type="password" value={password} onChange={e=>setPassword(e.target.value)} required autoComplete="current-password" /></div>
            <button className="btn-primary w-full justify-center" disabled={loading}>{loading ? "Signing in..." : "Sign in"}</button>
          </form>
          <p className="mt-6 text-xs text-muted leading-6">Internal alpha access is invite-only. If you have an invitation link, open it to create your account.</p>
        </div>
        <p className="mt-6 text-center text-xs text-muted">Protected by server-side sessions, CSRF protection, and role-based access control.</p>
      </div>
    </div>
  );
}
