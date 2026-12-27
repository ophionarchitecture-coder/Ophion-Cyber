"use client";
import { Suspense } from "react";
import { useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { api, fmtDate, statusTone } from "@/lib/api";

function EvidenceDetailInner() {
  const sp = useSearchParams();
  const id = sp.get('id') || '';
  const [e, setE] = useState<any>(null);
  const [err, setErr] = useState<string|null>(null);
  const [busy, setBusy] = useState(false);
  async function load(){ try{ setE(await api<any>(`/api/v1/evidence/${id}`)); } catch(er:any){ setErr(er?.detail||"Not found"); } }
  useEffect(()=>{ load(); },[id]);
  async function upload(ev: React.ChangeEvent<HTMLInputElement>) {
    const f = ev.target.files?.[0]; if (!f) return;
    setBusy(true); setErr(null);
    const fd = new FormData(); fd.append("file", f);
    try { await api(`/api/v1/evidence/${id}/files`, { method:"POST", body: fd }); await load(); }
    catch(er:any){ setErr(er?.detail||"Upload failed."); }
    finally { setBusy(false); ev.target.value = ""; }
  }
  async function submit(){ setBusy(true); setErr(null); try { await api(`/api/v1/evidence/${id}/submit`, {method:"POST"}); await load(); } catch(er:any){ setErr(er?.detail||"Submit failed."); } finally{ setBusy(false);} }
  async function removeFile(fileId:string){ setBusy(true); try { await api(`/api/v1/evidence/${id}/files/${fileId}`, {method:"DELETE"}); await load(); } catch(er:any){ setErr(er?.detail||"Delete failed."); } finally{ setBusy(false);} }
  if (err && !e) return <div className="card p-6 text-danger">{err}</div>;
  if (!e) return <div className="text-muted">Loading evidence...</div>;
  return (
    <div className="space-y-6 max-w-4xl">
      <div className="flex items-start justify-between gap-4"><div><div className="pill mb-3">Evidence submission</div><h1 className="font-display text-4xl font-semibold">{e.title}</h1><p className="mt-2 text-muted">{e.challenge_title || "General evidence"}</p></div><span className={`pill ${statusTone(e.status)}`}>{e.status}</span></div>
      {err && <div className="rounded-md border border-danger/30 bg-danger/5 px-4 py-3 text-sm text-danger">{err}</div>}
      <div className="card p-6"><h2 className="font-display text-xl mb-3">Narrative</h2><p className="text-sm text-muted whitespace-pre-wrap leading-7">{e.summary}</p></div>
      <div className="card p-6">
        <div className="flex items-center justify-between mb-4"><h2 className="font-display text-xl">Files</h2>{e.status==="draft" && <label className="btn cursor-pointer">Upload file<input type="file" className="hidden" onChange={upload} disabled={busy} /></label>}</div>
        <p className="text-xs text-muted mb-4">Allowed: {(e.file_policy?.allowed_extensions||[]).join(", ")}. Max {Math.round((e.file_policy?.max_bytes_per_file||0)/1024/1024)} MB. Files are quarantined (scan not available) and never downloadable in alpha.</p>
        <div className="space-y-2">{(e.files||[]).length===0 && <div className="text-sm text-muted">No files uploaded.</div>}
          {(e.files||[]).map((f:any)=>(<div key={f.id} className="flex items-center justify-between border border-line rounded-md px-4 py-3 text-sm"><div><div className="font-medium">{f.filename}</div><div className="text-xs text-muted mt-1">{f.content_type} · {f.size_bytes} bytes · {f.scan_status} · sha256 {String(f.sha256||"").slice(0,16)}...</div></div>{e.status==="draft" && <button className="text-danger text-xs underline" onClick={()=>removeFile(f.id)} disabled={busy}>Remove</button>}</div>))}
        </div>
      </div>
      <div className="card p-6">
        <h2 className="font-display text-xl mb-3">Evaluation status</h2>
        <p className="text-sm text-muted leading-7">{e.evaluation?.detail}</p>
        <div className="mt-4"><span className={`pill ${statusTone(e.evaluation?.status || "not_evaluated")}`}>{e.evaluation?.label || "Awaiting evaluation"}</span></div>
        {e.status==="draft" && <div className="mt-5"><button className="btn-primary" onClick={submit} disabled={busy}>Submit evidence (lock)</button><p className="text-xs text-muted mt-2">Submitting locks the evidence. It is not auto-scored.</p></div>}
        {e.submitted_at && <div className="mt-4 text-xs text-muted">Submitted at {fmtDate(e.submitted_at)}</div>}
      </div>
    </div>
  );
}


export default function EvidenceDetail() {
  return <Suspense fallback={<div className="p-6 text-muted">Loading...</div>}><EvidenceDetailInner /></Suspense>;
}
