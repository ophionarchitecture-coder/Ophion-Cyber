"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function AdminUsers() {
  const [users, setUsers] = useState<any[]>([]);
  const [invites, setInvites] = useState<any[]>([]);
  const [teams, setTeams] = useState<any[]>([]);
  const [email, setEmail] = useState(""); const [role, setRole] = useState("learner"); const [teamId, setTeamId] = useState("");
  const [msg, setMsg] = useState<any>(null); const [err, setErr] = useState<string|null>(null);
  async function load(){
    try {
      const [u, i, t] = await Promise.all([api<any>("/api/v1/admin/users"), api<any>("/api/v1/admin/invitations"), api<any>("/api/v1/admin/teams")]);
      setUsers(u.items||[]); setInvites(i.items||[]); setTeams(t.items||[]); if(!teamId && t.items?.[0]) setTeamId(t.items[0].id);
    } catch(e:any){ setErr(e?.detail||"Admin access required."); }
  }
  useEffect(()=>{ load(); },[]);
  async function createInvite(e:React.FormEvent){ e.preventDefault(); setErr(null); setMsg(null); try { const r = await api<any>("/api/v1/admin/invitations", {method:"POST", body: JSON.stringify({email, platform_role: role, team_id: teamId})}); setMsg(r); setEmail(""); load(); } catch(er:any){ setErr(er?.detail||"Failed"); } }
  async function setStatus(id:string, status:string){ try { await api(`/api/v1/admin/users/${id}`, {method:"PATCH", body: JSON.stringify({status})}); load(); } catch(er:any){ setErr(er?.detail||"Failed"); } }
  async function setRoleFn(id:string, platform_role:string){ try { await api(`/api/v1/admin/users/${id}`, {method:"PATCH", body: JSON.stringify({platform_role})}); load(); } catch(er:any){ setErr(er?.detail||"Failed"); } }
  return (
    <div className="space-y-6">
      <div><div className="pill mb-3">Administration</div><h1 className="font-display text-4xl font-semibold">Users & roles</h1></div>
      {err && <div className="rounded-md border border-danger/30 bg-danger/5 px-4 py-3 text-sm text-danger">{err}</div>}
      {msg && <div className="rounded-md border border-accent/30 bg-accent/5 px-4 py-3 text-sm"><div className="text-accent font-medium">Invitation created</div><div className="mt-1 text-muted">Invite URL (shown once): <span className="font-mono text-xs break-all">{msg.invite_url}</span></div></div>}
      <form onSubmit={createInvite} className="card p-6 grid gap-4 md:grid-cols-4 items-end">
        <div><label className="label">Email</label><input className="input" value={email} onChange={e=>setEmail(e.target.value)} type="email" required /></div>
        <div><label className="label">Role</label><select className="input" value={role} onChange={e=>setRole(e.target.value)}>{["learner","content_author","content_approver","lab_operator","assessor","security_admin","auditor"].map(r=><option key={r} value={r}>{r}</option>)}</select></div>
        <div><label className="label">Team</label><select className="input" value={teamId} onChange={e=>setTeamId(e.target.value)}>{teams.map(t=><option key={t.id} value={t.id}>{t.name}</option>)}</select></div>
        <button className="btn-primary justify-center">Create invitation</button>
      </form>
      <div className="card p-6"><h2 className="font-display text-xl mb-4">Users</h2><div className="overflow-auto"><table className="w-full text-sm"><thead className="text-muted text-left"><tr><th className="py-2 pr-4">Name</th><th className="py-2 pr-4">Email</th><th className="py-2 pr-4">Role</th><th className="py-2 pr-4">Status</th><th className="py-2">Actions</th></tr></thead><tbody>{users.map(u=>(<tr key={u.id} className="border-t border-line"><td className="py-3 pr-4">{u.full_name}</td><td className="py-3 pr-4 text-muted">{u.email}</td><td className="py-3 pr-4"><select className="bg-transparent border border-line rounded px-2 py-1" value={u.platform_role} onChange={e=>setRoleFn(u.id, e.target.value)}>{["learner","content_author","content_approver","lab_operator","assessor","security_admin","auditor"].map(r=><option key={r} value={r}>{r}</option>)}</select></td><td className="py-3 pr-4">{u.status}</td><td className="py-3">{u.status==='active'?<button className="text-warn underline" onClick={()=>setStatus(u.id,'suspended')}>Suspend</button>:<button className="text-accent underline" onClick={()=>setStatus(u.id,'active')}>Activate</button>}</td></tr>))}</tbody></table></div></div>
      <div className="card p-6"><h2 className="font-display text-xl mb-4">Invitations</h2><div className="space-y-2">{invites.map(i=>(<div key={i.id} className="flex justify-between border-b border-line pb-2 text-sm gap-4"><div><span className="text-text">{i.email}</span> <span className="text-muted">· {i.platform_role} · {i.team_name}</span></div><span className="text-muted">{i.status}</span></div>))}</div></div>
    </div>
  );
}
