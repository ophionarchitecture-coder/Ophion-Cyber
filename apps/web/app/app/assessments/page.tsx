"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";

export default function AssessmentsPage() {
  const [data, setData] = useState<any>(null);
  useEffect(()=>{ api<any>("/api/v1/assessments").then(setData).catch(()=>setData({items:[]})); },[]);
  if (!data) return <div className="text-muted">Loading assessments...</div>;
  return (
    <div className="space-y-6">
      <div><div className="pill mb-3">Assessments</div><h1 className="font-display text-4xl font-semibold">Prove what you know.</h1><p className="mt-2 text-muted">Server-graded assessments. Answers are never exposed before submission.</p></div>
      <div className="grid gap-4 md:grid-cols-2">
        {(data.items||[]).map((a:any)=>(
          <Link key={a.id} href={`/app/assessments/detail?slug=${a.slug}`} className="card-hover p-6 block">
            <div className="flex items-center justify-between gap-3"><div className="font-display text-xl">{a.title}</div><span className="pill">{a.difficulty}</span></div>
            <p className="mt-2 text-sm text-muted leading-7">{a.summary}</p>
            <div className="mt-4 flex flex-wrap gap-2 text-xs"><span className="pill">{a.specialization_name}</span><span className="pill">{a.question_count} questions</span><span className="pill">{a.duration_minutes} min</span></div>
            {a.my_attempts?.best_percent != null && <div className="mt-4 text-sm text-accent">Best: {a.my_attempts.best_percent}% {a.my_attempts.passed_ever ? "· Passed" : ""}</div>}
          </Link>
        ))}
      </div>
    </div>
  );
}
