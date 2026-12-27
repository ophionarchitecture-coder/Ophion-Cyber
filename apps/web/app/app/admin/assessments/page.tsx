"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function AdminAssessments() {
  const [data, setData] = useState<any>(null);
  const [err, setErr] = useState<string|null>(null);
  useEffect(()=>{ api<any>("/api/v1/admin/assessments").then(setData).catch(e=>setErr(e?.detail||"Access required")); },[]);
  if (err) return <div className="card p-6 text-danger">{err}</div>;
  if (!data) return <div className="text-muted">Loading...</div>;
  return <div className="space-y-6"><div><div className="pill mb-3">Administration</div><h1 className="font-display text-4xl font-semibold">Assessments</h1></div><div className="card p-6 space-y-2">{(data.items||[]).map((a:any)=>(<div key={a.id} className="flex justify-between border-b border-line pb-2 text-sm"><div><div className="font-medium">{a.title}</div><div className="text-muted text-xs">{a.specialization_name} · {a.question_count} questions · pass {a.passing_score}%</div></div><span className="pill">{a.status}</span></div>))}</div></div>;
}
