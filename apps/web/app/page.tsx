"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { Shield, ArrowRight, Target, FlaskConical, Radar, Lock, CheckCircle2, AlertTriangle } from "lucide-react";

const API_BASE = (process.env.NEXT_PUBLIC_API_BASE_URL || "").replace(/\/$/, "");
const apiUrl = (p: string) => `${API_BASE}${p}`;

const fallback = {
  featured_career_paths: [
    { name: "Network Security", description: "Firewall rules, IDS/IPS, packet analysis, and network defense.", slug: "network-security", _count: { specializations: 0 } },
    { name: "Penetration Testing", description: "Reconnaissance, exploitation, privilege escalation, and professional reporting.", slug: "penetration-testing", _count: { specializations: 0 } },
    { name: "SOC Analyst", description: "SIEM operations, threat detection, incident triage, and response.", slug: "soc-analyst", _count: { specializations: 0 } },
    { name: "GRC", description: "Governance, risk management, compliance frameworks, and audit readiness.", slug: "grc", _count: { specializations: 0 } },
  ],
  stats: { career_paths: 4, practical_labs: 0, assessments: 0, challenges: 0 },
};

export default function HomePage() {
  const [overview, setOverview] = useState<any>(fallback);
  const [labItems, setLabItems] = useState<any[]>([]);
  const [labNote, setLabNote] = useState<string>("Practical labs load from the OPHION API when available.");

  useEffect(() => {
    (async () => {
      try {
        const res = await fetch(apiUrl("/api/v1/public/overview"), { headers: { Accept: "application/json" } });
        if (res.ok) {
          const d = await res.json();
          setOverview((prev: any) => ({ ...prev, ...d, stats: { ...prev.stats, ...(d.stats || {}) }, featured_career_paths: d.featured_career_paths?.length ? d.featured_career_paths : prev.featured_career_paths }));
        }
      } catch {}
      try {
        const res = await fetch(apiUrl("/api/v1/training/catalog"), { headers: { Accept: "application/json" } });
        if (res.ok) {
          const d = await res.json();
          setLabItems((d.items || []).slice(0, 4));
          if (d.runner?.reason) setLabNote(d.runner.reason);
        }
      } catch {}
    })();
  }, []);

  const stats = overview?.stats || fallback.stats;
  const paths = overview?.featured_career_paths || fallback.featured_career_paths;

  return (
    <main className="min-h-screen bg-bg grid-bg">
      <header className="border-b border-line/80 bg-bg/80 backdrop-blur sticky top-0 z-20">
        <div className="mx-auto max-w-7xl px-6 py-4 flex items-center justify-between gap-4">
          <Link href="/" className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-md border border-accent/40 bg-accent/10 text-accent"><Shield size={18} /></div>
            <div><div className="font-display text-lg font-semibold tracking-[0.18em] text-text">OPHION</div><div className="text-[11px] tracking-[0.2em] text-muted uppercase">Practice. Prove. Get Discovered.</div></div>
          </Link>
          <nav className="hidden md:flex items-center gap-6 text-sm text-muted">
            <a href="#paths" className="hover:text-text">Paths</a>
            <a href="#labs" className="hover:text-text">Practical Labs</a>
            <a href="#trust" className="hover:text-text">Trust & Safety</a>
            <Link href="/login" className="btn-primary">Sign in</Link>
          </nav>
          <Link href="/login" className="md:hidden btn-primary">Sign in</Link>
        </div>
      </header>

      <section className="mx-auto max-w-7xl px-6 pt-20 pb-16 lg:pt-28">
        <div className="grid gap-12 lg:grid-cols-[1.1fr_.9fr] items-end">
          <div>
            <div className="pill mb-6"><span className="h-1.5 w-1.5 rounded-full bg-accent" />Internal team alpha</div>
            <h1 className="font-display text-5xl sm:text-6xl lg:text-7xl font-semibold leading-[0.95] tracking-tight max-w-4xl">
              Real security work.
              <span className="block text-accent">Evidence you can trust.</span>
            </h1>
            <p className="mt-7 max-w-2xl text-lg text-muted leading-8">
              OPHION is a cybersecurity training and talent-assessment platform. Train on real vulnerable applications, submit evidence, complete assessments, and build a defensible skills profile — without fake lab states or inflated scores.
            </p>
            <div className="mt-9 flex flex-wrap gap-4">
              <Link href="/login" className="btn-primary">Enter platform <ArrowRight size={16} /></Link>
              <a href="#labs" className="btn">Explore practical labs</a>
            </div>
            <div className="mt-10 flex flex-wrap gap-x-8 gap-y-3 text-sm text-muted">
              <span className="flex items-center gap-2"><CheckCircle2 size={15} className="text-accent" />Real upstream vulnerable apps</span>
              <span className="flex items-center gap-2"><CheckCircle2 size={15} className="text-accent" />Server-side scoring</span>
              <span className="flex items-center gap-2"><CheckCircle2 size={15} className="text-accent" />Isolated lab boundary</span>
            </div>
          </div>
          <div className="card p-6 lg:p-8 shadow-glow">
            <div className="flex items-center justify-between mb-6">
              <div><div className="text-sm text-muted">Platform status</div><div className="font-display text-2xl mt-1">Live training control plane</div></div>
              <div className="pill text-accent border-accent/30">Alpha</div>
            </div>
            <div className="grid grid-cols-2 gap-4">
              {[{ label: "Career paths", value: stats.career_paths }, { label: "Challenges", value: stats.challenges }, { label: "Assessments", value: stats.assessments }, { label: "Practical labs", value: stats.practical_labs || labItems.length || "—" }].map((s) => (
                <div key={s.label} className="rounded-lg border border-line bg-bg/40 p-4">
                  <div className="text-2xl font-display font-semibold text-text">{s.value ?? "—"}</div>
                  <div className="mt-1 text-xs uppercase tracking-[0.14em] text-muted">{s.label}</div>
                </div>
              ))}
            </div>
            <div className="mt-5 rounded-lg border border-warn/20 bg-warn/5 p-4 text-sm text-muted">
              <div className="flex gap-3"><AlertTriangle size={16} className="text-warn mt-0.5 shrink-0" /><p>Vulnerable lab targets run only in isolated environments. This public web deployment does not expose lab ports and does not start labs until a verified private runner is configured.</p></div>
            </div>
          </div>
        </div>
      </section>

      <section id="paths" className="mx-auto max-w-7xl px-6 py-16">
        <div className="flex items-end justify-between gap-6 mb-8">
          <div><div className="pill mb-3">Training paths</div><h2 className="font-display text-3xl sm:text-4xl font-semibold">Built around real security work.</h2></div>
          <p className="text-muted max-w-md text-sm leading-7">Paths organize challenges, labs, and assessments into practical progression. Counts shown only when backed by real catalog data.</p>
        </div>
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          {paths.map((p: any) => (
            <div key={p.slug} className="card p-6">
              <div className="flex items-center justify-between mb-4"><Target size={18} className="text-accent" /><span className="text-xs text-muted">{p._count?.specializations ?? 0} specializations</span></div>
              <h3 className="font-display text-xl font-semibold">{p.name}</h3>
              <p className="mt-3 text-sm text-muted leading-7">{p.description}</p>
            </div>
          ))}
        </div>
      </section>

      <section id="labs" className="mx-auto max-w-7xl px-6 py-16 border-t border-line/70">
        <div className="flex items-end justify-between gap-6 mb-8">
          <div><div className="pill mb-3">Practical labs</div><h2 className="font-display text-3xl sm:text-4xl font-semibold">Real vulnerable apps. Honest status.</h2></div>
          <p className="text-muted max-w-md text-sm leading-7">{labNote}</p>
        </div>
        <div className="grid gap-4 lg:grid-cols-2">
          {labItems.length === 0 && (
            <div className="card p-6 text-sm text-muted">Lab catalogue is unavailable right now. Sign in to the platform for the full catalogue when the API is connected.</div>
          )}
          {labItems.map((lab: any) => (
            <div key={lab.slug} className="card p-6 flex flex-col">
              <div className="flex items-start justify-between gap-4">
                <div>
                  <div className="flex items-center gap-3 flex-wrap">
                    <h3 className="font-display text-xl font-semibold">{lab.name}</h3>
                    <span className="pill text-muted">{lab.difficulty}</span>
                    <span className={`pill ${lab.lab_status === "available" ? "text-accent border-accent/30" : "text-warn border-warn/30"}`}>{lab.lab_status}</span>
                  </div>
                  <p className="mt-3 text-sm text-muted leading-7">{lab.description}</p>
                </div>
                <FlaskConical size={18} className="text-accent shrink-0" />
              </div>
              <div className="mt-5 flex flex-wrap gap-2">{(lab.training_categories || []).slice(0,4).map((c: string) => <span key={c} className="text-xs px-2 py-1 rounded bg-bg border border-line text-muted">{c}</span>)}</div>
              <div className="mt-5 pt-4 border-t border-line flex items-center justify-between gap-4 text-sm">
                <div className="text-muted">{lab.estimated_duration_minutes ? `~${lab.estimated_duration_minutes} min` : "Duration varies"} · {lab.upstream?.license_spdx || "License recorded"}</div>
                <Link href="/login" className="text-accent hover:underline">Sign in to open</Link>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section id="trust" className="mx-auto max-w-7xl px-6 py-16 border-t border-line/70">
        <div className="pill mb-3">Trust boundaries</div>
        <h2 className="font-display text-3xl sm:text-4xl font-semibold mb-8">Safety is part of the product.</h2>
        <div className="grid gap-4 md:grid-cols-3">
          {[
            { icon: Lock, title: "Isolated lab execution", body: "Vulnerable targets run in private isolated environments. No public target ports, no shared participant access, no Docker socket exposure." },
            { icon: Radar, title: "Server-authoritative records", body: "Sessions, RBAC, scoring, evidence state, and audit logs are enforced on the backend. The browser is not the authority." },
            { icon: Shield, title: "Honest platform states", body: "Labs show unavailable until a verified runner exists. Evidence/AI features remain disabled unless real services are configured." },
          ].map((c) => (
            <div key={c.title} className="card p-6">
              <c.icon size={18} className="text-accent" />
              <h3 className="font-display text-xl font-semibold mt-4">{c.title}</h3>
              <p className="mt-3 text-sm text-muted leading-7">{c.body}</p>
            </div>
          ))}
        </div>
      </section>

      <footer className="border-t border-line/70 py-10">
        <div className="mx-auto max-w-7xl px-6 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 text-sm text-muted">
          <div className="flex items-center gap-3"><div className="flex h-8 w-8 items-center justify-center rounded-md border border-accent/40 bg-accent/10 text-accent"><Shield size={14} /></div><span className="font-display tracking-[0.18em] text-text">OPHION</span><span>Internal team alpha</span></div>
          <div>Practice. Prove. Get Discovered.</div>
        </div>
      </footer>
    </main>
  );
}
