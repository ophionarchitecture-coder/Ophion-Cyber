"use client";
import { useEffect, useState } from "react";
import { api, fmtDate } from "@/lib/api";

export default function NotificationsPage() {
  const [data, setData] = useState<any>(null);
  async function load(){ setData(await api<any>("/api/v1/notifications")); }
  useEffect(()=>{ load().catch(()=>{}); },[]);
  async function markAll(){ await api("/api/v1/notifications/read-all", {method:"POST"}); load(); }
  async function markOne(id:string){ await api(`/api/v1/notifications/${id}/read`, {method:"POST"}); load(); }
  if (!data) return <div className="text-muted">Loading notifications...</div>;
  return (
    <div className="space-y-6 max-w-4xl">
      <div className="flex items-end justify-between gap-4"><div><div className="pill mb-3">Notifications</div><h1 className="font-display text-4xl font-semibold">Updates</h1></div><button className="btn" onClick={markAll}>Mark all read</button></div>
      <div className="space-y-3">{(data.items||[]).length===0 && <div className="card p-6 text-muted">No notifications.</div>}{(data.items||[]).map((n:any)=>(<div key={n.id} className={`card p-5 ${n.read_at ? "opacity-70":""}`}><div className="flex items-start justify-between gap-4"><div><div className="font-medium">{n.title}</div><div className="text-sm text-muted mt-1 leading-7">{n.body}</div><div className="text-xs text-muted mt-2">{fmtDate(n.created_at)} {n.link ? <a className="underline ml-2" href={n.link}>Open</a> : null}</div></div>{!n.read_at && <button className="text-xs text-accent underline" onClick={()=>markOne(n.id)}>Mark read</button>}</div></div>))}</div>
    </div>
  );
}
