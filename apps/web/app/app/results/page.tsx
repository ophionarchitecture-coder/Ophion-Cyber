"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";

export default function ResultsPage() {
  const [list, setList] = useState<any>(null);
  useEffect(()=>{ api<any>("/api/v1/me/results").then(setList).catch(()=>setList({items:[], summary:{}})); },[]);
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
        <div className="space-y-2">{(list.items||[]).length===0 && <div className="text-sm text-muted">No attempts yet.</div>}{(list.items||[]).map((r:any)=>(<Link key={r.id} href={`/app/results/detail?id=${r.id}`} className="flex items-center justify-between border border-line rounded-md px-4 py-3 hover:border-accent/30 text-sm"><div><div className="font-medium">{r.assessment_title}</div><div className="text-muted text-xs mt-1">{r.specialization_name} · {r.status}</div></div><div className={r.passed ? "text-accent":"text-warn"}>{r.status==="submitted" ? `${r.percent}%` : "In progress"}</div></Link>))}</div>
      </div>
      <div className="text-sm text-muted"><Link className="underline hover:text-accent" href="/app/profile">View full skills profile on your profile page.</Link></div>
    </div>
  );
}
