"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, ExternalLink, ShieldAlert } from "lucide-react";
import { api, statusTone } from "@/lib/api";

export default function LabsPage() {
  const [data, setData] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { api<any>("/api/v1/training/catalog").then(setData).catch(e => setErr(e?.detail || "Failed to load labs.")); }, []);
  if (err) return <div className="card p-6 text-danger">{err}</div>;
  if (!data) return <div className="text-muted">Loading practical labs...</div>;
  return (
    <div className="space-y-8">
      <div>
        <div className="pill mb-3">Practical labs</div>
        <h1 className="font-display text-4xl font-semibold tracking-tight">Train on real vulnerable applications.</h1>
        <p className="mt-3 max-w-3xl text-muted leading-7">OPHION integrates existing upstream projects instead of rebuilding them. Every lab below shows source, licence, pinned release, and real availability. A lab is only launchable when an isolated runner is verified.</p>
      </div>

      <div className="rounded-xl border border-warn/20 bg-warn/5 p-5 text-sm text-muted leading-7">
        <div className="flex items-center gap-2 text-warn font-medium mb-1"><ShieldAlert size={16}/>Lab safety boundary</div>
        {data.trust_boundary?.public_exposure} Public site: {data.trust_boundary?.public_site}. Lab execution: {data.trust_boundary?.lab_execution}.
        <div className="mt-2">Runner status: <span className="text-text">{data.runner?.runner}</span> — {data.runner?.reason}</div>
      </div>

      <div className="grid gap-5">
        {data.items?.map((app: any) => (
          <div key={app.id} className="card p-6">
            <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
              <div className="max-w-3xl">
                <div className="flex items-center gap-2 flex-wrap">
                  <h2 className="font-display text-2xl">{app.name}</h2>
                  <span className="pill">{app.difficulty}</span>
                  <span className={`pill ${statusTone(app.launch_available ? "available" : "unavailable")}`}>{app.launch_available ? "Launch available" : "Launch unavailable"}</span>
                </div>
                <p className="mt-3 text-muted leading-7">{app.description}</p>
                <div className="mt-4 flex flex-wrap gap-2">{(app.categories||[]).map((c:string)=><span key={c} className="pill">{c}</span>)}</div>
              </div>
              <div className="flex gap-3 shrink-0">
                <a href={app.upstream_repo_url} target="_blank" rel="noreferrer" className="btn">Source <ExternalLink size={14}/></a>
                <Link href={`/app/labs/detail?slug=${app.slug}`} className="btn-primary">Open lab <ArrowRight size={15}/></Link>
              </div>
            </div>
            <div className="mt-6 grid gap-4 border-t border-line pt-5 sm:grid-cols-2 xl:grid-cols-5 text-sm">
              <div><div className="text-muted">Training category</div><div className="mt-1">{app.category}</div></div>
              <div><div className="text-muted">Estimated duration</div><div className="mt-1">{app.estimated_duration_minutes} min</div></div>
              <div><div className="text-muted">Pinned release</div><div className="mt-1 font-mono text-xs">{app.pinned_release}</div></div>
              <div><div className="text-muted">Licence</div><div className="mt-1">{app.license_spdx}</div></div>
              <div><div className="text-muted">Source verification</div><div className="mt-1">{app.source_verification_status?.replaceAll("_"," ")}</div></div>
            </div>
            <div className="mt-4 text-xs text-muted leading-6">
              <span className="text-text">Docs:</span> <a className="underline hover:text-accent" href={app.documentation_url} target="_blank" rel="noreferrer">{app.documentation_url}</a>
              <span className="mx-2">·</span>
              <span className="text-text">Commit:</span> <span className="font-mono">{app.pinned_commit?.slice(0,12)}</span>
              <span className="mx-2">·</span>
              <span className="text-text">Image/digest:</span> {app.image_digest || "digest not verified in this environment"}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
