"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import Link from "next/link";

export default function AdminOverview() {
  const [data, setData] = useState<any>(null);
  const [err, setErr] = useState<string|null>(null);
  useEffect(()=>{ api<any>("/api/v1/admin/overview").then(setData).catch(e=>setErr(e?.detail||"Admin access required.")); },[]);
  if (err) return <div className="card p-6 text-danger">{err}</div>;
  if (!data) return <div className="text-muted">Loading admin overview...</div>;
  return (
    <div className="space-y-6">
      <div><div className="pill mb-3">Administration</div><h1 className="font-display text-4xl font-semibold">Platform control.</h1></div>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="card p-5"><div className="text-sm text-muted">Users</div><div className="font-display text-3xl mt-2">{data.users?.total ?? 0}</div><div className="text-xs text-muted mt-1">{data.users?.active ?? 0} active · {data.users?.suspended ?? 0} suspended</div></div>
        <div className="card p-5"><div className="text-sm text-muted">Teams</div><div className="font-display text-3xl mt-2">{data.teams ?? 0}</div><div className="text-xs text-muted mt-1">{data.invitations_pending ?? 0} pending invites</div></div>
        <div className="card p-5"><div className="text-sm text-muted">Published content</div><div className="font-display text-3xl mt-2">{(data.challenges?.published ?? 0) + (data.assessments?.published ?? 0)}</div><div className="text-xs text-muted mt-1">{data.challenges?.published ?? 0} challenges · {data.assessments?.published ?? 0} assessments</div></div>
        <div className="card p-5"><div className="text-sm text-muted">Audit chain</div><div className="font-display text-3xl mt-2">{data.audit?.events ?? 0}</div><div className={`text-xs mt-1 ${data.audit?.chain_valid ? "text-accent":"text-danger"}`}>{data.audit?.chain_valid ? "Chain valid" : "Chain broken"}</div></div>
      </div>
      <div className="grid gap-4 md:grid-cols-3">
        <Link href="/app/admin/users" className="card-hover p-6 block"><div className="font-display text-xl">Users & roles</div><p className="text-sm text-muted mt-2">Manage accounts, roles, invitations, and sessions.</p></Link>
        <Link href="/app/admin/training" className="card-hover p-6 block"><div className="font-display text-xl">Training registry</div><p className="text-sm text-muted mt-2">Upstream vulnerable apps, source integrity, and launch gating.</p></Link>
        <Link href="/app/admin/audit" className="card-hover p-6 block"><div className="font-display text-xl">Audit log</div><p className="text-sm text-muted mt-2">Tamper-evident record of sensitive actions.</p></Link>
      </div>
      <div className="card p-6"><h2 className="font-display text-xl mb-4">Recent activity</h2><div className="space-y-2">{(data.recent_activity||[]).map((a:any)=>(<div key={a.id} className="flex items-center justify-between border-b border-line pb-2 text-sm gap-4"><div><span className="text-text">{a.event_type}</span> <span className="text-muted">· {a.actor_email || "system"} · {a.target_type}</span></div><span className="text-muted text-xs">{a.created_at}</span></div>))}</div></div>
    </div>
  );
}
