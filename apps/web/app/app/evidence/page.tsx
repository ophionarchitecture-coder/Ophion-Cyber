"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api, statusTone } from "@/lib/api";

export default function EvidencePage() {
  const [data, setData] = useState<any>(null);
  useEffect(()=>{ api<any>("/api/v1/evidence").then(setData).catch(()=>setData({items:[]})); },[]);
  if (!data) return <div className="text-muted">Loading evidence...</div>;
  return (
    <div className="space-y-6">
      <div className="flex items-end justify-between gap-4"><div><div className="pill mb-3">Evidence</div><h1 className="font-display text-4xl font-semibold">Show your work.</h1><p className="mt-2 text-muted">Evidence is stored, hash-recorded, and immutable after submission. No fake auto-scoring.</p></div><Link href="/app/evidence/new" className="btn-primary">New evidence</Link></div>
      <div className="space-y-3">{(data.items||[]).length===0 && <div className="card p-6 text-muted">No evidence submissions yet.</div>}
        {(data.items||[]).map((e:any)=>(<Link key={e.id} href={`/app/evidence/detail?id=${e.id}`} className="card-hover p-5 flex items-center justify-between gap-4 block"><div><div className="font-medium">{e.title}</div><div className="text-sm text-muted mt-1">{e.challenge_title || "General evidence"} · {e.file_count ?? (e.files||[]).length} files</div></div><span className={`pill ${statusTone(e.status)}`}>{e.status}</span></Link>))}
      </div>
    </div>
  );
}
