"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";

export default function ChallengesPage() {
  const [data, setData] = useState<any>(null);
  useEffect(() => { api<any>("/api/v1/challenges").then(setData).catch(()=>setData({items:[]})); }, []);
  if (!data) return <div className="text-muted">Loading challenges...</div>;
  return (
    <div className="space-y-6">
      <div><div className="pill mb-3">Challenges</div><h1 className="font-display text-4xl font-semibold">Practice with purpose.</h1><p className="mt-2 text-muted">OPHION-authored challenges mapped to skills and real training targets.</p></div>
      <div className="grid gap-4 md:grid-cols-2">
        {(data.items||[]).map((c:any) => (
          <Link key={c.id} href={`/app/challenges/detail?slug=${c.slug}`} className="card-hover p-6 block">
            <div className="flex items-center justify-between gap-3"><div className="font-display text-xl">{c.title}</div><span className="pill">{c.difficulty}</span></div>
            <p className="mt-2 text-sm text-muted leading-7">{c.summary}</p>
            <div className="mt-4 flex flex-wrap gap-2 text-xs text-muted"><span className="pill">{c.specialization_name}</span><span className="pill">{c.estimated_minutes} min</span></div>
          </Link>
        ))}
      </div>
    </div>
  );
}
