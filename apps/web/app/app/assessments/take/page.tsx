"use client";
import { Suspense } from "react";
import { useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { api } from "@/lib/api";

function AttemptPageInner() {
  const sp = useSearchParams();
  const id = sp.get('id') || '';
  const router = useRouter();
  const [attempt, setAttempt] = useState<any>(null);
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [err, setErr] = useState<string|null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(()=>{ (async()=>{ try{
    const a = await api<any>(`/api/v1/assessment-attempts/${id}`);
    if (a.status === "submitted") { router.replace(`/app/results/detail?id=${id}`); return; }
    setAttempt(a);
  } catch(e:any){ setErr(e?.detail||"Could not load attempt."); } })(); },[id, router]);

  async function submit() {
    setBusy(true); setErr(null);
    try { await api(`/api/v1/assessment-attempts/${id}/submit`, { method:"POST", body: JSON.stringify({ answers }) }); router.push(`/app/results/detail?id=${id}`); }
    catch(e:any){ setErr(e?.detail || (e?.errors?.[0]?.message) || "Submission failed. Answer every question."); setBusy(false); }
  }
  if (err && !attempt) return <div className="card p-6 text-danger">{err}</div>;
  if (!attempt) return <div className="text-muted">Loading attempt...</div>;
  const questions = attempt.questions || [];
  return (
    <div className="space-y-6 max-w-4xl">
      <div><div className="pill mb-3">Assessment attempt</div><h1 className="font-display text-4xl font-semibold">{attempt.assessment?.title}</h1><p className="mt-2 text-muted">{attempt.instructions}</p></div>
      {err && <div className="rounded-md border border-danger/30 bg-danger/5 px-4 py-3 text-sm text-danger">{err}</div>}
      {questions.map((q:any, idx:number) => (
        <div key={q.id} className="card p-6">
          <div className="text-sm text-muted mb-2">Question {idx+1} · {q.points} point{q.points===1?"":"s"}{q.skill_name ? ` · ${q.skill_name}` : ""}</div>
          <div className="font-medium leading-7 mb-4">{q.prompt}</div>
          <div className="space-y-2">
            {q.options.map((opt:string, oi:number) => (
              <label key={oi} className={`flex items-start gap-3 rounded-md border px-4 py-3 cursor-pointer ${answers[q.id]===oi ? "border-accent/50 bg-accent/5" : "border-line hover:border-line/100"}`}>
                <input type="radio" name={q.id} checked={answers[q.id]===oi} onChange={()=>setAnswers(a=>({...a,[q.id]:oi}))} className="mt-1" />
                <span className="text-sm leading-7">{opt}</span>
              </label>
            ))}
          </div>
        </div>
      ))}
      <div className="flex items-center gap-4">
        <button className="btn-primary" onClick={submit} disabled={busy}>{busy ? "Submitting..." : "Submit answers"}</button>
        <span className="text-sm text-muted">Submitted attempts are final and graded on the server.</span>
      </div>
    </div>
  );
}


export default function AttemptPage() {
  return <Suspense fallback={<div className="p-6 text-muted">Loading...</div>}><AttemptPageInner /></Suspense>;
}
