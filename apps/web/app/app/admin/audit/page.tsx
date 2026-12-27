"use client";
import { useEffect, useState } from "react";
import { api, fmtDate } from "@/lib/api";

export default function AdminAudit() {
  const [data, setData] = useState<any>(null);
  const [err, setErr] = useState<string|null>(null);
  const [verify, setVerify] = useState<any>(null);
  async function load() { try { setData(await api<any>("/api/v1/admin/audit?limit=100")); } catch(e:any){ setErr(e?.detail||"Admin access required."); } }
  useEffect(()=>{ load(); },[]);
  async function doVerify(){ setVerify(await api<any>("/api/v1/admin/audit/verify")); }
  if (err) return <div className="card p-6 text-danger">{err}</div>;
  if (!data) return <div className="text-muted">Loading audit log...</div>;
  return (
    <div className="space-y-6">
      <div className="flex items-end justify-between gap-4"><div><div className="pill mb-3">Administration</div><h1 className="font-display text-4xl font-semibold">Audit log</h1></div><button className="btn" onClick={doVerify}>Verify chain</button></div>
      {verify && <div className={`card p-4 text-sm ${verify.valid ? "text-accent":"text-danger"}`}>Chain valid: {String(verify.valid)} · events: {verify.events} · head: <span className="font-mono text-xs">{verify.head_hash?.slice(0,24)}...</span> {verify.first_broken_id ? `· first broken: ${verify.first_broken_id}` : ""}</div>}
      <div className="card p-6 overflow-auto"><table className="w-full text-sm"><thead className="text-muted text-left"><tr><th className="py-2 pr-4">Time</th><th className="py-2 pr-4">Event</th><th className="py-2 pr-4">Actor</th><th className="py-2 pr-4">Target</th><th className="py-2">Outcome</th></tr></thead><tbody>{(data.items||[]).map((e:any)=>(<tr key={e.id} className="border-t border-line align-top"><td className="py-3 pr-4 text-muted whitespace-nowrap">{fmtDate(e.created_at)}</td><td className="py-3 pr-4 font-mono text-xs">{e.event_type}</td><td className="py-3 pr-4 text-muted">{e.actor_email || "—"}</td><td className="py-3 pr-4 text-muted">{e.target_type} {e.target_id ? String(e.target_id).slice(0,12):""}</td><td className="py-3">{e.outcome}</td></tr>))}</tbody></table></div>
    </div>
  );
}
