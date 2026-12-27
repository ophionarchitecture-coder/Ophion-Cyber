"use client";
import { Suspense } from "react";
import { useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import Link from "next/link";
import { ExternalLink, Play, Square, AlertTriangle, Clock, ShieldCheck } from "lucide-react";
import { api, fmtDate, statusTone } from "@/lib/api";

function LabDetailPageInner() {
  const params = useSearchParams();
  const slug = params.get('slug') || '';
  const [app, setApp] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [actionMsg, setActionMsg] = useState<any>(null);

  async function load() {
    try { setApp(await api<any>(`/api/v1/training/catalog/${slug}`)); }
    catch (e: any) { setErr(e?.detail || "Failed to load lab."); }
  }
  useEffect(() => { load(); }, [slug]);

  async function startLab() {
    setBusy(true); setActionMsg(null);
    try { const res = await api<any>(`/api/v1/training/catalog/${slug}/start`, { method: "POST" }); setActionMsg({ ok: true, ...res }); }
    catch (e: any) { setActionMsg({ ok: false, ...e }); }
    finally { setBusy(false); await load(); }
  }
  async function stopLab(id: string) {
    setBusy(true);
    try { await api(`/api/v1/training/instances/${id}/stop`, { method: "POST" }); } catch {}
    setBusy(false); await load();
  }

  if (err) return <div className="card p-6 text-danger">{err}</div>;
  if (!app) return <div className="text-muted">Loading lab...</div>;

  return (
    <div className="space-y-8">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <div className="max-w-3xl">
          <div className="pill mb-3">Practical lab workspace</div>
          <h1 className="font-display text-4xl font-semibold tracking-tight">{app.name}</h1>
          <p className="mt-3 text-muted leading-7">{app.description}</p>
          <div className="mt-4 flex flex-wrap gap-2">{(app.categories||[]).map((c:string)=><span key={c} className="pill">{c}</span>)}</div>
        </div>
        <div className="flex gap-3">
          <a href={app.upstream_repo_url} target="_blank" rel="noreferrer" className="btn">Upstream source <ExternalLink size={14}/></a>
          <a href={app.documentation_url} target="_blank" rel="noreferrer" className="btn">Docs <ExternalLink size={14}/></a>
        </div>
      </div>

      <div className="grid gap-6 xl:grid-cols-[1.1fr_0.9fr]">
        <div className="space-y-6">
          <div className="card p-6">
            <div className="flex items-center justify-between mb-4">
              <h2 className="font-display text-xl">Lab access</h2>
              <span className={`pill ${statusTone(app.launch_available ? "available" : "unavailable")}`}>{app.launch_available ? "Available" : "Unavailable"}</span>
            </div>
            <p className="text-sm text-muted leading-7 mb-5">{app.launch_reason || app.availability_note}</p>
            <div className="flex flex-wrap gap-3">
              <button className="btn-primary" onClick={startLab} disabled={busy || !app.launch_available}><Play size={15}/> {busy ? "Requesting..." : "Start isolated lab"}</button>
              {!app.launch_available && <span className="text-xs text-muted self-center">Start is disabled until an isolated, verified runner is configured.</span>}
            </div>
            {actionMsg && (
              <div className={`mt-5 rounded-lg border p-4 text-sm ${actionMsg.ok ? "border-accent/30 bg-accent/5 text-accent" : "border-warn/30 bg-warn/5 text-muted"}`}>
                <div className="font-medium text-text mb-1">{actionMsg.ok ? "Lab started" : (actionMsg.title || "Lab unavailable")}</div>
                <div className="leading-7">{actionMsg.detail || actionMsg.launch?.reason || "No running lab was created."}</div>
                {actionMsg.launch?.next_steps && <ul className="mt-3 list-disc pl-5 space-y-1">{actionMsg.launch.next_steps.map((s:string)=><li key={s}>{s}</li>)}</ul>}
              </div>
            )}
            <div className="mt-5 rounded-lg border border-line bg-bg/40 p-4 text-xs text-muted leading-6">
              <span className="text-text font-medium">Safety rules:</span> no direct public port exposure, no host/Docker socket access, no shared instances. If a runner is not verified, OPHION records a blocked launch attempt and does not show a fake running lab.
            </div>
          </div>

          <div className="card p-6">
            <h2 className="font-display text-xl mb-4">OPHION-authored exercises</h2>
            <div className="space-y-4">
              {(app.available_exercises||[]).map((ex:any, i:number) => (
                <div key={i} className="border border-line rounded-lg p-4">
                  <div className="flex items-center justify-between gap-3">
                    <div className="font-medium">{ex.title}</div>
                    <span className="pill">{ex.difficulty}</span>
                  </div>
                  <p className="mt-2 text-sm text-muted leading-7">{ex.summary}</p>
                </div>
              ))}
            </div>
          </div>

          <div className="card p-6">
            <h2 className="font-display text-xl mb-4">Learning objectives</h2>
            <ul className="space-y-2">
              {(app.learning_objectives||[]).map((o:string)=><li key={o} className="flex gap-3 text-sm text-muted"><span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-accent shrink-0"/>{o}</li>)}
            </ul>
          </div>
        </div>

        <div className="space-y-6">
          <div className="card p-6">
            <h2 className="font-display text-xl mb-4">Source & integrity</h2>
            <dl className="space-y-3 text-sm">
              {[
                ["Upstream repository", <a key="r" className="underline hover:text-accent break-all" href={app.upstream_repo_url} target="_blank" rel="noreferrer">{app.upstream_repo_url}</a>],
                ["Owner", app.upstream_owner],
                ["Pinned release", <span key="p" className="font-mono text-xs">{app.pinned_release}</span>],
                ["Pinned commit", <span key="c" className="font-mono text-xs break-all">{app.pinned_commit}</span>],
                ["Commit date", app.pinned_commit_date],
                ["Licence", `${app.license_spdx} — ${app.license_name}`],
                ["Image reference", <span key="i" className="font-mono text-xs break-all">{app.image_reference || "—"}</span>],
                ["Image digest", <span key="d" className="font-mono text-xs break-all">{app.image_digest || "Not verified (Docker unavailable in this build environment)"}</span>],
                ["SBOM", app.sbom_status?.replaceAll("_"," ")],
                ["Security scan", app.scan_status?.replaceAll("_"," ")],
                ["Source verification", app.source_verification_status?.replaceAll("_"," ")],
              ].map(([k,v]) => (
                <div key={String(k)} className="flex justify-between gap-4 border-b border-line pb-2 last:border-0"><dt className="text-muted">{k}</dt><dd className="text-right">{v}</dd></div>
              ))}
            </dl>
            <p className="mt-4 text-xs text-muted leading-6">{app.attribution_note}</p>
          </div>

          <div className="card p-6">
            <h2 className="font-display text-xl mb-4">Your lab instances</h2>
            <div className="space-y-3">
              {(app.my_instances||[]).length === 0 && <div className="text-sm text-muted">No lab instances recorded for this app.</div>}
              {(app.my_instances||[]).map((inst:any) => (
                <div key={inst.id} className="border border-line rounded-lg p-4">
                  <div className="flex items-center justify-between gap-3">
                    <span className={`pill ${statusTone(inst.status)}`}>{inst.status}</span>
                    <span className="text-xs text-muted">{fmtDate(inst.requested_at)}</span>
                  </div>
                  <div className="mt-2 text-sm text-muted">{inst.status_reason}</div>
                  <div className="mt-2 text-xs text-muted">Runner: {inst.runner} · cleanup: {inst.cleanup_status}</div>
                  {["running","starting"].includes(inst.status) && <button className="btn mt-3" disabled={busy} onClick={()=>stopLab(inst.id)}><Square size={14}/> Stop</button>}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}


export default function LabDetailPage() {
  return <Suspense fallback={<div className="p-6 text-muted">Loading...</div>}><LabDetailPageInner /></Suspense>;
}
