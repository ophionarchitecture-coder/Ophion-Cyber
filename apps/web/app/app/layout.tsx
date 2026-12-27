"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Shield, LayoutDashboard, FlaskConical, BookOpen, Target, FileText, Award, Brain, Users, Bell, User, Settings, LogOut, Menu, X, Route } from "lucide-react";
import { api } from "@/lib/api";

const nav = [
  { href: "/app", label: "Dashboard", icon: LayoutDashboard },
  { href: "/app/labs", label: "Practical Labs", icon: FlaskConical },
  { href: "/app/careers", label: "Career Paths", icon: Route },
  { href: "/app/challenges", label: "Challenges", icon: Target },
  { href: "/app/assessments", label: "Assessments", icon: BookOpen },
  { href: "/app/results", label: "Results & Skills", icon: Award },
  { href: "/app/evidence", label: "Evidence", icon: FileText },
  { href: "/app/intelligence", label: "OPHION Intelligence", icon: Brain },
  { href: "/app/team", label: "Team", icon: Users },
];

const adminNav = [
  { href: "/app/admin", label: "Admin Overview", icon: Settings },
  { href: "/app/admin/training", label: "Training Registry", icon: FlaskConical },
  { href: "/app/admin/users", label: "Users & Roles", icon: Users },
  { href: "/app/admin/challenges", label: "Challenges", icon: Target },
  { href: "/app/admin/assessments", label: "Assessments", icon: BookOpen },
  { href: "/app/admin/labs", label: "Lab Lifecycle", icon: FlaskConical },
  { href: "/app/admin/audit", label: "Audit Log", icon: FileText },
];

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const router = useRouter();
  const [me, setMe] = useState<any>(null);
  const [open, setOpen] = useState(false);
  const [ready, setReady] = useState(false);

  useEffect(() => { (async () => {
    const u = await api<any>("/api/v1/auth/me").catch(() => null);
    if (!u) { router.replace("/login"); return; }
    setMe(u); setReady(true);
  })(); }, [router]);

  async function logout() {
    await api("/api/v1/auth/logout", { method: "POST" }).catch(() => null);
    router.push("/login"); router.refresh();
  }

  const isAdmin = ["security_admin","lab_operator","auditor","content_author","content_approver"].includes(me?.platform_role);
  const NavLinks = ({ onClick }: { onClick?: () => void }) => (
    <div className="space-y-1">
      {nav.map(item => {
        const active = path === item.href || (item.href !== "/app" && path?.startsWith(item.href));
        const Icon = item.icon;
        return <Link key={item.href} href={item.href} onClick={onClick} className={`flex items-center gap-3 rounded-md px-3 py-2.5 text-sm transition ${active ? "bg-accent/10 text-accent" : "text-muted hover:text-text hover:bg-white/5"}`}><Icon size={16} />{item.label}</Link>;
      })}
      {isAdmin && <>
        <div className="pt-4 pb-2 px-3 text-[11px] uppercase tracking-[0.18em] text-muted">Administration</div>
        {adminNav.filter(i => {
          if (i.href === "/app/admin/users" || i.href === "/app/admin/audit") return ["security_admin","auditor"].includes(me?.platform_role);
          if (i.href === "/app/admin/training" || i.href === "/app/admin/labs") return ["security_admin","lab_operator","auditor"].includes(me?.platform_role);
          return ["security_admin","auditor","content_author","content_approver","lab_operator"].includes(me?.platform_role);
        }).map(item => {
          const active = path === item.href;
          const Icon = item.icon;
          return <Link key={item.href} href={item.href} onClick={onClick} className={`flex items-center gap-3 rounded-md px-3 py-2.5 text-sm transition ${active ? "bg-accent/10 text-accent" : "text-muted hover:text-text hover:bg-white/5"}`}><Icon size={16} />{item.label}</Link>;
        })}
      </>}
    </div>
  );

  if (!ready) return <div className="min-h-screen bg-bg flex items-center justify-center text-muted">Loading workspace...</div>;

  return (
    <div className="min-h-screen bg-bg">
      <div className="lg:hidden sticky top-0 z-40 flex items-center justify-between border-b border-line bg-bg/90 px-4 py-3 backdrop-blur">
        <Link href="/app" className="flex items-center gap-2"><Shield size={17} className="text-accent" /><span className="font-display tracking-[0.14em]">OPHION</span></Link>
        <button className="btn" onClick={() => setOpen(v=>!v)}>{open ? <X size={16}/> : <Menu size={16}/>}</button>
      </div>
      {open && <div className="lg:hidden border-b border-line bg-panel p-4"><NavLinks onClick={()=>setOpen(false)} /></div>}
      <div className="mx-auto max-w-[1600px] lg:flex">
        <aside className="hidden lg:flex lg:w-72 lg:flex-col lg:sticky lg:top-0 lg:h-screen border-r border-line bg-[#0c1116] p-5">
          <Link href="/app" className="flex items-center gap-3 px-2 mb-8">
            <div className="flex h-9 w-9 items-center justify-center rounded-md border border-accent/40 bg-accent/10 text-accent"><Shield size={18} /></div>
            <div><div className="font-display text-lg font-semibold tracking-[0.18em]">OPHION</div><div className="text-[10px] uppercase tracking-[0.24em] text-muted -mt-0.5">Workspace</div></div>
          </Link>
          <div className="flex-1 overflow-auto pr-1"><NavLinks /></div>
          <div className="border-t border-line pt-4 mt-4 space-y-2">
            <Link href="/app/notifications" className="flex items-center gap-3 rounded-md px-3 py-2.5 text-sm text-muted hover:text-text hover:bg-white/5"><Bell size={16}/>Notifications</Link>
            <Link href="/app/profile" className="flex items-center gap-3 rounded-md px-3 py-2.5 text-sm text-muted hover:text-text hover:bg-white/5"><User size={16}/>{me?.full_name || "Profile"}</Link>
            <button onClick={logout} className="flex w-full items-center gap-3 rounded-md px-3 py-2.5 text-sm text-muted hover:text-text hover:bg-white/5"><LogOut size={16}/>Sign out</button>
            <div className="px-3 pt-2 text-xs text-muted">{me?.email} · <span className="text-accent">{me?.platform_role}</span></div>
          </div>
        </aside>
        <main className="flex-1 min-w-0 p-5 lg:p-8">{children}</main>
      </div>
    </div>
  );
}
