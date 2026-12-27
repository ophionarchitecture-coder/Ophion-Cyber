"use client";
import { Suspense } from "react";
import { useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import Link from "next/link";
import { api } from "@/lib/api";

function ChallengeDetailInner() {
  const sp = useSearchParams();
  const slug = sp.get('slug') || '';
  const [c, setC] = useState<any>(null);
  const [err, setErr] = useState<string|null>(null);
  useEffect(()=>{ api<any>(`/api/v1/challenges/${slug}`).then(setC).catch(e=>setErr(e?.detail||"Not found")); },[slug]);
  if (err) return <div className="card p-6 text-danger">{err}</div>;
  if (!c) return <div className="text-muted">Loading challenge...</div>;
  return (
    <div className="space-y-6 max-w-4xl">
      <div><div className="pill mb-3">{c.specialization_name} · {c.difficulty}</div><h1 className="font-display text-4xl font-semibold">{c.title}</h1><p className="mt-3 text-muted leading-7">{c.summary}</p></div>
      <div className="card p-6"><h2 className="font-display text-xl mb-3">Description</h2><p className="text-muted leading-7 whitespace-pre-wrap">{c.description}</p></div>
      <div className="grid gap-6 md:grid-cols-2">
        <div className="card p-6"><h2 className="font-display text-xl mb-3">Objectives</h2><ul className="space-y-2">{(c.objectives||[]).map((o:string)=><li key={o} className="text-sm text-muted flex gap-3"><span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-accent shrink-0"/>{o}</li>)}</ul></div>
        <div className="card p-6"><h2 className="font-display text-xl mb-3">Evidence requirements</h2><ul className="space-y-2">{(c.evidence_requirements||[]).map((o:string)=><li key={o} className="text-sm text-muted flex gap-3"><span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-accent shrink-0"/>{o}</li>)}</ul></div>
      </div>
      <div className="card p-6"><h2 className="font-display text-xl mb-3">Practical lab</h2>
        <p className="text-sm text-muted leading-7">{c.practical_lab?.note || c.lab_requirement}</p>
        <div className="mt-4"><Link href="/app/labs" className="btn">Open practical labs</Link></div>
      </div>
      <div className="card p-6"><h2 className="font-display text-xl mb-3">Your evidence</h2>
        <p className="text-sm text-muted mb-4">Submit evidence for this challenge. Submissions are immutable after submit and are not auto-scored by opening a lab.</p>
        <Link href={`/app/evidence/new?challenge=${c.id}`} className="btn-primary">Submit evidence</Link>
        <div className="mt-4 space-y-2">{(c.my_evidence||[]).map((e:any)=><Link key={e.id} href={`/app/evidence/detail?id=${e.id}`} className="flex justify-between border border-line rounded-md px-4 py-3 text-sm hover:border-accent/30"><span>{e.title}</span><span className="text-muted">{e.status}</span></Link>)}</div>
      </div>
    </div>
  );
}


export default function ChallengeDetail() {
  return <Suspense fallback={<div className="p-6 text-muted">Loading...</div>}><ChallengeDetailInner /></Suspense>;
}
