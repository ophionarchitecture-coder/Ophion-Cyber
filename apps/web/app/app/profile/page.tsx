"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function ProfilePage() {
  const [me, setMe] = useState<any>(null);
  const [skills, setSkills] = useState<any>(null);
  const [msg, setMsg] = useState<string|null>(null);
  useEffect(()=>{ api<any>("/api/v1/auth/me").then(setMe).catch(()=>{}); api<any>("/api/v1/me/skills").then(setSkills).catch(()=>{}); },[]);
  async function save(e:React.FormEvent){ e.preventDefault(); setMsg(null); try { const r = await api<any>("/api/v1/me/profile", {method:"PATCH", body: JSON.stringify({ full_name: me.full_name, headline: me.headline||"", bio: me.bio||"", location: me.location||"", profile_visibility: me.profile_visibility||"team" })}); setMe(r); setMsg("Profile saved."); } catch(er:any){ setMsg(er?.detail||"Save failed."); } }
  if (!me) return <div className="text-muted">Loading profile...</div>;
  return (
    <div className="space-y-6 max-w-5xl">
      <div><div className="pill mb-3">Profile</div><h1 className="font-display text-4xl font-semibold">{me.full_name}</h1><p className="mt-2 text-muted">{me.email} · {me.platform_role}</p></div>
      <form onSubmit={save} className="card p-6 space-y-4">
        <h2 className="font-display text-xl">Profile settings</h2>
        {msg && <div className="text-sm text-accent">{msg}</div>}
        <div className="grid gap-4 md:grid-cols-2">
          <div><label className="label">Full name</label><input className="input" value={me.full_name||""} onChange={e=>setMe({...me,full_name:e.target.value})} /></div>
          <div><label className="label">Headline</label><input className="input" value={me.headline||""} onChange={e=>setMe({...me,headline:e.target.value})} /></div>
          <div><label className="label">Location</label><input className="input" value={me.location||""} onChange={e=>setMe({...me,location:e.target.value})} /></div>
          <div><label className="label">Profile visibility</label><select className="input" value={me.profile_visibility||"team"} onChange={e=>setMe({...me,profile_visibility:e.target.value})}><option value="team">Team</option><option value="private">Private</option></select></div>
        </div>
        <div><label className="label">Bio</label><textarea className="input min-h-[100px]" value={me.bio||""} onChange={e=>setMe({...me,bio:e.target.value})} /></div>
        <button className="btn-primary">Save profile</button>
      </form>
      <div className="card p-6">
        <h2 className="font-display text-xl mb-2">Skills profile</h2>
        <p className="text-sm text-muted mb-5">{skills?.disclaimer}</p>
        <div className="grid gap-3 md:grid-cols-2">{(skills?.skills||[]).map((s:any)=>(<div key={s.id} className="border border-line rounded-lg p-4"><div className="flex items-center justify-between gap-3"><div className="font-medium">{s.name}</div><span className={`pill ${s.status==='proficient'?'text-accent border-accent/30':s.status==='developing'?'text-warn border-warn/30':'text-muted'}`}>{s.status.replaceAll('_',' ')}</span></div><div className="text-xs text-muted mt-2">{s.specialization_name} · knowledge {s.knowledge_check?.percent ?? "—"}% · evidence {s.practical_evidence?.evaluation_status}</div></div>))}</div>
      </div>
    </div>
  );
}
