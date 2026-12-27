"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { api } from "@/lib/api";

export default function ResultsPage() {
  const params = useParams<{id?:string}>();
  const id = params?.id;
  const [list, setList] = useState<any>(null);
  const [detail, setDetail] = useState<any>(null);
  useEffect(()=>{ if (id) api<any>(`/api/v1/assessment-attempts/${id}`).then(setDetail).catch(()=>{}); else api<any>("/api/v1/me/results").then(setList).catch(()=>setList({items:[]})); },[id]);
  if (id) {
    if (!detail) return <div className="text-muted">Loading result...</div>;
    return (
      <div className="space-y-6 max-w-4xl">
        <div><div className="pill mb-3">Assessment result</div><h1 className="font-display text-4xl font-semibold">{detail.assessment?.title}</h1>
          <p className={`mt-3 text-lg ${detail.passed ? "text-accent" : "text-warn"}`}>{detail.percent}% — {detail.passed ? "Passed" : "Not passed"} ({detail.score}/{detail.max_score})</p>
        </div>
        <div className="card p-6"><h2 className="font-display text-xl mb-4">Skill breakdown</h2>
          <div className="space-y-3">{(detail.skills||[]).map((s:any)=>(<div key={s.skill_id} className="flex justify-between border-b border-line pb-2 text-sm"><span>{s.skill_name}</span><span className="text-muted">{s.earned_points}/{s.max_points} pts · {s.correct_questions}/{s.question_count} correct</span></div>))}</div>
        </div>
        <div className="space-y-4">{(detail.questions||[]).map((q:any,i:number)=>(
          <div key={q.id} className="card p-6">
            <div className="text-sm text-muted mb-2">Question {i+1} · {q.correct ? <span className="text-accent">Correct</span> : <span className="text-danger">Incorrect</span>}</div>
            <div className="font-medium mb-3">{q.prompt}</div>
            <div className="text-sm text-muted mb-2">Your answer: {q.options?.[q.selected_index] ?? "—"}</div>
            {!q.correct && <div className="text-sm text-muted mb-2">Correct answer: {q.options?.[q.correct_index]}</div>}
            <div className="text-sm text-muted leading-7 border-t border-line pt-3 mt-3">{q.explanation}</div>
          </div>
        ))}</div>
        <Link href="/app/assessments" className="btn">Back to assessments</Link>
      </div>
    );
  }
  if (!list) return <div className="text-muted">Loading results...</div>;
  return (
    <div className="space-y-6">
      <div><div className="pill mb-3">Results & skills</div><h1 className="font-display text-4xl font-semibold">Your verified progress.</h1></div>
      <div className="card p-6"><div className="grid gap-4 sm:grid-cols-3 text-sm">
        <div><div className="text-muted">Submitted</div><div className="font-display text-2xl mt-1">{list.summary?.submitted ?? 0}</div></div>
        <div><div className="text-muted">Passed</div><div className="font-display text-2xl mt-1 text-accent">{list.summary?.passed ?? 0}</div></div>
        <div><div className="text-muted">In progress</div><div className="font-display text-2xl mt-1">{list.summary?.in_progress ?? 0}</div></div>
      </div></div>
      <div className="card p-6">
        <h2 className="font-display text-xl mb-4">Attempt history</h2>
        <div className="space-y-2">{(list.items||[]).map((r:any)=>(<Link key={r.id} href={`/app/results/${r.id}`} className="flex items-center justify-between border border-line rounded-md px-4 py-3 hover:border-accent/30 text-sm"><div><div className="font-medium">{r.assessment_title}</div><div className="text-muted text-xs mt-1">{r.specialization_name} · {r.status}</div></div><div className={r.passed ? "text-accent":"text-warn"}>{r.status==="submitted" ? `${r.percent}%` : "In progress"}</div></Link>))}</div>
      </div>
      <div className="text-sm text-muted"><Link className="underline hover:text-accent" href="/app/profile">View full skills profile on your profile page.</Link></div>
    </div>
  );
}
