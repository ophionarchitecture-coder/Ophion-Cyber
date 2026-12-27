"use client";
import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import { Shield } from "lucide-react";
import { api } from "@/lib/api";

function InviteInner() {
  const params = useSearchParams();
  const router = useRouter();
  const token = params.get("token") || "";
  const [invite, setInvite] = useState<any>(null);
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => { (async () => {
    if (!token) { setError("Missing invitation token."); return; }
    try { setInvite(await api(`/api/v1/auth/invitation/${token}`)); }
    catch (e: any) { setError(e?.detail || "Invitation not found or expired."); }
  })(); }, [token]);

  async function submit(e: React.FormEvent) {
    e.preventDefault(); setLoading(true); setError(null);
    try {
      await api("/api/v1/auth/accept-invitation", { method: "POST", body: JSON.stringify({ token, full_name: name, password }) });
      router.push("/app");
    } catch (e: any) { setError(e?.detail || "Could not accept invitation."); }
    finally { setLoading(false); }
  }

  return (
    <div className="min-h-screen bg-bg grid-bg flex items-center justify-center px-6">
      <div className="w-full max-w-md">
        <Link href="/" className="flex items-center gap-3 mb-8 justify-center">
          <div className="flex h-10 w-10 items-center justify-center rounded-md border border-accent/40 bg-accent/10 text-accent"><Shield size={18} /></div>
          <span className="font-display text-xl tracking-[0.18em]">OPHION</span>
        </Link>
        <div className="card p-8 shadow-glow">
          <div className="pill mb-4">Team invitation</div>
          <h1 className="font-display text-3xl font-semibold">Accept your invitation</h1>
          {invite && <p className="mt-3 text-sm text-muted">Invited as <span className="text-text">{invite.email}</span> · role <span className="text-text">{invite.platform_role}</span> · team <span className="text-text">{invite.team_name}</span>.</p>}
          {error && <div className="mt-4 rounded-md border border-danger/30 bg-danger/5 px-4 py-3 text-sm text-danger">{error}</div>}
          {invite && !invite.is_valid && <div className="mt-4 text-sm text-warn">This invitation is not valid ({invite.status}).</div>}
          {invite?.is_valid && (
            <form onSubmit={submit} className="mt-6 space-y-4">
              <div><label className="label">Full name</label><input className="input" value={name} onChange={e => setName(e.target.value)} required /></div>
              <div><label className="label">Password</label><input className="input" type="password" value={password} onChange={e => setPassword(e.target.value)} required minLength={12} /><p className="mt-1 text-xs text-muted">Minimum 12 characters. Use a strong, unique password.</p></div>
              <button disabled={loading} className="btn-primary w-full justify-center">{loading ? "Creating account..." : "Create account"}</button>
            </form>
          )}
        </div>
        <p className="mt-4 text-center text-xs text-muted">Already have an account? <Link href="/login" className="text-accent hover:underline">Sign in</Link></p>
      </div>
    </div>
  );
}

export default function InvitePage() {
  return <Suspense fallback={<div className="min-h-screen bg-bg flex items-center justify-center text-muted">Loading...</div>}><InviteInner /></Suspense>;
}
