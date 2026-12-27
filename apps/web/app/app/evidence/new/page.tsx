"use client";
import { useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { api } from "@/lib/api";

export default function NewEvidence() {
  const sp = useSearchParams();
  const router = useRouter();
  const [title, setTitle] = useState("");
  const [summary, setSummary] = useState("");
  const [challengeId, setChallengeId] = useState(sp.get("challenge") || "");
  const [challenges, setChallenges] = useState<any[]>([]);
  const [err, setErr] = useState<string|null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(()=>{ api<any>("/api/v1/challenges").then(d=>setChallenges(d.items||[])).catch(()=>{}); },[]);
  async function submit(e:React.FormEvent) {
    e.preventDefault(); setBusy(true); setErr(null);
    try { const r = await api<any>("/api/v1/evidence", {method:"POST", body: JSON.stringify({title, summary, challenge_id: challengeId || null})}); router.push(`/app/evidence/detail?id=${r.id}`); }
    catch(e:any){ setErr(e?.detail || "Could not create evidence."); setBusy(false); }
  }
  return (
    <div className="max-w-3xl space-y-6">
      <div><div className="pill mb-3">Evidence</div><h1 className="font-display text-4xl font-semibold">New evidence submission</h1></div>
      {err && <div className="rounded-md border border-danger/30 bg-danger/5 px-4 py-3 text-sm text-danger">{err}</div>}
      <form onSubmit={submit} className="card p-6 space-y-4">
        <div><label className="label">Title</label><input className="input" value={title} onChange={e=>setTitle(e.target.value)} required minLength={4} /></div>
        <div><label className="label">Challenge (optional)</label><select className="input" value={challengeId} onChange={e=>setChallengeId(e.target.value)}><option value="">General evidence</option>{challenges.map(c=><option key={c.id} value={c.id}>{c.title}</option>)}</select></div>
        <div><label className="label">Narrative / summary</label><textarea className="input min-h-[180px]" value={summary} onChange={e=>setSummary(e.target.value)} required minLength={20} placeholder="Describe what you did, what you found, impact, and remediation..." /></div>
        <button className="btn-primary" disabled={busy}>{busy?"Creating...":"Create draft"}</button>
      </form>
    </div>
  );
}
