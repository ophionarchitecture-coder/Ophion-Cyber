"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, FlaskConical, Target, Award, FileText, AlertTriangle, CheckCircle2 } from "lucide-react";
import { api, statusTone } from "@/lib/api";

export default function Dashboard() {
  const [overview, setOverview] = useState<any>(null);
  const [catalog, setCatalog] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { (async () => {
    try {
      const [o, c] = await Promise.all([api<any>("/api/v1/me/overview"), api<any>("/api/v1/training/catalog")]);
      setOverview(o); setCatalog(c);
    } catch (e: any) { setErr(e?.detail || "Failed to load dashboard."); }
  })(); }, []);
  if (err) return <div className="card p-6 text-danger">{err}</div>;
  if (!overview) return <div className="text-muted">Loading dashboard...</div>;
  const stats = overview?.my_stats || {};
  const next = overview?.next_actions || [];
  const apps = (catalog?.items || []).slice(0, 3);

  return (
    <div className="space-y-8">
      <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
        <div>
          <div className="pill mb-3">Participant dashboard</div>
          <h1 className="font-display text-4xl font-semibold tracking-tight">Welcome back{overview?.profile?.full_name ? `, ${overview.profile.full_name.split(" ")[0]}` : ""}.</h1>
          <p className="mt-2 text-muted">Your real progress, next actions, and training status.</p>
        </div>
        <Link href="/app/labs" className="btn-primary">Open practical labs <ArrowRight size={15} /></Link>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {[
          { label: "Assessments passed", value: stats.assessments_passed ?? 0, sub: `${stats.assessments_submitted ?? 0} submitted` },
          { label: "Evidence submitted", value: stats.evidence_submitted ?? 0, sub: `${stats.evidence_drafts ?? 0} drafts` },
          { label: "Skills proficient", value: stats.skills_proficient ?? 0, sub: `${stats.skills_developing ?? 0} developing` },
          { label: "Paths followed", value: stats.paths_followed ?? 0, sub: "career paths" },
        ].map(s => (
          <div key={s.label} className="card p-5">
            <div className="text-sm text-muted">{s.label}</div>
            <div className="mt-2 font-display text-3xl">{s.value}</div>
            <div className="mt-1 text-xs text-muted">{s.sub}</div>
          </div>
        ))}
      </div>

      <div className="grid gap-6 xl:grid-cols-[1.1fr_0.9fr]">
        <div className="card p-6">
          <div className="flex items-center justify-between mb-5">
            <h2 className="font-display text-xl">Next actions</h2>
            <span className="text-sm text-muted">From your real account state</span>
          </div>
          <div className="space-y-3">
            {next.length === 0 && <div className="text-sm text-muted">No pending actions. Explore labs or challenges.</div>}
            {next.map((a: any, i: number) => (
              <Link key={i} href={a.href || "/app"} className="flex items-center justify-between rounded-lg border border-line bg-bg/40 px-4 py-4 hover:border-accent/30 transition">
                <div>
                  <div className="font-medium">{a.title}</div>
                  <div className="mt-1 text-sm text-muted">{a.detail}</div>
                </div>
                <span className="text-accent text-sm flex items-center gap-1">{a.cta || "Open"} <ArrowRight size={14}/></span>
              </Link>
            ))}
          </div>
        </div>

        <div className="card p-6">
          <h2 className="font-display text-xl mb-5">System status</h2>
          <div className="space-y-3">
            {Object.entries(overview?.system_status || {}).map(([k, v]: any) => (
              <div key={k} className="flex items-start justify-between gap-4 border-b border-line pb-3 last:border-0 last:pb-0">
                <div>
                  <div className="text-sm font-medium capitalize">{k.replaceAll("_", " ")}</div>
                  <div className="mt-1 text-xs text-muted leading-5">{v.detail}</div>
                </div>
                <span className={`pill ${statusTone(v.status)}`}>{v.label || v.status}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="card p-6">
        <div className="flex items-center justify-between mb-5">
          <div>
            <h2 className="font-display text-xl">Practical lab targets</h2>
            <p className="text-sm text-muted mt-1">Real upstream vulnerable applications. Launch is gated by isolated-runner verification.</p>
          </div>
          <Link href="/app/labs" className="btn">View all labs</Link>
        </div>
        <div className="grid gap-4 md:grid-cols-3">
          {apps.map((app: any) => (
            <Link key={app.id} href={`/app/labs/detail?slug=${app.slug}`} className="card-hover p-5 block">
              <div className="flex items-center justify-between gap-3">
                <div className="font-medium">{app.name}</div>
                <span className={`pill ${statusTone(app.launch_available ? "available" : "unavailable")}`}>{app.launch_available ? "Available" : "Unavailable"}</span>
              </div>
              <div className="mt-2 text-sm text-muted">{app.category}</div>
              <div className="mt-4 text-xs text-muted font-mono">{app.upstream_repo} · {app.pinned_release}</div>
            </Link>
          ))}
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="card p-6">
          <h2 className="font-display text-xl mb-4">Recent results</h2>
          <div className="space-y-3">
            {(overview.recent_results || []).length === 0 && <div className="text-sm text-muted">No submitted assessments yet.</div>}
            {(overview.recent_results || []).map((r: any) => (
              <Link key={r.id} href={`/app/results/detail?id=${r.id}`} className="flex items-center justify-between rounded-md border border-line px-4 py-3 hover:border-accent/30">
                <div><div className="text-sm font-medium">{r.assessment_title}</div><div className="text-xs text-muted mt-1">{r.specialization_name}</div></div>
                <div className={`text-sm font-medium ${r.passed ? "text-accent" : "text-warn"}`}>{r.percent}% {r.passed ? "Passed" : "Not passed"}</div>
              </Link>
            ))}
          </div>
        </div>
        <div className="card p-6">
          <h2 className="font-display text-xl mb-4">Recent evidence</h2>
          <div className="space-y-3">
            {(overview.recent_evidence || []).length === 0 && <div className="text-sm text-muted">No evidence yet. Open a challenge and submit your work.</div>}
            {(overview.recent_evidence || []).map((e: any) => (
              <Link key={e.id} href={`/app/evidence/detail?id=${e.id}`} className="flex items-center justify-between rounded-md border border-line px-4 py-3 hover:border-accent/30">
                <div><div className="text-sm font-medium">{e.title}</div><div className="text-xs text-muted mt-1">{e.challenge_title || "General evidence"}</div></div>
                <span className={`pill ${statusTone(e.status)}`}>{e.status}</span>
              </Link>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
