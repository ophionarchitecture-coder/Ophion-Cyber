"use client";
import { Suspense } from "react";
import { useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { api } from "@/lib/api";

function AssessmentDetailInner() {
  const sp = useSearchParams();
  const slug = sp.get('slug') || '';
  const router = useRouter();
  const [a, setA] = useState<any>(null);
  const [err, setErr] = useState<string|null>(null);
  const [busy, setBusy] = useState(false);
  async function load(){ try{ setA(await api<any>(`/api/v1/assessments/${slug}`)); } catch(e:any){ setErr(e?.detail||"Not found"); } }
  useEffect(()=>{ load(); },[slug]);
  async function start(){
    setBusy(true);
    try { const r = await api<any>(`/api/v1/assessments/${slug}/attempts`, {method:"POST"}); router.push(`/app/assessments/take?id=${r.attempt.id}`); }
    catch(e:any){ setErr(e?.detail||"Could not start attempt"); setBusy(false); }
  }
  if (err) return <div className="card p-6 text-danger">{err}</div>;
  if (!a) return <div className="text-muted">Loading assessment...</div>;
  return (
    <div className="space-y-6 max-w-4xl">
      <div><div className="pill mb-3">{a.specialization_name} · {a.difficulty}</div><h1 className="font-display text-4xl font-semibold">{a.title}</h1><p className="mt-3 text-muted leading-7">{a.description}</p></div>
      <div className="card p-6 grid gap-4 sm:grid-cols-4 text-sm">
        <div><div className="text-muted">Questions</div><div className="mt-1 font-display text-2xl">{a.question_count}</div></div>
        <div><div className="text-muted">Duration</div><div className="mt-1 font-display text-2xl">{a.duration_minutes} min</div></div>
        <div><div className="text-muted">Passing score</div><div className="mt-1 font-display text-2xl">{a.passing_score}%</div></div>
        <div><div className="text-muted">Max score</div><div className="mt-1 font-display text-2xl">{a.max_score}</div></div>
      </div>
      <div className="card p-6">
        <h2 className="font-display text-xl mb-3">Instructions</h2>
        <p className="text-sm text-muted leading-7">{a.instructions}</p>
        <div className="mt-5 flex gap-3">
          <button className="btn-primary" onClick={start} disabled={busy}>{a.active_attempt_id ? "Resume attempt" : "Start attempt"}</button>
        </div>
      </div>
      <div className="card p-6">
        <h2 className="font-display text-xl mb-4">Your attempts</h2>
        <div className="space-y-2">
          {(a.attempts||[]).length===0 && <div className="text-sm text-muted">No attempts yet.</div>}
          {(a.attempts||[]).map((at:any)=>(
            <div key={at.id} className="flex items-center justify-between border border-line rounded-md px-4 py-3 text-sm">
              <div><div className="font-medium">{at.status}</div><div className="text-muted text-xs mt-1">{at.started_at}</div></div>
              <div className="text-right">
                <div>{at.status==="submitted" ? `${at.percent}% ${at.passed ? "Passed":"Not passed"}` : "In progress"}</div>
                {at.status==="in_progress" ? <button className="text-accent underline mt-1" onClick={()=>router.push(`/app/assessments/take?id=${at.id}`)}>Resume</button> : <button className="text-accent underline mt-1" onClick={()=>router.push(`/app/results/detail?id=${at.id}`)}>View result</button>}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}


export default function AssessmentDetail() {
  return <Suspense fallback={<div className="p-6 text-muted">Loading...</div>}><AssessmentDetailInner /></Suspense>;
}
