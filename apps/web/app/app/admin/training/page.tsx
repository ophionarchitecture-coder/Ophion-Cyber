"use client";
import { useEffect, useState } from "react";
import { api, fmtDate, statusTone } from "@/lib/api";

export default function AdminTraining() {
  const [apps, setApps] = useState<any>(null);
  const [instances, setInstances] = useState<any>(null);
  const [err, setErr] = useState<string|null>(null);
  useEffect(()=>{ Promise.all([api<any>("/api/v1/admin/training/apps"), api<any>("/api/v1/admin/training/instances")]).then(([a,i])=>{setApps(a); setInstances(i);}).catch(e=>setErr(e?.detail||"Admin access required.")); },[]);
  if (err) return <div className="card p-6 text-danger">{err}</div>;
  if (!apps) return <div className="text-muted">Loading training registry...</div>;
  return (
    <div className="space-y-6">
      <div><div className="pill mb-3">Administration</div><h1 className="font-display text-4xl font-semibold">Training registry & lab lifecycle</h1><p className="mt-2 text-muted">Upstream vulnerable applications are registered with source/licence metadata. Launch stays disabled until an isolated runner is verified.</p></div>
      <div className="card p-6"><h2 className="font-display text-xl mb-4">Runner status</h2><div className="text-sm text-muted">Runner: <span className="text-text">{apps.runner?.runner}</span> · configured: {String(apps.runner?.configured)} · safe to launch: <span className={apps.runner?.safe_to_launch ? "text-accent":"text-warn"}>{String(apps.runner?.safe_to_launch)}</span></div><p className="text-sm text-muted mt-2">{apps.runner?.reason}</p></div>
      <div className="space-y-4">{(apps.items||[]).map((a:any)=>(<div key={a.id} className="card p-6"><div className="flex items-center justify-between gap-4"><div><div className="font-display text-xl">{a.name}</div><div className="text-sm text-muted mt-1">{a.upstream_repo} · {a.pinned_release} · {a.license_spdx}</div></div><span className={`pill ${statusTone(a.launch_available ? "available":"unavailable")}`}>{a.launch_available ? "Launch available":"Launch disabled"}</span></div><div className="mt-4 grid gap-3 md:grid-cols-4 text-sm"><div><div className="text-muted">Commit</div><div className="font-mono text-xs break-all mt-1">{a.pinned_commit}</div></div><div><div className="text-muted">Image ref</div><div className="font-mono text-xs break-all mt-1">{a.image_reference}</div></div><div><div className="text-muted">Digest</div><div className="font-mono text-xs break-all mt-1">{a.image_digest || "not verified"}</div></div><div><div className="text-muted">Verification / scan</div><div className="mt-1">{a.source_verification_status} / sbom {a.sbom_status} / scan {a.scan_status}</div></div></div><p className="text-xs text-muted mt-4 leading-6">{a.availability_note}</p></div>))}</div>
      <div className="card p-6"><h2 className="font-display text-xl mb-4">Lab instance lifecycle</h2><div className="space-y-2">{(instances?.items||[]).length===0 && <div className="text-sm text-muted">No lab instance records yet.</div>}{(instances?.items||[]).map((i:any)=>(<div key={i.id} className="flex items-center justify-between border-b border-line pb-2 text-sm gap-4"><div><span className="text-text">{i.app_name}</span> <span className="text-muted">· {i.user_email} · {i.status} · {i.status_reason}</span></div><span className="text-muted text-xs">{fmtDate(i.requested_at)}</span></div>))}</div></div>
    </div>
  );
}
