"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function IntelligencePage() {
  const [status, setStatus] = useState<any>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [message, setMessage] = useState("");
  const [reply, setReply] = useState<any>(null);
  const [err, setErr] = useState<string|null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(()=>{ api<any>("/api/v1/ai/status").then(setStatus).catch(()=>{}); api<any>("/api/v1/ai/history").then(d=>setHistory(d.items||[])).catch(()=>{}); },[]);
  async function send(e:React.FormEvent){ e.preventDefault(); if(!message.trim()) return; setBusy(true); setErr(null); setReply(null); try { const r = await api<any>("/api/v1/ai/chat", {method:"POST", body: JSON.stringify({message})}); setReply(r); setHistory(h=>[r,...h]); setMessage(""); } catch(er:any){ setErr(er?.detail || "AI unavailable."); } finally { setBusy(false); } }
  return (
    <div className="space-y-6 max-w-4xl">
      <div><div className="pill mb-3">OPHION Intelligence</div><h1 className="font-display text-4xl font-semibold">Advisory guidance. Honest boundaries.</h1><p className="mt-2 text-muted">This assistant is advisory only. It cannot access labs, shells, evidence, other users, or change scores.</p></div>
      <div className="card p-6">
        <div className="flex items-center justify-between gap-4 mb-4"><h2 className="font-display text-xl">Status</h2><span className={`pill ${status?.status==='configured'?'text-accent border-accent/30':'text-warn border-warn/30'}`}>{status?.status || "unknown"}</span></div>
        <p className="text-sm text-muted leading-7">{status?.detail}</p>
        <div className="mt-4 grid gap-2">{(status?.guardrails||[]).map((g:string)=><div key={g} className="text-sm text-muted flex gap-3"><span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-accent shrink-0"/>{g}</div>)}</div>
      </div>
      <div className="card p-6">
        <h2 className="font-display text-xl mb-4">Ask a question</h2>
        {err && <div className="mb-4 rounded-md border border-warn/30 bg-warn/5 px-4 py-3 text-sm text-warn">{err}</div>}
        {status?.status !== 'configured' && <div className="mb-4 rounded-md border border-line bg-bg/40 px-4 py-3 text-sm text-muted">AI provider is not configured. Set OPHION_AI_PROVIDER, OPHION_AI_API_KEY, OPHION_AI_BASE_URL, and OPHION_AI_MODEL on the server to enable real responses. No fake responses are shown.</div>}
        <form onSubmit={send} className="space-y-3">
          <textarea className="input min-h-[120px]" value={message} onChange={e=>setMessage(e.target.value)} placeholder="Ask about a security concept, methodology, or how to approach a challenge..." />
          <button className="btn-primary" disabled={busy || status?.status !== 'configured'}>{busy?"Sending...":"Send"}</button>
        </form>
        {reply && <div className="mt-6 border border-line rounded-lg p-4"><div className="text-xs text-muted mb-2">Response · {reply.model} · advisory only</div><div className="text-sm whitespace-pre-wrap leading-7">{reply.response}</div></div>}
      </div>
      <div className="card p-6"><h2 className="font-display text-xl mb-4">History</h2><div className="space-y-4">{history.length===0 && <div className="text-sm text-muted">No interactions yet.</div>}{history.map((h:any)=>(<div key={h.id} className="border border-line rounded-lg p-4"><div className="text-xs text-muted mb-2">{h.created_at}</div><div className="text-sm font-medium mb-2">{h.prompt}</div><div className="text-sm text-muted whitespace-pre-wrap leading-7">{h.response}</div></div>))}</div></div>
    </div>
  );
}
