"use client";
import { Suspense } from "react";
import { useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { api } from "@/lib/api";
import Link from "next/link";

function CareerDetailInner() {
  const sp = useSearchParams();
  const slug = sp.get('slug') || '';
  const [p, setP] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  async function load(){ setP(await api<any>(`/api/v1/career-paths/${slug}`)); }
  useEffect(()=>{ load().catch(()=>{}); },[slug]);
  async function toggle(){ setBusy(true); try { if (p.enrollment?.enrolled) await api(`/api/v1/career-paths/${slug}/enroll`, {method:"DELETE"}); else await api(`/api/v1/career-paths/${slug}/enroll`, {method:"POST"}); await load(); } finally { setBusy(false); } }
  if (!p) return <div className="text-muted">Loading career path...</div>;
  return (
    <div className="space-y-6 max-w-5xl">
      <div className="flex items-start justify-between gap-4"><div><div className="pill mb-3">{p.specialization?.name} · {p.level}</div><h1 className="font-display text-4xl font-semibold">{p.title}</h1><p className="mt-3 text-muted leading-7">{p.description || p.summary}</p></div><button className={p.enrollment?.enrolled?"btn":"btn-primary"} onClick={toggle} disabled={busy}>{p.enrollment?.enrolled?"Unenroll":"Enroll"}</button></div>
      <div className="card p-6"><h2 className="font-display text-xl mb-4">Progress</h2><div className="grid gap-4 sm:grid-cols-3 text-sm"><div><div className="text-muted">Assessments passed</div><div className="mt-1 font-display text-2xl">{p.progress?.assessments_passed}/{p.progress?.assessments_total}</div></div><div><div className="text-muted">Evidence submitted</div><div className="mt-1 font-display text-2xl">{p.progress?.challenges_with_submitted_evidence}/{p.progress?.challenges_total}</div></div><div><div className="text-muted">Overall</div><div className="mt-1 font-display text-2xl text-accent">{p.progress?.percent}%</div></div></div><p className="mt-4 text-xs text-muted">{p.progress?.derivation}</p></div>
      <div className="card p-6"><h2 className="font-display text-xl mb-4">Stages</h2><div className="space-y-3">{(p.stages||[]).map((s:any,i:number)=>(<div key={i} className="border border-line rounded-lg p-4"><div className="font-medium">{i+1}. {s.title}</div><p className="text-sm text-muted mt-1 leading-7">{s.description}</p></div>))}</div></div>
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="card p-6"><h2 className="font-display text-xl mb-4">Challenges</h2><div className="space-y-2">{(p.challenges||[]).map((c:any)=>(<Link key={c.id} href={`/app/challenges/detail?slug=${c.slug}`} className="block border border-line rounded-md px-4 py-3 hover:border-accent/30 text-sm"><div className="font-medium">{c.title}</div><div className="text-muted text-xs mt-1">{c.difficulty} · {c.estimated_minutes} min</div></Link>))}</div></div>
        <div className="card p-6"><h2 className="font-display text-xl mb-4">Assessments</h2><div className="space-y-2">{(p.assessments||[]).map((a:any)=>(<Link key={a.id} href={`/app/assessments/detail?slug=${a.slug}`} className="block border border-line rounded-md px-4 py-3 hover:border-accent/30 text-sm"><div className="font-medium">{a.title}</div><div className="text-muted text-xs mt-1">{a.difficulty} · {a.question_count} questions {a.latest_result ? `· ${a.latest_result.percent}%` : ""}</div></Link>))}</div></div>
      </div>
    </div>
  );
}


export default function CareerDetail() {
  return <Suspense fallback={<div className="p-6 text-muted">Loading...</div>}><CareerDetailInner /></Suspense>;
}
