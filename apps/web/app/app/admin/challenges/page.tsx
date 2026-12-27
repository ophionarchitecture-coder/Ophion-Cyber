"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function AdminChallenges() {
  const [data, setData] = useState<any>(null);
  const [err, setErr] = useState<string|null>(null);
  useEffect(()=>{ api<any>("/api/v1/admin/challenges").then(setData).catch(e=>setErr(e?.detail||"Access required")); },[]);
  if (err) return <div className="card p-6 text-danger">{err}</div>;
  if (!data) return <div className="text-muted">Loading...</div>;
  return <div className="space-y-6"><div><div className="pill mb-3">Administration</div><h1 className="font-display text-4xl font-semibold">Challenges</h1></div><div className="card p-6 space-y-2">{(data.items||[]).map((c:any)=>(<div key={c.id} className="flex justify-between border-b border-line pb-2 text-sm"><div><div className="font-medium">{c.title}</div><div className="text-muted text-xs">{c.specialization_name} · {c.difficulty}</div></div><span className="pill">{c.status}</span></div>))}</div></div>;
}
