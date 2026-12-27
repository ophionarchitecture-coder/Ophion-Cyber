import Link from "next/link";
import { Shield, ArrowRight, CheckCircle2, FlaskConical, Radar, Lock, Users, TerminalSquare, BookOpen } from "lucide-react";

async function getOverview() {
  try {
    const base = process.env.OPHION_API_ORIGIN || "http://127.0.0.1:8000";
    const [pub, catalog] = await Promise.all([
      fetch(`${base}/api/v1/public/overview`, { cache: "no-store" }).then(r => r.ok ? r.json() : null).catch(() => null),
      fetch(`${base}/api/v1/training/catalog`, { cache: "no-store" }).then(r => r.ok ? r.json() : null).catch(() => null),
    ]);
    return { pub, catalog };
  } catch { return { pub: null, catalog: null }; }
}

function Stat({ value, label }: { value: string; label: string }) {
  return (
    <div className="border-l border-line pl-4">
      <div className="font-display text-2xl text-text">{value}</div>
      <div className="text-sm text-muted mt-1">{label}</div>
    </div>
  );
}

export default async function HomePage() {
  const { pub, catalog } = await getOverview();
  const apps = catalog?.items || [];
  const counts = pub?.counts || {};

  return (
    <div className="min-h-screen bg-bg">
      <header className="sticky top-0 z-40 border-b border-line/80 bg-bg/85 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4">
          <Link href="/" className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-md border border-accent/40 bg-accent/10 text-accent">
              <Shield size={18} />
            </div>
            <div>
              <div className="font-display text-lg font-semibold tracking-[0.18em]">OPHION</div>
              <div className="text-[10px] uppercase tracking-[0.24em] text-muted -mt-0.5">Cyber Training Platform</div>
            </div>
          </Link>
          <nav className="hidden md:flex items-center gap-7 text-sm text-muted">
            <a href="#platform" className="hover:text-text">Platform</a>
            <a href="#labs" className="hover:text-text">Practical labs</a>
            <a href="#paths" className="hover:text-text">Paths</a>
            <a href="#trust" className="hover:text-text">Trust & safety</a>
          </nav>
          <div className="flex items-center gap-3">
            <Link href="/login" className="btn-ghost">Sign in</Link>
            <Link href="/login" className="btn-primary">Enter platform <ArrowRight size={15} /></Link>
          </div>
        </div>
      </header>

      <main>
        <section className="relative overflow-hidden border-b border-line">
          <div className="absolute inset-0 grid-bg opacity-60" />
          <div className="absolute right-0 top-0 h-[500px] w-[500px] rounded-full bg-accent/5 blur-3xl" />
          <div className="relative mx-auto grid max-w-7xl gap-12 px-6 py-20 lg:grid-cols-[1.1fr_0.9fr] lg:py-28">
            <div>
              <div className="pill mb-6 border-accent/30 text-accent"><span className="mr-2 inline-block h-1.5 w-1.5 rounded-full bg-accent" />Internal alpha / live platform build</div>
              <h1 className="font-display text-5xl font-semibold leading-[0.95] tracking-tight md:text-7xl">
                Practice.
                <span className="block text-accent">Prove.</span>
                <span className="block text-muted">Get Discovered.</span>
              </h1>
              <p className="mt-7 max-w-xl text-lg leading-8 text-muted">
                OPHION is the cybersecurity training ground where practitioners build real skill through hands-on labs, evidence-backed assessments, and honest progress signals.
              </p>
              <div className="mt-9 flex flex-wrap gap-3">
                <Link href="/login" className="btn-primary">Start training <ArrowRight size={15} /></Link>
                <a href="#labs" className="btn">Explore practical labs</a>
              </div>
              <div className="mt-12 grid grid-cols-2 gap-6 sm:grid-cols-4">
                <Stat value={String(counts.specializations ?? 8)} label="Specializations" />
                <Stat value={String(counts.published_challenges ?? 0)} label="Published challenges" />
                <Stat value={String(counts.published_assessments ?? 0)} label="Assessments" />
                <Stat value={String(apps.length || 4)} label="Upstream lab targets" />
              </div>
            </div>
            <div className="card p-6 lg:p-8 shadow-glow">
              <div className="flex items-center justify-between border-b border-line pb-4 mb-5">
                <div>
                  <div className="text-sm text-muted">OPHION training workspace</div>
                  <div className="font-display text-xl mt-1">Real targets. Real evidence.</div>
                </div>
                <div className="pill text-accent border-accent/30">Live catalogue</div>
              </div>
              <div className="space-y-3">
                {(apps.length ? apps.slice(0, 3) : [
                  { name: "OWASP Juice Shop", category: "Web Application Security", difficulty: "beginner-to-advanced", license_spdx: "MIT" },
                  { name: "OWASP crAPI", category: "API Security", difficulty: "intermediate", license_spdx: "Apache-2.0" },
                  { name: "OWASP WebGoat", category: "Web Application Security", difficulty: "beginner-to-intermediate", license_spdx: "Other" },
                ]).map((app: any) => (
                  <div key={app.name} className="flex items-center justify-between rounded-lg border border-line bg-bg/50 px-4 py-4">
                    <div>
                      <div className="font-medium">{app.name}</div>
                      <div className="mt-1 text-sm text-muted">{app.category} · {app.difficulty}</div>
                    </div>
                    <div className="text-right">
                      <div className="pill">{app.license_spdx || "upstream"}</div>
                      <div className="mt-2 text-xs text-warn">Launch gated</div>
                    </div>
                  </div>
                ))}
              </div>
              <div className="mt-5 rounded-lg border border-warn/20 bg-warn/5 p-4 text-sm text-muted">
                <span className="text-warn font-medium">Safety note:</span> vulnerable training apps run only in isolated lab environments. OPHION never exposes vulnerable targets to the public internet and never shows a lab as running unless a verified runner started it.
              </div>
            </div>
          </div>
        </section>

        <section id="platform" className="mx-auto max-w-7xl px-6 py-20">
          <div className="max-w-2xl">
            <div className="pill mb-4">The platform</div>
            <h2 className="section-title">Built for practical security work, not checkbox learning.</h2>
            <p className="mt-4 text-muted leading-7">OPHION combines real upstream vulnerable applications, authored challenges, server-side assessments, and evidence-based profiles into one professional training system.</p>
          </div>
          <div className="mt-10 grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {[
              { icon: FlaskConical, title: "Practical labs", desc: "Train against real upstream vulnerable applications like Juice Shop, crAPI, and WebGoat, wrapped in OPHION-authored objectives and evidence requirements." },
              { icon: BookOpen, title: "Structured paths", desc: "Follow specialization paths across web, API, cloud, DFIR, OT, malware, AppSec, and GRC with clear progression." },
              { icon: CheckCircle2, title: "Backend-authoritative scoring", desc: "Assessments are graded server-side. Evidence is stored, immutable after submit, and never scored by a button click." },
              { icon: Radar, title: "Skills profile", desc: "Progress is derived from submitted work: passed assessments, submitted evidence, and tracked skills — not fake dashboards." },
              { icon: TerminalSquare, title: "OPHION Intelligence", desc: "An advisory AI interface with honest availability state. It cannot access labs, change scores, or touch evidence." },
              { icon: Users, title: "Talent discovery", desc: "Teams and admins can see real, evidence-backed progress signals when participants choose to share them." },
            ].map((f) => (
              <div key={f.title} className="card p-6">
                <f.icon className="text-accent" size={22} />
                <h3 className="mt-4 font-display text-xl">{f.title}</h3>
                <p className="mt-2 text-sm leading-7 text-muted">{f.desc}</p>
              </div>
            ))}
          </div>
        </section>

        <section id="labs" className="border-y border-line bg-panel/30">
          <div className="mx-auto max-w-7xl px-6 py-20">
            <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
              <div className="max-w-2xl">
                <div className="pill mb-4">Practical lab catalogue</div>
                <h2 className="section-title">Real upstream targets. OPHION training layer.</h2>
                <p className="mt-4 text-muted leading-7">Each application below is a real upstream project. OPHION records source, licence, pinned release, and verification status. Labs can be started only through a verified isolated runner.</p>
              </div>
              <Link href="/login" className="btn">Sign in to access labs <ArrowRight size={15} /></Link>
            </div>
            <div className="mt-10 grid gap-4 lg:grid-cols-2">
              {apps.map((app: any) => (
                <div key={app.id} className="card-hover p-6">
                  <div className="flex items-start justify-between gap-4">
                    <div>
                      <div className="flex items-center gap-2 flex-wrap">
                        <h3 className="font-display text-xl">{app.name}</h3>
                        <span className="pill">{app.difficulty}</span>
                      </div>
                      <p className="mt-2 text-sm text-muted leading-7">{app.description}</p>
                    </div>
                    <span className={`pill ${app.launch_available ? "text-accent border-accent/30" : "text-warn border-warn/30"}`}>{app.launch_available ? "Available" : "Unavailable"}</span>
                  </div>
                  <div className="mt-4 flex flex-wrap gap-2">
                    {(app.categories || []).slice(0, 4).map((c: string) => <span key={c} className="pill">{c}</span>)}
                  </div>
                  <div className="mt-5 grid grid-cols-2 gap-4 text-sm border-t border-line pt-4">
                    <div><div className="text-muted">Upstream</div><div className="mt-1 font-mono text-xs">{app.upstream_repo}</div></div>
                    <div><div className="text-muted">Pinned release</div><div className="mt-1 font-mono text-xs">{app.pinned_release || "—"}</div></div>
                    <div><div className="text-muted">Licence</div><div className="mt-1">{app.license_spdx}</div></div>
                    <div><div className="text-muted">Verification</div><div className="mt-1">{app.source_verification_status?.replaceAll("_", " ")}</div></div>
                  </div>
                  <div className="mt-4 text-xs text-muted leading-6">
                    <span className="text-text">Source:</span> <a className="underline hover:text-accent" href={app.upstream_repo_url} target="_blank" rel="noreferrer">{app.upstream_repo_url}</a>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section id="paths" className="mx-auto max-w-7xl px-6 py-20">
          <div className="grid gap-10 lg:grid-cols-[0.9fr_1.1fr]">
            <div>
              <div className="pill mb-4">Learning paths</div>
              <h2 className="section-title">Specialize with intent.</h2>
              <p className="mt-4 text-muted leading-7">OPHION organises training into role-relevant paths. Every path combines concepts, practical work, and assessments that produce usable evidence.</p>
              <div className="mt-8 space-y-3">
                {["Penetration Testing", "Blue Team / SOC", "Application Security", "API Security", "Cloud Security", "Digital Forensics & IR", "Industrial / OT Security", "GRC & Security Auditing"].map((p) => (
                  <div key={p} className="flex items-center gap-3 text-sm"><span className="h-1.5 w-1.5 rounded-full bg-accent" />{p}</div>
                ))}
              </div>
            </div>
            <div className="card p-8">
              <div className="pill mb-4">How OPHION scores</div>
              <div className="space-y-6">
                {[
                  { title: "Start a real lab", desc: "Launch only happens on a verified isolated runner. The UI shows actual instance state — never a fake 'running' status." },
                  { title: "Do the work", desc: "Follow OPHION-authored objectives against the upstream target. Capture commands, findings, and proof as evidence." },
                  { title: "Submit evidence", desc: "Evidence is stored in the database, hash-recorded, and immutable after submission. Files are quarantined (no scan/execute/render in alpha)." },
                  { title: "Earn verified signal", desc: "Assessments are graded server-side. Practical scoring requires verified evidence/review rules — never just opening a lab." },
                ].map((s, i) => (
                  <div key={s.title} className="flex gap-4">
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-accent/30 text-accent font-mono text-sm">{i + 1}</div>
                    <div><div className="font-medium">{s.title}</div><div className="mt-1 text-sm text-muted leading-7">{s.desc}</div></div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>

        <section id="trust" className="border-t border-line bg-[#0d1217]">
          <div className="mx-auto max-w-7xl px-6 py-20">
            <div className="max-w-2xl">
              <div className="pill mb-4">Trust & safety</div>
              <h2 className="section-title">Deliberately vulnerable targets. Deliberately safe platform.</h2>
            </div>
            <div className="mt-10 grid gap-4 md:grid-cols-3">
              {[
                { icon: Lock, title: "Separated trust domains", desc: "The public OPHION site/API is separate from vulnerable lab execution. Vulnerable apps are never placed in the public app network." },
                { icon: Shield, title: "No public exposure", desc: "No direct public ports to vulnerable targets. No Docker socket, host credentials, or other participants' workspaces exposed to users." },
                { icon: Radar, title: "Honest system state", desc: "The UI reports actual status. If an isolated runner is not verified, labs are shown as unavailable — not 'running'." },
              ].map((c) => (
                <div key={c.title} className="card p-6">
                  <c.icon className="text-accent" size={22} />
                  <h3 className="mt-4 font-display text-lg">{c.title}</h3>
                  <p className="mt-2 text-sm leading-7 text-muted">{c.desc}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section className="border-t border-line">
          <div className="mx-auto max-w-7xl px-6 py-20 flex flex-col md:flex-row md:items-center md:justify-between gap-8">
            <div>
              <h2 className="font-display text-3xl font-semibold">Ready to train with evidence.</h2>
              <p className="mt-2 text-muted">Sign in to the internal alpha and start building a real skills profile.</p>
            </div>
            <Link href="/login" className="btn-primary">Enter OPHION <ArrowRight size={15} /></Link>
          </div>
        </section>
      </main>

      <footer className="border-t border-line px-6 py-8">
        <div className="mx-auto flex max-w-7xl flex-col gap-4 md:flex-row md:items-center md:justify-between text-sm text-muted">
          <div className="flex items-center gap-3"><Shield size={16} className="text-accent" /><span className="font-display tracking-[0.14em] text-text">OPHION</span><span>Practice. Prove. Get Discovered.</span></div>
          <div className="flex gap-5">
            <span>© {new Date().getFullYear()} OPHION</span>
            <a href="#trust" className="hover:text-text">Security</a>
            <a href="https://github.com/juice-shop/juice-shop" className="hover:text-text" target="_blank" rel="noreferrer">Upstream credits</a>
          </div>
        </div>
      </footer>
    </div>
  );
}
