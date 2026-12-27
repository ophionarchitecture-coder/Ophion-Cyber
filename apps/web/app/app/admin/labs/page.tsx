"use client";
import { useEffect, useState } from "react";
import { api, fmtDate } from "@/lib/api";

export default function AdminLabs() {
  const [data, setData] = useState<any>(null);
  const [err, setErr] = useState<string|null>(null);
  useEffect(()=>{ api<any>("/api/v1/admin/training/instances").then(setData).catch(e=>setErr(e?.detail||"Admin access required.")); },[]);
  if (err) return <div className="card p-6 text-danger">{err}</div>;
  if (!data) return <div className="text-muted">Loading lab lifecycle...</div>;
  return (
    <div className="space-y-6">
      <div><div className="pill mb-3">Administration</div><h1 className="font-display text-4xl font-semibold">Lab lifecycle</h1><p className="mt-2 text-muted">Real instance records. No fake running labs. Vulnerable targets are never exposed on the public app network.</p></div>
      <div className="card p-6"><h2 className="font-display text-xl mb-4">Instance records</h2>
        <div className="space-y-2">{(data.items||[]).length===0 && <div className="text-sm text-muted">No lab instance records.</div>}
          {(data.items||[]).map((i:any)=>(<div key={i.id} className="border border-line rounded-lg p-4 text-sm"><div className="flex items-center justify-between gap-3"><div className="font-medium">{i.app_name}</div><span className="pill">{i.status}</span></div><div className="text-muted mt-2">{i.user_name} ({i.user_email}) · runner: {i.runner} · cleanup: {i.cleanup_status}</div><div className="text-muted mt-1">Requested: {fmtDate(i.requested_at)} {i.started_at ? `· Started: ${fmtDate(i.started_at)}`:""} {i.stopped_at ? `· Stopped: ${fmtDate(i.stopped_at)}`:""}</div><div className="text-muted mt-1">{i.status_reason}</div></div>))}
        </div>
      </div>
    </div>
  );
}
