"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";

export default function CareersPage() {
  const [data, setData] = useState<any>(null);
  useEffect(()=>{ api<any>("/api/v1/career-paths").then(setData).catch(()=>setData({items:[]})); },[]);
  if (!data) return <div className="text-muted">Loading career paths...</div>;
  return (
    <div className="space-y-6">
      <div><div className="pill mb-3">Career paths</div><h1 className="font-display text-4xl font-semibold">Choose a direction. Build proof.</h1></div>
      <div className="grid gap-4 md:grid-cols-2">{(data.items||[]).map((p:any)=>(<Link key={p.id} href={`/app/careers/detail?slug=${p.slug}`} className="card-hover p-6 block"><div className="flex items-center justify-between gap-3"><div className="font-display text-xl">{p.title}</div><span className="pill">{p.level}</span></div><p className="mt-2 text-sm text-muted leading-7">{p.summary}</p><div className="mt-4 flex gap-2 flex-wrap text-xs"><span className="pill">{p.specialization?.name}</span><span className="pill">{p.stage_count} stages</span><span className="pill">{p.challenge_count} challenges</span></div>{p.enrollment?.enrolled && <div className="mt-3 text-sm text-accent">Enrolled · {p.progress?.percent || 0}%</div>}</Link>))}</div>
    </div>
  );
}
