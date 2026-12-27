"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function TeamPage() {
  const [data, setData] = useState<any>(null);
  useEffect(()=>{ api<any>("/api/v1/team").then(setData).catch(()=>setData({teams:[]})); },[]);
  if (!data) return <div className="text-muted">Loading team...</div>;
  return (
    <div className="space-y-6">
      <div><div className="pill mb-3">Team</div><h1 className="font-display text-4xl font-semibold">Your team workspace.</h1><p className="mt-2 text-muted">{data.note}</p></div>
      {(data.teams||[]).map((t:any)=>(<div key={t.id} className="card p-6"><h2 className="font-display text-xl">{t.name}</h2><p className="text-sm text-muted mt-1">{t.description}</p><div className="mt-4 space-y-2">{(t.members||[]).map((m:any)=>(<div key={m.id} className="flex items-center justify-between border border-line rounded-md px-4 py-3 text-sm"><div><div className="font-medium">{m.full_name} {m.is_self && <span className="text-muted">(you)</span>}</div><div className="text-muted text-xs mt-1">{m.platform_role} · {m.specialization_name || "No specialization"} {m.profile_shared_with_team ? "· profile shared" : "· private profile"}</div></div><span className="pill">{m.team_role}</span></div>))}</div></div>))}
      {(data.teams||[]).length===0 && <div className="card p-6 text-muted">No team membership found.</div>}
    </div>
  );
}
