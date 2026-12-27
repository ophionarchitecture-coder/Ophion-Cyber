"use client";
import { Suspense } from "react";
import { useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { api } from "@/lib/api";
import Link from "next/link";

function ResultDetailInner() {
  const sp = useSearchParams();
  const id = sp.get('id') || '';
  const [detail, setDetail] = useState<any>(null);
  useEffect(()=>{ api<any>(`/api/v1/assessment-attempts/${id}`).then(setDetail).catch(()=>{}); },[id]);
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
          {!q.correct && <div className="text-sm text-accent mb-2">Correct answer: {q.options?.[q.correct_index]}</div>}
          <div className="text-sm text-muted leading-7 border-t border-line pt-3 mt-3">{q.explanation}</div>
        </div>
      ))}</div>
      <Link href="/app/results" className="btn">Back to results</Link>
    </div>
  );
}


export default function ResultDetail() {
  return <Suspense fallback={<div className="p-6 text-muted">Loading...</div>}><ResultDetailInner /></Suspense>;
}
