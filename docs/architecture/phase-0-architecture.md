# OPHION Cyber Range — Phase 0 Architecture (Amendment 1)

- Status: Draft — Awaiting Approval. Implementation is not authorized. Amendment 1 base architecture is the parent baseline; **Amendment 2 addendum Approved 2026-12-26**, including all eight A2.12 decisions. No application code has been implemented.
- **Supersedes:** Phase 0 Architecture baseline (Amendment 0).
- **Amendment 2 addendum (Approved 2026-12-26):** `docs/architecture/phase-0-amendment-2-vulnerable-security-testing.md` adds an isolated deliberately vulnerable Security Lab (VSL) and internal Security Testing Programme (STP). Approval is recorded in A2.12.1. It does not alter production requirements; implementation remains gated by review and explicit authorization of the V1 execution plan.
- **V1 execution plan (Draft, not authorized):** `docs/plans/v1-execution-plan.md`.
- **Vulnerable application ecosystem (proposal, awaiting approval; not the internal VSL):** Sections 5.2/5.7/5.8, 3.4, 3.5, 4.2, 7.2, 10.1, 11.2–11.4, 12.2, 13.2–13.3, 15.1/15.5, 17, and 18 add the proposed **Vulnerable Application Registry** (`vulnerable_app_registry`, for future participant-facing OWASP training labs only: Juice Shop, WebGoat/WebWolf, crAPI, and DVWA). It is **not** the internal OPHION VSL scenario registry or STP under Amendment 2. OPHION's own deliberately vulnerable application remains a separate internal-only long-term target under Amendment 2 and is never offered to learners. This is a proposal only; no lab is deployed, provisioned, or functional, and implementation remains unauthorized until approved.
- **Scope:** Learning, realistic practical environments, browser workspace, evidence, automated and human assessment, AI assistance, Prompt Studio, employer access, and verifiable portfolios.
- **Repository state:** architecture and planning documents only; no application code, infrastructure, migrations, or tests exist.
- **Normative language:** “must” is a security or integrity requirement; “should” is a strong default.

## 0. Summary, invariants, and what changed

OPHION must be a **real, interactive practical training platform**, not a documentation site or a dashboard of invented data. Participants perform work against real executable targets running in isolated, disposable lab instances. Every displayed status, score, objective state, progress value, and lab result must come from the backend or infrastructure.

Baseline separation remains: the **control plane** owns identity, content, assessments, evidence metadata, policies, review, audit, and result decisions. The **lab plane** runs disposable environments. The **AI plane** is untrusted for facts and authority: it may explain and suggest, but has no scoring, execution, lab, or trust authority.

### 0.1 Non-negotiable invariants

1. All offensive activity is confined to an instance-scoped, deny-by-default lab network. No route exists from a lab to the internet, LAN, host, metadata service, control plane, database, AI service, model provider, or another participant's lab.
2. A lab instance is disposable and single-owner. Reset destroys and recreates it; state is never reused across candidates or attempts.
3. The browser reaches labs only through a session gateway using single-use, short-lived, bound tickets. There are no published container ports, direct VM addresses, or direct iframe access to targets.
4. Practical environments are real executable systems. Terminal output, browser content, lab health, countdowns, and completion states come from actual processes and infrastructure. No fake terminal output or simulated success.
5. Authoritative scoring is performed only server-side by the Assessment Engine using pinned versions, external observations, and/or locked human rubric reviews. Frontend code and AI models never determine scores.
6. Human judgments are labeled human review; AI output is labeled unverified assistance. Neither is presented as an objective automated check.
7. Evidence is immutable once finalized, stored outside the web root, quarantined and scanned, and accessible only to the owner and explicitly authorized reviewers.
8. Employer visibility requires an explicit, scoped, expiring, revocable candidate grant. There is no default global candidate directory.
9. The AI Agent has no shell, Docker, network-scanning, browser-automation, or scoring tools. It receives only request-scoped, whitelisted context through the control plane and cannot reveal flags, evaluator secrets, or other users' data.
10. All AI assistance during an assessment is recorded, governed by a versioned AI policy, and disclosed according to that policy. Prompt Studio makes real model calls and exposes provider errors; it never fakes model output.
11. Published content, rubrics, and lab templates are immutable versions. No placeholder button, invented metric, static demo row, or unreachable feature is presented as working.

Out of scope for this baseline: commercial pricing, final legal policies, specific cloud/model vendor selection, and implementation code. External/OSINT exercises use simulated or explicitly owned offline assets; the platform does not authorize attacks on real external systems.

### 0.2 Changes from the baseline (Amendment 0)

| Area | What changed |
|---|---|
| System architecture | Added dedicated Assessment Engine, AI Agent Service, Model Gateway, workspace session services, and local model runtime; preserved control-plane/lab separation |
| Practical environments | Added target classes (web, API, intranet, Windows/AD, banking, cloud simulation, OT/SCADA, LLM security), first-party target templates, preflight/readiness, reset/cleanup, evaluation hold |
| Practical workspace | Added remote lab browser, real PTY terminal/desktop streams, objective checklist, evidence drawer, AI panel, live lab state/countdown, and responsive layout |
| Scoring | Added versioned rubrics with eight explicitly defined dimensions — objective completion, vulnerability discovery, technical validation, impact explanation, evidence quality, methodology, remediation, and reporting — plus automated/human/hybrid criteria, evaluator observation bundles, human assessor workflow, lab freeze, detailed breakdowns, history, reproducibility rules |
| Vulnerable application ecosystem (proposal, awaiting approval) | Added a **Vulnerable Application Registry** (`vulnerable_app_registry`) with strengthened upstream verification/publication records (official repo ownership, pinned release + source commit, immutable image digest, SBOM, dependency/image scanning, licence/attribution, reproducibility 3/3, independent publication approval), Orchestrator obligations for untrusted vulnerable application containers, OPHION-owned eight-dimension rubrics, API/lifecycle contracts, threat rows T17–T20, acceptance tests VA-01–VA-19 with traceability, 5/10/25/50-participant planning estimates, and first-target sequencing (Juice Shop → crAPI → WebGoat/WebWolf; DVWA later). Scope is future participant-facing OWASP training labs only; the internal OPHION VSL/STP trust boundary (Amendment 2) is unchanged and never accessible to ordinary learners |
| AI | Added six modes, context broker, versioned AI permissions, provider abstraction (hosted and local), logging/disclosure, and AI threat model |
| Prompt Studio | Added prompt sessions, real multi-model comparison, structured-output validation, formative feedback, and LLM security labs |
| Website | Added required participant/admin pages, route map, backend data sources, design system, honest loading/error/empty rules, accessibility |
| Data, API, tests | Expanded ERD, endpoints, state machines, acceptance tests, and roadmap through production launch |

---

## 1. Detailed system architecture

### 1.1 Architectural style

A **modular-monolith control plane** with separately deployed trust-boundary services:

- One transactional control-plane API owns identity, policy, content, attempts, evidence metadata, AI governance, and review workflow.
- The Assessment Engine, AI Agent Service, and Model Gateway are separate services because each has a distinct authority boundary.
- Lab execution is isolated behind an orchestrator/provider boundary and never shares a network or database with the control plane.
- No GraphQL gateway, extra message broker, or Kubernetes requirement at launch. PostgreSQL outbox/jobs remain the durable work queue until measured scale requires otherwise.

### 1.2 Components

| Component | Technology | Responsibility | Explicitly must not |
|---|---|---|---|
| Web app | Next.js App Router, TypeScript, Tailwind, shadcn/ui | Participant/admin UI, server rendering, BFF forwarding, workspace shell | Enforce authorization, compute scores, hold provider keys, reach lab networks directly, fabricate terminal/status/analytics data |
| Control Plane API | Python FastAPI modular monolith | Identity/sessions, RBAC/ABAC, catalog, participant-facing Vulnerable Application Registry and verification records (never internal VSL/STP), paths, authoring, assessments, attempts, workspace/evidence metadata, AI policy, Prompt Studio metadata, grants, audit | Access Docker/lab hosts, call model providers directly, let AI or client write authoritative results, expose internal VSL/STP |
| Workers | Python entrypoint from API package | Outbox dispatch, evidence promotion, quotas, notifications, cleanup, credential issuance | Parse hostile evidence in the API process; score challenges (owned by Assessment Engine) |
| Lab Orchestrator | Separate Python service/private API | Desired-state VM/network lifecycle through provider adapter for the participant lab plane, signed manifests, pinned vulnerable-app target/Kali workspace components, evaluator/evaluation-hold coordination, TTL/reconciliation | Share the control-plane DB, expose public ingress, accept participant commands, provision or reach internal OPHION VSL/STP |
| Lab Agent | Minimal service inside each lab VM | Start/stop allowlisted containers via local Docker Engine, health reporting, local limits | Expose Docker API, accept workspace-network commands, hold control-plane credentials |
| Workspace session services | Services inside workspace VM | Real PTY, remote browser, remote desktop, allowlisted evidence capture, outbound console tunnel | Provide host/Docker access, arbitrary file copy, or internet egress |
| Session Gateway | Separate service | Validate one-time tickets; splice browser WebSocket/WebRTC streams to the bound workspace console tunnel | Act as a general proxy, reach target VMs, expose raw VNC/RDP ports |
| Evaluator VM | Ephemeral, orchestrator-controlled | Execute pinned external behavioral checks against target/evaluation interfaces | Run in or share the workspace network; contain participant access |
| Assessment Engine | Dedicated Python service, private control-plane zone | Claim finalized evaluation jobs, run deterministic checks via evaluator observations, apply pinned rubric, aggregate with human scores, record immutable results | Have public ingress, call AI/model providers, accept client scores, let AI/assessor overwrite automated results |
| AI Agent Service | Separate Python service, private | Enforce modes/policies, assemble scoped context through API, manage conversations, stream responses, label output, log assistance | Directly query domain DB, execute tools/shell/scan/browser, access labs, read flags/evaluator configs, or alter scores/evidence |
| Model Gateway | Separate service, egress-controlled | Sole holder of provider credentials; allowlisted adapters for hosted and local models; bounded completion/streaming and structured-output calls | Expose keys, fetch arbitrary URLs, run tools, persist conversation content, or allow silent provider downgrade |
| Local model runtime | Self-hosted inference (e.g., vLLM-class) in private AI zone | Serve pinned local models for privacy-sensitive assistance and graded LLM labs | Receive traffic from labs or Internet; use unpinned mutable model tags |
| Data plane | PostgreSQL, Redis, S3-compatible storage, KMS/secrets manager | Authoritative state, rate limits/cache, evidence/encrypted transcripts, keys | Be reachable from any lab, AI runtime, or model provider |

Docker runs **inside** lab VMs to operate approved target/service containers. The microVM/VM boundary, not Docker, separates untrusted participants from other tenants and infrastructure.

### 1.3 Trust zones and data flow

```text
Browser
  ├─ HTTPS ─► Edge (TLS/WAF/rate limits) ─► Next.js ─► FastAPI ─► PostgreSQL / Redis / Object storage / KMS
  │                                                     ├─► Workers
  │                                                     ├─► Assessment Engine ─► Orchestrator ─► Evaluator VM ─► Target VMs
  │                                                     ├─► AI Agent Service ─► Context API (internal)
  │                                                     │        └─► Model Gateway ─► Hosted provider / local model runtime
  │                                                     ├─► Prompt Studio module ─► AI Agent Service / Model Gateway
  │                                                     └─► Orchestrator (provision/terminate/evaluate, private mTLS)
  └─ WSS/WebRTC with ticket ─► Session Gateway ─┄ outbound tunnel ┄► Workspace VM (PTY / remote browser / desktop)
                                                                         │
                                                                         └─ exercise network ─► Target VM(s) [declared ports only]
```

No arrow exists from labs, AI Agent, or model providers to the control-plane database or orchestrator. Only the trusted Assessment Engine and API workers call the orchestrator through private authenticated interfaces. The participant-facing vulnerable-application lab plane uses this same per-attempt target/workspace boundary in a separate participant lab-plane account/VPC (Section 5.8). The internal OPHION VSL and STP (Amendment 2) are a separate trust domain and do not appear in this public-OPHION data-flow diagram: no arrow, route, peering, identity mapping, DNS, TLS trust, token, or console connects them to Production OPHION, Development/staging, or participant labs; ordinary learners and public roles have no access to internal VSL/STP.

### 1.4 Key flows

- **Ordinary request:** Browser → edge → Next.js/FastAPI. FastAPI is authoritative for identity, policy, and state. Next.js never asserts identity through trusted headers.
- **Catalog/learning:** Published catalog, learning paths, vulnerability library, rubrics, and availability come from the database. Progress derives only from finalized evaluation results, never self-checked UI.
- **Lab start:** API checks attempt ownership, template/target availability, quota, and policy in a transaction; enqueues an idempotent command; orchestrator provisions from a signed immutable manifest. The API exposes real `provisioning`/`configuring`/`health_checking` states.
- **Workspace interaction:** API issues a ticket bound to user, session, attempt, lab instance, stream kind (terminal/browser/desktop), and origin. Gateway validates and consumes it atomically, then tunnels the real stream from the workspace VM.
- **Submission/evaluation:** Candidate finalizes a locked evidence submission; API revokes console tickets, freezes the lab into `evaluation_hold`, and enqueues an evaluation. Assessment Engine obtains an evaluator observation bundle, computes automated criteria, and waits for required human criteria before a final score exists.
- **AI chat:** Browser calls the API; API enforces session, mode, AI policy, phase, quotas, and records the interaction. AI Agent Service receives a scoped delegated token, fetches whitelisted context from the internal Context API, calls Model Gateway, streams output back through the API, and reports completion metadata. Prompt/response content is stored encrypted with retention limits.
- **Prompt Studio:** Browser calls the API; the Prompt Studio module validates prompt/schema/model allowlist and quotas, then invokes the shared Model Gateway through the AI service path with no tools enabled. Real outputs, latency, usage, and validation errors are stored and displayed.
- **Evidence:** Uploads/captures enter quarantine; scanning/promotion is asynchronous; finalized/locked submissions are immutable; no file is served inline from the evidence origin.

### 1.5 Architectural decisions (ADR summary)

| ID | Decision | Rationale / consequence |
|---|---|---|
| ADR-001 | Modular-monolith control plane | Strong consistency for identity, attempts, evidence, review; service boundaries enforced in review. Not microservices by default |
| ADR-002 | Opaque server-side browser sessions | Immediate revocation and step-up; no browser-stored bearer tokens. Rejected long-lived browser JWTs/localStorage |
| ADR-003 | PostgreSQL source of truth + durable jobs; Redis for rate limits/cache | Transactional outbox, idempotent `FOR UPDATE SKIP LOCKED` workers; no extra broker until measured need |
| ADR-004 | MicroVM/VM tenant boundary, Docker inside; workspace/target separated | Shared-kernel Docker is insufficient for hostile code. Higher cost accepted; prebuilt images/quotas mitigate |
| ADR-005 | Ticket-based gateway; remote lab browser/terminal streamed from workspace VM | No published ports or direct iframe/network access; gateway is a focused security component |
| ADR-006 | Dedicated Assessment Engine; immutable pinned rubric versions | Deterministic scoring and auditability; live lab is frozen during evaluation; AI has no path into scoring |
| ADR-007 | Automated, human, and hybrid criteria are distinct | Objective checks and expert judgment are both needed; never disguise one as the other |
| ADR-008 | Evidence quarantine + scan + promotion; immutable locks | Prevents malware delivery/parser exposure; one clean evidence version per submission |
| ADR-009 | AI Agent is tool-less; context broker + model gateway | Prompt injection cannot become shell/Docker/scan/score action; only gateway has provider egress/keys |
| ADR-010 | AI assistance is versioned-policy-bound and recorded in assessments | Enforces assessment rules, disclosure, privacy, and post-hoc review; AI output is unverified advice |
| ADR-011 | Prompt Studio uses real provider calls with tools disabled; graded LLM labs use pinned local models | Honest outputs; trustworthy repeatable LLM-security evaluation where observable ledgers exist |
| ADR-012 | Candidate-controlled employer grants; signed verifiable credentials | Talent discovery without default exposure; third parties can verify scores via issuer signature |
| ADR-013 | No production mock data; explicit loading/error/empty states | Product integrity: features are absent or truthful until their backend exists |

---

## 2. Repository and folder structure

One repository with independent JS and Python toolchains (`pnpm` workspaces; `uv`/`pyproject.toml`). TypeScript API types are generated from FastAPI OpenAPI and never hand-maintained.

```text
ophion/
├── apps/
│   ├── web/                              # Next.js App Router
│   │   ├── src/app/
│   │   │   ├── (participant)/            # dashboard, sectors, careers, paths, vulnerabilities,
│   │   │   │                             # catalog, workspace, AI, prompt studio, results, portfolio, leaderboards
│   │   │   ├── (admin)/admin/            # authoring, templates, vulnerabilities, rubrics, AI policy,
│   │   │   │                             # participants, employers, analytics, audit
│   │   │   ├── (assessor)/assessor/      # human review queue and rubric scoring
│   │   │   └── api/                      # BFF forwarding only where required
│   │   ├── src/features/                 # catalog, learning, workspace, evidence, results, ai, prompt-studio, portfolio, admin
│   │   ├── src/components/               # shell, data-display, states, workspace, design-system primitives
│   │   ├── src/lib/                      # API client, session forwarding, stream clients
│   │   └── e2e/                          # Playwright page/flow tests
│   └── api/                              # FastAPI control plane
│       ├── ophion_api/
│       │   ├── main.py
│       │   ├── core/                     # config, DB, sessions, authz, audit, errors, logging, idempotency
│       │   ├── modules/
│       │   │   ├── identity/             # users, sessions, MFA, orgs, roles
│       │   │   ├── catalog/              # domains, skills, challenges, objectives, hints, vulnerabilities, templates metadata
│       │   │   ├── learning/             # career paths, learning paths, enrollments, progress
│       │   │   ├── rubrics/              # rubrics, criteria, evaluation check metadata
│       │   │   ├── assessments/          # assessments, versions, assignments, attempts
│       │   │   ├── labs/                 # lab lifecycle, workspace tickets, orchestrator client, resets
│       │   │   ├── evidence/             # submissions, files, captures, quarantine links, manifest hashing
│       │   │   ├── evaluation/           # evaluation run workflow, human review, results, credentials
│       │   │   ├── ai/                   # AI policy, conversations, interactions, model catalog, context broker
│       │   │   ├── prompt_studio/        # prompts, runs, comparisons, structured validation, formative feedback
│       │   │   ├── employers/            # org assessments, grants, review notes
│       │   │   ├── portfolio/            # verified credentials, public verification, share links
│       │   │   ├── leaderboards/         # opt-in standings from finalized runs
│       │   │   └── audit/                # append-only audit, outbox, admin analytics queries
│       │   ├── workers/                  # outbox, scans, cleanup, notifications (not scoring)
│       │   └── migrations/               # Alembic
│       └── tests/                        # unit, integration, contract, authorization matrix
├── services/
│   ├── orchestrator/                     # lab lifecycle service; own store/config
│   ├── lab-agent/                        # runs inside lab VM; local Docker lifecycle only
│   ├── workspace-session/                # PTY, remote browser/desktop, allowlisted capture; runs in workspace VM
│   ├── lab-gateway/                      # ticket validation and stream tunneling
│   ├── evaluator/                        # probe/check runner baked into ephemeral evaluator VM
│   ├── assessment-engine/                # deterministic scoring, rubric aggregation, observation processing
│   ├── ai-agent/                         # modes, policy enforcement, context broker client, interaction orchestration
│   └── model-gateway/                    # provider adapters, model allowlist, credentials, egress boundary
├── packages/
│   ├── ui/                               # shared shadcn/ui-based primitives
│   ├── api-types/                        # generated OpenAPI client/types
│   ├── stream-protocol/                  # versioned console stream message schemas if shared
│   └── config/                           # eslint, tsconfig, tailwind presets
├── labs/
│   ├── targets/
│   │   ├── web/                          # first-party vulnerable web apps (e-commerce, intranet portal)
│   │   ├── api/                          # vulnerable REST APIs and seeded data
│   │   ├── linux/                        # Linux server targets (sshd/systemd/cron/services, hardening labs)
│   │   ├── banking/                      # simulated banking app, ledger, payment mock
│   │   ├── windows/                      # Windows/AD golden images, domain build, seeded accounts
│   │   ├── cloud/                        # private cloud/IAM/storage/metadata simulators
│   │   ├── ot/                           # PLC/RTU/historian/SCADA simulators (OpenPLC-class)
│   │   └── llm/                          # vulnerable LLM apps with mock tools and canary secrets
│   ├── images/                           # Dockerfiles/build manifests, digests, SBOMs
│   ├── templates/                        # allowlisted topologies, port matrices, limits, TTLs, preflight/health checks
│   ├── checks/                           # versioned external checks and observation schemas
│   ├── probes/                           # isolation negative-test probes
│   └── fixtures/                         # deterministic test evidence, target seeds, evaluator fixtures
├── tests/                                # cross-service system acceptance suites
│   ├── acceptance/                       # workspace, website, data-honesty, scoring E2E
│   ├── isolation/                        # lab network/VM negative probes and cleanup
│   ├── ai-redteam/                       # prompt injection, secret canary, cross-user tests
│   └── reproducibility/                  # scoring golden/replay tests
├── infra/
│   ├── compose/                          # local non-lab stack; explicit dev-only lab profile
│   ├── iac/                              # cloud/network/KMS/object storage/model runtime definitions
│   ├── ci/                               # SBOM/signing/scanning gates
│   ├── model-runtime/                    # local inference deployment (no public ingress)
│   └── observability/                    # dashboards, alerts, log-redaction rules
├── docs/
│   ├── architecture/
│   ├── adr/
│   ├── threat-model/
│   ├── ai-policy/                        # system prompts, mode policy, evaluation notices
│   ├── rubrics/                          # rubric authoring standards and examples
│   └── runbooks/
└── scripts/
```

Rules: modules own their tables/services and communicate through explicit interfaces; AI services never import control-plane DB models, orchestrator clients, or scoring code; Model Gateway is the only component with provider credentials/egress; lab templates, target images, checks, rubrics, AI policies, and system prompts require CODEOWNERS review and versioning.

---

## 3. Database entity relationship design

PostgreSQL is authoritative. Conventions: UUID primary keys (UUIDv7 where available), `timestamptz`, snake_case, enforced foreign keys/check constraints, partial unique indexes for “one active X.” Published content, rubrics, policies, finalized evidence, and final scores are immutable; changes create new versions/runs. Audit and outbox writes share the business transaction.

### 3.1 Platform, practical lab, evidence, and evaluation ERD

```mermaid
erDiagram
  USERS ||--o{ USER_GLOBAL_ROLES : holds
  USERS ||--o{ ORG_MEMBERSHIPS : joins
  ORGANIZATIONS ||--o{ ORG_MEMBERSHIPS : has
  USERS ||--o{ SESSIONS : has
  USERS ||--o{ MFA_CREDENTIALS : registers
  USERS ||--o{ ACCESS_GRANTS : grants
  ORGANIZATIONS ||--o{ ACCESS_GRANTS : receives
  USERS ||--o{ LEADERBOARD_OPT_INS : opts_into
  USERS ||--o{ LEARNING_PATH_ENROLLMENTS : enrolls
  LEARNING_PATHS ||--o{ LEARNING_PATH_ENROLLMENTS : enrolled_in

  DOMAINS ||--o{ CHALLENGES : contains
  DOMAINS ||--o{ VULNERABILITY_ENTRIES : categorizes
  DOMAINS ||--o{ LAB_TEMPLATES : owns
  DOMAINS ||--o{ CAREER_PATHS : organizes
  CAREER_PATHS ||--o{ CAREER_PATH_SKILLS : targets
  SKILLS ||--o{ CAREER_PATH_SKILLS : required
  LEARNING_PATHS ||--o{ LEARNING_PATH_STEPS : has
  CHALLENGES ||--o{ CHALLENGE_VERSIONS : versions
  CHALLENGE_VERSIONS ||--o{ CHALLENGE_OBJECTIVES : defines
  CHALLENGE_VERSIONS ||--o{ CHALLENGE_HINTS : provides
  CHALLENGE_VERSIONS ||--o{ CHALLENGE_VERSION_SKILLS : targets
  SKILLS ||--o{ CHALLENGE_VERSION_SKILLS : mapped
  CHALLENGE_VERSIONS ||--o{ CHALLENGE_VULNERABILITIES : maps
  VULNERABILITY_ENTRIES ||--o{ CHALLENGE_VULNERABILITIES : mapped
  CHALLENGE_VERSIONS ||--o{ LEARNING_PATH_STEPS : selected
  RUBRIC_VERSIONS ||--o{ CHALLENGE_VERSIONS : evaluates
  LAB_TEMPLATES ||--o{ LAB_TEMPLATE_VERSIONS : versions
  LAB_TEMPLATE_VERSIONS ||--o{ CHALLENGE_VERSIONS : runs
  CHALLENGE_VERSIONS ||--o{ CHALLENGE_VERSION_PUBLICATION_GATES : gated_by

  RUBRICS ||--o{ RUBRIC_VERSIONS : versions
  RUBRIC_VERSIONS ||--o{ RUBRIC_CRITERIA : contains
  RUBRIC_CRITERIA ||--o{ EVALUATION_CHECKS : verified_by
  CHALLENGE_OBJECTIVES ||--o{ EVALUATION_CHECKS : addressed_by

  ASSESSMENTS ||--o{ ASSESSMENT_VERSIONS : versions
  ASSESSMENT_VERSIONS ||--o{ ASSESSMENT_VERSION_ITEMS : includes
  CHALLENGE_VERSIONS ||--o{ ASSESSMENT_VERSION_ITEMS : selected
  ASSESSMENT_VERSIONS ||--o{ ASSESSMENT_ASSIGNMENTS : assigned
  ASSESSMENT_ASSIGNMENTS ||--o{ ASSESSMENT_ATTEMPTS : produces
  USERS ||--o{ ASSESSMENT_ATTEMPTS : takes
  ASSESSMENT_ATTEMPTS ||--o{ CHALLENGE_ATTEMPTS : groups
  CHALLENGE_VERSIONS ||--o{ CHALLENGE_ATTEMPTS : attempted
  USERS ||--o{ CHALLENGE_ATTEMPTS : owns
  ASSESSMENT_ATTEMPTS ||--o{ ACCESS_GRANTS : scoped_to

  CHALLENGE_ATTEMPTS ||--o| LAB_INSTANCES : runs
  LAB_TEMPLATE_VERSIONS ||--o{ LAB_INSTANCES : instantiated
  LAB_INSTANCES ||--o{ LAB_COMPONENTS : contains
  LAB_INSTANCES ||--o{ CONSOLE_SESSIONS : exposes
  LAB_INSTANCES ||--o{ CONSOLE_TICKETS : authorizes
  CHALLENGE_ATTEMPTS ||--o{ EVIDENCE_SUBMISSIONS : receives
  EVIDENCE_SUBMISSIONS ||--o{ EVIDENCE_FILES : contains
  EVIDENCE_SUBMISSIONS ||--o{ EVIDENCE_LINKS : asserts
  EVIDENCE_FILES ||--o{ EVIDENCE_LINKS : referenced_by
  CHALLENGE_OBJECTIVES ||--o{ EVIDENCE_LINKS : targeted_by

  CHALLENGE_ATTEMPTS ||--o{ EVALUATION_RUNS : evaluated_by
  EVIDENCE_SUBMISSIONS ||--o{ EVALUATION_RUNS : input_to
  RUBRIC_VERSIONS ||--o{ EVALUATION_RUNS : governs
  EVALUATION_RUNS ||--o{ AUTOMATED_CHECK_RESULTS : records
  EVALUATION_CHECKS ||--o{ AUTOMATED_CHECK_RESULTS : produces
  EVALUATION_RUNS ||--o{ HUMAN_REVIEWS : requires
  USERS ||--o{ HUMAN_REVIEWS : conducts
  HUMAN_REVIEWS ||--o{ HUMAN_CRITERION_SCORES : scores
  RUBRIC_CRITERIA ||--o{ HUMAN_CRITERION_SCORES : graded_as
  EVALUATION_RUNS ||--o{ CRITERION_SCORES : aggregates
  RUBRIC_CRITERIA ||--o{ CRITERION_SCORES : applies_to
  ASSESSMENT_ATTEMPTS ||--o{ ASSESSMENT_SCORE_SNAPSHOTS : finalizes
  ASSESSMENT_SCORE_SNAPSHOTS ||--o{ ASSESSMENT_SCORE_ITEMS : contains
  EVALUATION_RUNS ||--o{ ASSESSMENT_SCORE_ITEMS : included_as
  EVALUATION_RUNS ||--o| VERIFIED_CREDENTIALS : certifies
  ASSESSMENT_SCORE_SNAPSHOTS ||--o| VERIFIED_CREDENTIALS : certifies
  USERS ||--o{ AUDIT_EVENTS : acts
```

### 3.2 AI Agent and Prompt Studio ERD

```mermaid
erDiagram
  USERS ||--o{ AI_CONVERSATIONS : owns
  USERS ||--o{ AI_INTERACTIONS : initiates
  AI_POLICIES ||--o{ AI_POLICY_VERSIONS : versions
  AI_POLICY_VERSIONS ||--o{ AI_CONVERSATIONS : governs
  AI_POLICY_VERSIONS ||--o{ AI_INTERACTIONS : governs
  CHALLENGE_ATTEMPTS ||--o{ AI_CONVERSATIONS : scopes_context
  CHALLENGE_VERSIONS ||--o{ CHALLENGE_HINTS : provides
  AI_CONVERSATIONS ||--o{ AI_INTERACTIONS : contains
  MODEL_ENDPOINTS ||--o{ AI_INTERACTIONS : serves
  MODEL_ENDPOINTS ||--o{ PROMPT_RUNS : executes

  USERS ||--o{ PROMPT_STUDIO_SESSIONS : owns
  CHALLENGE_ATTEMPTS ||--o{ PROMPT_STUDIO_SESSIONS : links
  PROMPT_STUDIO_SESSIONS ||--o{ PROMPT_VERSIONS : contains
  PROMPT_VERSIONS ||--o{ PROMPT_RUNS : executed_as
  PROMPT_STUDIO_SESSIONS ||--o{ PROMPT_COMPARISONS : creates
  PROMPT_COMPARISONS ||--o{ PROMPT_COMPARISON_RUNS : includes
  PROMPT_RUNS ||--o{ PROMPT_COMPARISON_RUNS : included
  PROMPT_VERSIONS ||--o{ PROMPT_QUALITY_FEEDBACK : receives
  AI_POLICY_VERSIONS ||--o{ ASSESSMENT_VERSIONS : restricts_ai
  AI_POLICY_VERSIONS ||--o{ CHALLENGE_VERSIONS : default_ai_policy
```

### 3.3 Identity, organizations, learning, and consent

| Table | Essential fields / constraints |
|---|---|
| `users` | `id`, normalized unique `email`, `password_hash` (Argon2id), `status` (`pending_verification`, `active`, `suspended`, `deletion_pending`), `email_verified_at`, `mfa_required`, timestamps |
| `user_global_roles` | `(user_id, role)` PK; roles: `learner`, `content_author`, `content_approver`, `lab_operator`, `assessor`, `security_admin`, `auditor`; `granted_by`, `granted_at` |
| `organizations`, `org_memberships` | Employer tenant; `(organization_id, user_id)` unique; roles `org_owner`, `org_admin`, `reviewer`, `status` |
| `sessions`, `mfa_credentials`, `recovery_codes`, `one_time_tokens` | As in baseline; opaque session hashes, WebAuthn/TOTP, hashed single-use recovery/verification/reset tokens, expiries/revocation |
| `access_grants` | `candidate_id`, `organization_id`, optional `assessment_attempt_id`, `scope` JSON, `expires_at`, `revoked_at`, `created_by`; candidate-initiated, no wildcard |
| `portfolio_share_links` | `candidate_id`, `token_hash`, `expires_at`, `revoked_at`, optional passcode hash |
| `leaderboard_opt_ins` | `(user_id, scope)` unique; `scope` (`practice` or domain), `display_name`, `opted_in_at`, `revoked_at`; standings derived only from final, non-void runs |
| `domains` | `id`, `slug` (`offensive`, `defensive`, `ot`), `name`; the three initial divisions/sectors; LLM security is a cross-cutting vulnerability/check category and can appear under Offensive or Defensive challenges |
| `skills` | `id`, `domain_id`, slug/name unique per domain |
| `career_paths`, `career_path_skills` | `career_paths` (slug, title, summary, status, content version); skills mapped with `order`/`target_level` |
| `learning_paths`, `learning_path_steps` | Versioned curated path; steps reference published `challenge_version_id` with `order`, `required`; progress is derived, not user-set |
| `learning_path_enrollments` | `(user_id, learning_path_id)` unique; `status`, timestamps; completion calculated only from final scored attempts of required steps |

### 3.4 Catalog, vulnerabilities, rubrics, and assessments

| Table | Essential fields / constraints |
|---|---|
| `vulnerability_entries` | `id`, `slug` unique, `domain_id`, `category` (e.g., web, API, AD, cloud, OT, LLM), `title`, `summary`, `content_json`, `cwe_refs`, `owasp_refs`, `status`, `content_version`, `created_by`, `approved_by`, `published_at`; immutable published versions (new row/version on change) |
| `challenges` | `id`, `domain_id`, `slug` unique, `status`, `current_published_version_id` nullable |
| `challenge_versions` | `challenge_id`, `version`, `title`, `summary`, `difficulty`, `lab_template_version_id`, `rubric_version_id`, `instructions`, `scenario`, `evidence_policy`, `allowed_tools`, `status` (`draft`, `in_review`, `published`, `retired`), `created_by`, `approved_by`, `published_at`; unique `(challenge_id, version)`; self-approval denied; immutable published |
| `challenge_version_publication_gates` | `challenge_version_id`, `git_revision`, `isolation_suite_version`, `e2e_run_ref`, `template_digest`, `rubric_hash`, `passed_at`, `approved_by`; required before publication |
| `challenge_objectives` | `id`, `challenge_version_id`, `key`, `title`, `description`, `order`, `evidence_requirements` JSON; user-facing objectives; unique `(challenge_version_id, key)` |
| `challenge_hints` | `id`, `challenge_version_id`, `tier`, `text`, `mode_visibility`, `order`; progressive hint ladder; hidden from AI context until released under policy |
| `challenge_version_skills`, `challenge_vulnerabilities` | Join tables mapping published versions to skills and `vulnerability_entries` |
| `lab_templates`, `lab_template_versions` | Template identity/domain; version includes `target_class` (`web`, `api`, `linux_server`, `intranet`, `windows_ad`, `banking`, `cloud_sim`, `ot_scada`, `llm_app`, `vulnerable_app`), `spec_ref`, `image_or_ami_digests` (required), `topology`, `capabilities`, `limits` (CPU/memory/PID/disk/TTL), `network_policy`, `console_kinds`, `healthchecks`, `preflight_checks`, `evaluator_profile_digest`, `bundle_sha256`, `signature`, `status`; published immutable |
| `vulnerable_app_registry` | Immutable versioned **participant-facing Vulnerable Application Registry** entry for an intentionally vulnerable upstream training application (NOT the internal VSL scenario catalog or STP; see §5.8/§18.1): `id`, `slug`, `version` (unique `(slug, version)`), `application_name`, `description`, `official_upstream_repo` URL, `upstream_owner`, `upstream_owner_verified` boolean, `upstream_owner_evidence_ref`, `maintenance_status` (`active`, `maintained`, `stale`, `unmaintained`), `pinned_release_version`, `pinned_source_commit` (full commit SHA; branch or mutable tag alone not accepted), `container_image_or_vm_image`, `image_digest` (immutable sha256 digest required; mutable tag is display-only metadata), `sbom_format`, `sbom_sha256`, `sbom_ref`, `dependency_scan_status` (`pending_verification`, `passed`, `passed_with_approved_exceptions`, `failed`), `dependency_scan_ref`, `image_scan_status` (`pending_verification`, `passed`, `passed_with_approved_exceptions`, `failed`), `image_scan_ref`, `licence_spdx`, `licence_text_ref`, `attribution_text`, `licence_verified` boolean, `technology_stack` JSON, `vulnerability_categories` JSON (OWASP Top 10 / CWE references), `difficulty` (`beginner`, `intermediate`, `advanced`), `required_cpu`, `required_ram_mb`, `required_storage_mb`, `network_requirements` JSON (assigned lab network only; declared target ports; no Internet/LAN/metadata/PROD/DEV-STG/internal-VSL/STP/control-plane egress), `deployment_config` JSON (template ref, env, seed/reset), `cleanup_config` JSON (destroy target, Kali workspace, volumes, networks, secrets, snapshots), `healthcheck_config` JSON, `security_restrictions` JSON, `reproducibility_evidence_ref`, `registry_status` (`draft`, `verified`, `active`, `suspended`, `retired`), `created_by`, `verified_by` (distinct from creator), `approved_by` (independent publication approver distinct from creator and `verified_by`), `approved_at`, `published_at`, `last_verified_at`, `retired_at`; content fields immutable once `active`; changes create a new `(slug, version)` record starting `draft`; unverified fields are `pending_verification`, never fabricated; only a current passing verification + independent approval permits `active`; no entry claims deployed/functional status until its acceptance tests pass |
| `vulnerable_app_registry_verifications` | Append-only verification and independent publication-approval history for a registry entry: `id`, `registry_entry_id`, `checklist_version`, `verified_at`, `verified_by` (≠ entry creator), `outcome` (`pass`, `fail`), `upstream_repo_owner_checked`, `official_upstream_repo_checked`, `pinned_release_checked`, `pinned_source_commit_checked`, `image_digest_checked`, `sbom_checked`, `dependency_scan_checked`, `image_scan_checked`, `licence_checked`, `attribution_checked`, `deployment_instructions_checked`, `reproducibility_runs_passed` (integer, required 3 of 3), `reproducibility_test_ref`, `evidence_ref` JSON, `notes`, `independent_approver_id` (≠ creator and ≠ `verified_by`), `approved_at`; every check must pass against the same pinned release/commit/digest/SBOM; any version, commit, digest, SBOM, licence or scan change invalidates the record and requires a new version/re-verification; `active` entries require a current passing record, and failure/expiry moves the entry to `suspended` (launch denied) until a new passing record exists |
| `rubrics`, `rubric_versions` | Rubric identity and immutable version; `status`, `pass_policy` JSON, `created_by`, `approved_by` (distinct from creator), `published_at`; immutable once published |
| `rubric_criteria` | `id`, `rubric_version_id`, `key`, `dimension` (`objective_completion`, `vulnerability_discovery`, `technical_validation`, `impact_explanation`, `evidence_quality`, `methodology`, `remediation`, `reporting`), `title`, `description`, `max_points`, `weight`, `evaluation_mode` (`automated`, `human`, `hybrid`), `automated_weight`, `human_weight` (sum = 1 for hybrid), `required`, `order`; unique `(rubric_version_id, key)` |
| `evaluation_checks` | `id`, `rubric_criterion_id`, `challenge_version_id`, `objective_id` nullable, `key`, `kind` (`external_behavior`, `flag_validation`, `artifact_validation`, `retest`), `config` (secret refs/KMS refs only), `weight`, `timeout_seconds`, `evaluator_profile_digest`, `order`; unique `(challenge_version_id, key)`; immutable once rubric published |
| `assessments`, `assessment_versions` | Assessment identity/org; version includes instructions, duration, pass policy, `ai_policy_version_id` nullable, `created_by`, `approved_by`, `status`, `published_at`; immutable published |
| `assessment_version_items`, `assessment_assignments` | Item maps version to challenge version with order/weight/required; assignments hold candidate invite/org/timing/status; access honors state |

### 3.5 Attempts, labs, workspace, and evidence

| Table | Essential fields / constraints |
|---|---|
| `assessment_attempts` | `assessment_version_id`, `assignment_id` nullable, `candidate_id`, `status`, `started_at`, `expires_at`, `submitted_at`, `final_score_snapshot_id` nullable, `scoring_status`; no score without final snapshot |
| `challenge_attempts` | `assessment_attempt_id` nullable, `candidate_id`, `challenge_version_id`, `status` (`created`, `lab_pending`, `lab_ready`, `submitted`, `evaluating`, `awaiting_human_review`, `scored`, `void`), timestamps; at most one non-terminal attempt per context; current submission/run references |
| `lab_instances` | `challenge_attempt_id` unique, `lab_template_version_id`, `owner_candidate_id`, `vulnerable_app_registry_entry_id` nullable FK (pinned registry entry/version; required when target class is `vulnerable_app`), `status` (`requested`, `provisioning`, `configuring`, `health_checking`, `ready`, `degraded`, `evaluation_hold`, `evaluating`, `terminating`, `destroyed`, `failed`), opaque provider ref, `created_at`, `ready_at`, `expires_at`, `frozen_at`, `evaluation_expires_at`, `destroyed_at`, `failure_code`; exactly one live `lab_instance` per attempt (partial unique index over non-terminal statuses) and it is the sole per-attempt isolation boundary containing the Kali/workspace and target components; canonical transitions in §11.4 |
| `lab_components` | `lab_instance_id`, `template_component_key`, `kind` (`workspace_vm`, `target_vm`, `service`, `evaluator_vm`), `role` (`workspace_kali`, `target_vulnerable_app`, `support_service`, `evaluator`), `registry_entry_id` nullable FK (pinned `vulnerable_app_registry` version for `target_vulnerable_app` only), `image_digest`, `status`, `health`, `last_heartbeat_at`, `started_at`; unique `(lab_instance_id, template_component_key)`; no public addresses stored/shown |
| `lab_instance_events` | `lab_instance_id`, `event_kind` (`lifecycle`, `deployment`, `health`, `security`, `access_denied`, `limit`, `cleanup`), transition, `occurred_at`, actor/request ref nullable, redacted `detail`; append-only lifecycle/deployment/security history; supports real status/history UI |
| `console_tickets` | `id`, `lab_instance_id`, `attempt_id`, `user_id`, `session_id`, `origin_hash`, `stream_kind` (`terminal`, `browser`, `desktop`), `token_hash` unique, `expires_at`, `consumed_at`, `revoked_at`; single use, ≤ 60 seconds, bound to user/session/attempt/lab/stream/origin; atomic consume; expired, revoked, consumed or mismatched tickets are rejected fail-closed |
| `console_sessions` | `id`, `lab_instance_id`, `user_id`, `stream_kind`, `status` (`connecting`, `active`, `disconnected`, `revoked`, `expired`, `ended`), `started_at`, `connected_at`, `ended_at`, `end_reason`; metadata only; gateway emits lifecycle events; expiry/reset/destroy/evaluation hold closes sessions and blocks reconnect |
| `evidence_submissions` | `id`, `challenge_attempt_id`, `version`, `submitted_by`, `narrative_md`, `ai_assistance_disclosure` JSON, `status` (`draft`, `submitted`, `locked`, `superseded`), `manifest_sha256`, `submitted_at`, `locked_at`; unique `(challenge_attempt_id, version)`; locked content immutable |
| `evidence_files` | `submission_id`, `kind`, `source` (`device_upload`, `workspace_capture`, `workspace_export`), `original_name`, `object_key` unique, declared/detected MIME, `size_bytes`, `sha256`, `scan_status` (`quarantine`, `scanning`, `clean`, `rejected`), `scan_detail`, `capture_metadata` JSON, timestamps; blobs never in PostgreSQL; captured files include session ID/time/hash provenance |
| `evidence_links` | `submission_id`, `evidence_file_id` nullable, `objective_id` nullable, `rubric_criterion_id` nullable, `finding_id` nullable FK to `attempt_findings`, `note`; candidate assertion mapping evidence to an objective/criterion/finding; never shown as verified |
| `attempt_findings` | Participant finding within an evidence submission version: `id`, `challenge_attempt_id`, `evidence_submission_id`, `title`, `description_md`, `affected_component_key`, `affected_target` (registry slug/component only; no internal addresses), `status` (`draft`, `locked`, `superseded`), timestamps; mutable only while draft; immutable once submission locks; assessed through existing rubric/evidence pipeline, never a separate score |
| `hint_releases` | `id`, `challenge_attempt_id`, `challenge_hint_id`, `tier`, `requested_via` (`workspace`, `ai`), `policy_version_id`, `released_by`, `released_at`; unique `(challenge_attempt_id, challenge_hint_id)`; policy/tier/budget enforced server-side; append-only; hint text comes only from published `challenge_hints`, never model-generated authoritative hints |
| `artifact_references` | Optional structured link from an `evidence_links` row to extracted text/metadata stored in a safe derived-evidence record; not a replacement for original evidence |

### 3.6 Evaluation, human review, and assessment results

| Table | Essential fields / constraints |
|---|---|
| `evaluation_runs` | `challenge_attempt_id`, `evidence_submission_id`, `rubric_version_id`, `lab_instance_id` nullable, `engine_version`, `evaluator_profile_digest`, `policy_hash`, `status` (`queued`, `lab_checks`, `awaiting_human_review`, `final`, `infrastructure_failed`, `void`), `automation_status`, `human_status`, `total_points`, `max_points`, `grade`, `started_at`, `finalized_at`, `failure_code`; all inputs pinned; reruns/regrades create new rows |
| `automated_check_results` | `evaluation_run_id`, `evaluation_check_id`, `outcome` (`pass`, `fail`, `error`, `not_applicable`), `raw_value` JSON, `observation_sha256`, `evidence_ref` JSON, `started_at`, `finished_at`; unique `(evaluation_run_id, evaluation_check_id)`; append-only, worker-only writes |
| `human_reviews` | `evaluation_run_id`, `assessor_id`, `status` (`assigned`, `in_progress`, `submitted`, `locked`, `recused`), `conflict_attested_at`, `assigned_at`, `submitted_at`, `locked_at`, overall note; MFA/step-up required; assessor cannot alter automated results |
| `human_criterion_scores` | `human_review_id`, `rubric_criterion_id`, `points`, `rationale`, `evidence_refs` JSON; unique per review/criterion; locked on review submission; assessor may be required blind to automated totals per policy |
| `criterion_scores` | `evaluation_run_id`, `rubric_criterion_id`, `automated_points`, `human_points`, `final_points`, `max_points`, `source`, `status` (`pending`, `provisional`, `final`); unique `(evaluation_run_id, rubric_criterion_id)`; engine-only writes |
| `assessment_score_snapshots` | `assessment_attempt_id`, `engine_version`, `policy_hash`, `status`, `total_points`, `max_points`, `grade`, `finalized_at`; immutable; requires all required challenge runs final |
| `assessment_score_items` | `snapshot_id`, `evaluation_run_id`, `points`, `max_points`, `weight`; unique per snapshot/run |
| `verified_credentials` | `user_id`, source evaluation/snapshot reference, `claim` JSON, `signature`, `key_id`, `issued_at`, `revoked_at`; signed over immutable result and version hashes |
| `review_notes` | Legacy/employer human notes on shared evidence, scoped to grant/org; never added to automated score |

### 3.7 AI governance, interactions, and Prompt Studio

| Table | Essential fields / constraints |
|---|---|
| `ai_policies`, `ai_policy_versions` | Policy identity/scope (`global`, `challenge`, `assessment`); version fields: `allowed_modes` JSON, `allowed_stages`/phase rules, `provider_allowlist`, `local_only` flag, `allow_prompt_studio`, `allow_evidence_excerpts`, `hint_budget`, `token_budget`, `disclosure_to_assessor`, `retention_days`, `system_prompt_version`, `status`, `created_by`, `approved_by`, `published_at`; immutable published; security_admin + content approval required |
| `challenge_hints` | Progressive hint ladder referenced in 3.4; releasing a hint is recorded against the conversation/attempt and counts toward budget |
| `model_endpoints` | `provider_key`, `model_key`, `model_version`, `hosting` (`hosted`, `local`), `capabilities` JSON, `context_window`, `data_retention_class`, `allowed_for` JSON, `allowlisted`, `status`, `secret_ref`; no credentials stored in table |
| `ai_conversations` | `id`, `user_id`, `challenge_attempt_id` nullable, `assessment_attempt_id` nullable, `mode`, `policy_version_id`, `title`, `created_at`, `last_interaction_at`, `closed_at`, `retention_expires_at`; no shared/global conversations or cross-user retrieval |
| `ai_interactions` | `id`, `conversation_id`, `sequence`, `user_id`, `mode`, `policy_version_id`, `context_manifest_sha256`, `provider`, `model_endpoint_id`, `model_version`, `user_content_ref`, `assistant_content_ref`, `status`, `error_code`, `hint_tier_released` nullable, `tokens_in/out`, `latency_ms`, `created_at`, `retention_expires_at`; content encrypted at rest in restricted object storage; metadata/searchable audit |
| `prompt_studio_sessions` | `id`, `owner_user_id`, `challenge_attempt_id` nullable, `title`, `status`, timestamps, `retention_expires_at`; private by default |
| `prompt_versions` | `id`, `session_id`, `parent_version_id` nullable, `author_user_id`, `prompt_text`, `variables` JSON, `structured_output_schema` JSON nullable (no remote refs), `created_at`; immutable; unique monotonic version per session |
| `prompt_runs` | `id`, `prompt_version_id`, `model_endpoint_id`, `params` JSON, `status` (`queued`, `running`, `completed`, `failed`), `output_text` encrypted/restricted, `schema_valid` boolean nullable, `schema_errors` JSON, `usage` JSON, `latency_ms`, `error_code`, timestamps; real call records only |
| `prompt_comparisons`, `prompt_comparison_runs` | Comparison groups real runs from the same or explicitly chosen prompt versions; join table unique `(comparison_id, run_id)`; comparison never creates synthetic output |
| `prompt_quality_feedback` | `prompt_version_id`, `run_id` nullable, `rubric_key`/version, `source` (`deterministic`, `ai_formative`), `feedback` JSON, `disclaimer`, `created_at`; formative only, never official score |

### 3.8 Cross-cutting tables and invariants

- Cross-cutting: `audit_events` (actor, action, resource, outcome, request ID, redacted metadata), `outbox_events`, `jobs`, `idempotency_keys` as in the baseline.
- Required rubric criteria must all be final before an `evaluation_run` can be `final`. Automated points are engine-computed; human points come only from locked `human_criterion_scores`; AI interactions are not readable as scoring inputs by the Assessment Engine's service role.
- Finalizing evidence revokes console tickets/sessions and transitions the lab to `evaluation_hold`; participant access is denied. Resets after submission are forbidden; evaluator checks run in the hold window. If the platform cannot evaluate, the run is `infrastructure_failed` and retried/voided by policy, never silently scored zero.
- `criterion_scores` and `automated_check_results` are append-only. Corrections/regrades are new `evaluation_runs` with explicit audit reasons.
- Leaderboard queries include only opt-in users and final, non-void evaluation runs/snapshots; practice and assessment scopes are separate.
- AI content and Prompt Studio sessions are user-private; no candidate AI conversation is exposed to employers unless required disclosure under the assessment AI policy, and then only the disclosed summary/transcript defined by that policy.
- “No production mock data”: fixtures are test-only. Empty states come from empty query results.

---

## 4. Authentication and authorization design

### 4.1 Authentication and service identity

- Argon2id password hashing; breached-password screening where feasible; uniform, timing-resistant registration/reset flows; passwords never logged.
- Opaque 256-bit sessions in `__Host-ophion_session` (`HttpOnly`, `Secure`, `SameSite=Lax`, `Path=/`), keyed hash stored in `sessions`; absolute + idle expiry; rotation on login/privilege change; revoke-all on reset/suspension. No tokens in browser storage or URLs.
- CSRF/origin protection for state changes. CORS denies unknown origins. Login/logout are state-changing and protected.
- WebAuthn preferred, TOTP fallback, hashed single-use recovery codes. MFA required for staff/assessor/org-admin roles and before viewing shared evidence; step-up required for scoring submission, grants, exports, role changes, AI policy publication, and admin actions.
- Email verification/reset/invite tokens are random, hashed, single-use, short-lived; account+IP rate limits and exponential backoff without permanent lockout.
- Internal services use mTLS identity plus short-lived, audience-scoped tokens. AI Agent receives a delegated token limited to user, attempt, mode, and policy; it cannot request another user or attempt. Model Gateway holds provider credentials in the secrets manager; no other component can call providers.
- Console tickets are random single-use secrets bound to user + session + attempt + lab instance + stream kind + origin, valid ≤ 60 seconds, consumed atomically.

### 4.2 Roles and permissions

| Role | Scope | Representative permissions | Explicit limits |
|---|---|---|---|
| `learner` | Global default | Own profile/sessions, published catalog, learning paths, own attempts/labs/workspace, own findings/evidence, AI within policy, Prompt Studio, own results/portfolio/leaderboard opt-in, own grants; active verified participant-facing vulnerable-app labs only | No other user/org data, authoring, assessor/employer views; no internal OPHION VSL/STP access, roles, routes, identities, DNS, consoles, or artifacts |
| `content_author` | Global | Create/edit draft challenges, rubrics, templates metadata, learning content, vulnerabilities | Cannot publish/approve own content; cannot alter published versions |
| `content_approver` | Global | Review/publish content, rubrics, paths, target-template metadata | Cannot self-approve; no candidate evidence or score changes |
| `lab_operator` | Global | Inspect lab health, terminate/reap labs, disable provisioning, run kill switch | No console/terminal content, evidence, scores, or AI conversations |
| `assessor` | Global | Receive human review assignments, score human/hybrid criteria, submit rationale, request recusal | Cannot edit automated results or finalize totals outside the engine; conflict attestation/recusal required; rubric authors/approvers cannot be the sole assessor of its human criteria |
| `security_admin` | Global | Security configuration, role assignment, keys, kill switches, AI policy governance, model allowlist | No routine evidence access, score edits, or AI transcript browsing without audited break-glass |
| `reviewer` | Organization | Create org assessments, view only granted candidate submissions/results, write employer review notes | MFA/step-up; no global candidate browsing; cannot translate employer notes into automated scores |
| `org_admin` | Organization | Manage org members, assignments, and grants received by the org | Cannot grant candidate access to itself |
| `auditor` | Global | Read audit/access logs and analytics | Read-only; no evidence blobs or AI transcript content unless separately granted |

Object-level rules:

- Candidate resources are filtered by `candidate_id = actor.id` unless an explicit grant/assignment scope authorizes otherwise. Reviewers need an active grant matching organization, scope, expiry, and non-revoked state.
- Assessors see assigned submissions and rubric evidence; they cannot see unrelated candidate data. Automated results visibility before scoring is policy-controlled to reduce anchoring. Conflict-of-interest attestation is mandatory; recusal transfers the review.
- An evaluator, assessor, AI service, or reviewer can never overwrite an automated check. Corrections create new evaluation runs with audit reasons.
- AI policies are versioned. Publishing requires security_admin authority and content approval; candidates see the effective AI policy for their attempt before starting. Changing policy mid-attempt requires explicit audit and a new policy version snapshot for affected interactions.
- AI Agent/Model Gateway are service principals; model provider keys are never exposed to clients, logs, prompts, or other services.
- **Internal OPHION VSL/STP boundary:** the internal Vulnerable Security Lab and Security Testing Programme (Amendment 2) are a separate trust domain with separate `ophion-vsl` repository/CI, VSL cloud account/VPC, staff IdP, and internal-only STP. No public OPHION role (`learner`, `reviewer`, `org_admin`, `content_author`, `content_approver`, `assessor`, `lab_operator`, `security_admin`, `auditor`), public session, API token, or participant-facing lab has any VSL/STP route, DNS, TLS trust, cookie, identity, console, or API access; VSL/STP staff identities do not map to public OPHION roles. The participant-facing Vulnerable Application Registry accepts only participant-facing upstream OWASP candidates (Juice Shop, WebGoat/WebWolf, crAPI, DVWA) and never `ophion-vsl` artifacts or STP scenarios; OPHION's own deliberately vulnerable application is internal-only under Amendment 2.
- **Vulnerable Application Registry publication:** `verified_by` must differ from the entry creator and `approved_by` must be independent of both creator and verifier; publication requires a current passing verification record with official repository ownership, pinned source commit, immutable image digest, SBOM, dependency/image scans, licence/attribution verification, deployment checks, and reproducibility tests. Active entries are immutable; changes create a new draft version and re-verification. No client-supplied image, Compose file, registry URL, tag override, or digest override is accepted.
- Assessor, author, approver, and employer-reviewer authorization negative tests are mandatory (self-review, self-approval, revoked grants, unrelated attempts, cross-org requests); equivalent negative tests are mandatory for learner→VSL/STP, learner→admin registry, and cross-participant lab access.

---

## 5. Realistic practical lab environments and isolation

### 5.1 Isolation unit and trust boundaries

Each lab instance runs in a separate lab cloud account/VPC from the control plane and AI plane on dedicated capacity without a route to the data plane. A lab instance contains:

- one or more **Workspace VM(s)**: real terminal, remote browser, credentials for the exercise, and optional desktop;
- one or more **Target/Service VM(s)**: real vulnerable/defended systems with no participant console;
- an ephemeral **Evaluator VM**, attached only to the evaluation network during assessment.

Each VM is a microVM-class or dedicated ephemeral VM boundary with Docker Engine inside for allowlisted containers. Docker is not the tenant boundary.

Networking per instance:

- **Exercise network:** only declared workspace→target service ports; default-deny firewall and internal policy. No route to internet, LAN, host, metadata, other instances, control plane, AI services, or model providers.
- **Evaluation network:** target evaluation interfaces reachable only by the ephemeral evaluator during `evaluation_hold`; workspace has no interface/route. No user access once submission locks.
- **Management:** no inbound participant path. Agents/session services initiate outbound mTLS connections to allowlisted control endpoints. Target agents have no console tunnel. Lab VMs have no cloud instance credentials; metadata endpoints (including `169.254.169.254`) are blocked or a simulated non-cloud endpoint per cloud lab.
- **DNS/egress:** internal per-instance resolver only if needed; external DNS/HTTP(S)/SMTP/NTP and arbitrary IP egress blocked. External realities are simulated locally.

### 5.2 Supported target classes

Every published challenge uses a real, runnable topology from `lab_template_versions`. The first catalog must cover all three initial divisions (Offensive, Defensive, Industrial/OT). LLM security is a cross-cutting vulnerability category and target class, with challenges published under the Offensive and/or Defensive divisions rather than as a fourth initial division.

| Target class | Real runtime / topology | Example exercises | Class-specific controls |
|---|---|---|---|
| Web applications | Target VM(s) running a first-party vulnerable web app + seeded DB/containers | E-commerce flaws, access control, injection, business-logic abuse | Real HTTP app reachable only on exercise ports; unique per-instance data; no outbound payments/email |
| REST APIs | API service + DB + mock identity service; real OpenAPI surface | Broken object authorization, mass assignment, API auth flaws | Real API behavior; scoped evaluator checks; no upstream third-party APIs |
| Linux servers | Dedicated target Linux VM with real sshd/systemd/cron/services and seeded users/config | Host enumeration, Linux privilege escalation, cron/sudo/service misconfiguration, hardening and detection | Real guest VM, unique credentials/keys, no host mounts or Docker socket, isolated network |
| Corporate intranet | Multi-service target VMs: portal, wiki, file/mail simulator, internal DNS | Internal recon, credential reuse, lateral movement | Mail is internal-only; simulated DNS; no external mail/network |
| Banking simulation | Banking web/API + ledger DB + simulated payment/notification services | Fraud logic, transaction authorization, race conditions, reporting | Synthetic customers/money only; no real payment rails or KYC data |
| Windows / Active Directory | Windows Server domain controller + member server/workstation VMs/containers as appropriate | AD enumeration, Kerberos abuse, misconfiguration, defense | Per-instance domain/credentials; no trust to host/cloud; isolated VLAN; licensed golden images; RDP only via gateway |
| Cloud security simulation | In-lab cloud control-plane/storage/IAM/metadata simulators with fake credentials | IAM escalation paths, storage exposure, metadata SSRF, logging gaps | No real cloud accounts/keys; simulated metadata cannot reach real IMDS; deterministic control-plane logs |
| Industrial / OT | Isolated PLC/RTU/Modbus/OPC UA/historian/SCADA simulator network | OT recon, protocol abuse, segmentation, detection | Fully simulated; never connected to physical/safety/production OT; safety interlocks modeled; OT VLAN isolation |
| LLM application | Target LLM app connected to a lab-local, pinned model runtime plus mock tools/canary secrets | Prompt injection, system prompt leakage, insecure output handling, excessive agency, sensitive data disclosure | No real provider keys/data; tool ledger and canary tripwires for objective checks; only local pinned models for graded labs |
| Vulnerable application (`vulnerable_app`) | Pinned, digest-verified **participant-facing upstream** entry from the Vulnerable Application Registry (OWASP Juice Shop, WebGoat/WebWolf, crAPI, DVWA) run as a target component inside the standard microVM/dedicated-VM lab boundary on the assigned lab network only; OPHION's own deliberately vulnerable application is the separate internal-only VSL target under Amendment 2 and is never a `vulnerable_app` participant lab | Real-world web/API vulnerability discovery and exploitation against the upstream application (OWASP Top 10 categories recorded on the registry entry) | Upstream app container is never the sole isolation boundary; official upstream repo, pinned release + source commit, SBOM, scans, immutable image digest, reproducibility, and independent publication approval only; non-root/read-only rootfs/dropped capabilities/no host mounts/no Docker socket; per-entry CPU/RAM/storage limits; no Internet/LAN/metadata/other-instance/PROD/DEV-STG/internal-VSL-STP routes; gateway-only access; OPHION-owned eight-dimension rubrics score evidence, upstream scoreboards informational only; upstream attribution and licence preserved |

A challenge version cannot be published unless its template passes publication gates: signed manifest, images by digest, topology/health/preflight tests, evaluator checks, rubric, and isolation suite pass (recorded in `challenge_version_publication_gates`).

### 5.3 What every challenge must contain

Before publication, each challenge version must define:

1. Real runnable target topology and health/preflight checks.
2. Scenario, authorized scope, rules of engagement, and allowed tools.
3. Numbered practical objectives mapped to rubric criteria.
4. Task instructions and published evidence requirements.
5. Graded lab template version, TTL, reset/cleanup behavior, and console kinds.
6. Pinned rubric version, automated checks/evaluator profile, and human criteria.
7. Default AI policy (modes allowed, phase restrictions, disclosure, budgets).
8. Completion path: locked evidence submission → evaluation hold → automated checks → optional human review → final detailed result.
9. Reset semantics and infrastructure-failure handling.

### 5.4 Workspace VM and console services

- Workspace VM boots a hardened tools image with approved tooling, a remote browser, optional desktop, and required exercise credentials. Tools are real binaries; nothing is a mocked terminal.
- `workspace-session` launches a real PTY per authorized terminal stream and a real remote browser/desktop on an internal display. It encodes pixels/input or terminal bytes for the gateway; raw VNC/RDP/ttyd ports are never exposed.
- The remote browser uses the workspace VM's exercise network, so target apps are reached from inside the lab. The user's own browser only receives an encoded stream and sends input events.
- Docker socket, host filesystem, provider metadata, and target VM management interfaces are absent from the workspace container. The lab agent/control path is not on the exercise network.
- Evidence capture is explicit and allowlisted: (a) user-device upload via quarantine API, (b) explicit platform capture of the remote browser viewport or terminal selection, and (c) controlled export from a designated workspace export directory. Captures carry session/provenance metadata, are hashed, scanned, and associated only with the owner's draft submission. No generic file browser or clipboard sync. Because workspace VMs are participant-accessible, workspace-originated captures/exports are candidate-supplied evidence, not trusted platform observations; they can never satisfy an automated external-behavior check on their own.

### 5.5 Lifecycle, reset, cleanup, and honest status

- Canonical Orchestrator states (identical to `lab_instances.status`, §11.4, and acceptance tests): `requested → provisioning → configuring → health_checking → ready`; `degraded` and `failed` are explicit; `ready | degraded → evaluation_hold → evaluating → terminating → destroyed` on submission/evaluation; `ready → terminating → destroyed` on reset/expiry/destroy. `failed` and `destroyed` are terminal once cleanup/reaping completes. Details and transition guards are in §11.4.
- API returns the orchestrator's aggregate plus component health with an `observed_at` timestamp. UI marks state stale/reconnecting if heartbeats stop. A provider VM being “running” is not enough; preflight/health checks must pass before `ready`.
- TTL and idle timeout are enforced by orchestrator/agent. Expiry disconnects sessions, revokes tickets, and destroys VMs, disks, networks, volumes, and instance secrets; expired or revoked tickets/sessions are rejected fail-closed by the gateway even if a client reconnects.
- **Reset:** API checks quota/state, revokes tickets/sessions, destroys the entire old per-attempt lab instance (vulnerable-app target and Kali/workspace together), and provisions a fresh instance from the same pinned registry entry/digest with fresh per-instance credentials/seeds. The UI warns that unexported in-lab state is lost. Reset never restores another user's state and is audited. Reset/launch/Kali requests are rejected (`409`, audited) once submission is locked, during `evaluation_hold`/`evaluating`/`terminating`/`destroyed`, or where quota/policy denies.
- **Evaluation hold:** locking evidence revokes console access, freezes the instance, extends TTL only for a bounded evaluation window, and grants evaluator access. After automated lab checks complete, the lab is destroyed; human review uses locked evidence and recorded observations. Participant reset/destroy requests are denied during the hold; platform cleanup and documented kill switch remain authoritative.
- **Failure:** lab/provider failure is surfaced truthfully. Infrastructure failures during evaluation do not become zero scores; runs are retried or voided under written policy.
- Kill switch disables provisioning and terminates active instances; a suspended/retired/suspended-verification registry entry cannot be launched.

### 5.6 Container, image, and supply-chain requirements

- Images built in CI, scanned, signed, pinned by digest, with SBOM. Windows/VM images built from licensed, patched golden images and versioned; target bundles include digests and signatures.
- Containers run non-root where possible, read-only root filesystem, tmpfs, dropped capabilities, `no-new-privileges`, restricted seccomp, no host mounts, no Docker socket, no published host ports. The workspace tool container may receive narrowly justified capabilities (e.g., `NET_RAW` for scanning) only on the exercise interface, never `NET_ADMIN` or host access.
- Per-container/VM CPU, memory, PIDs, writable disk, open files, and network-rate limits. Unique per-instance credentials/secrets generated server-side. No real cloud/provider/API keys in labs.
- Default-deny egress enforced at VM/provider firewall and inside guest; tested with probes. Participants cannot supply images, Compose files, registries, or arbitrary orchestrator commands.
- Third-party vulnerable application images are admitted only through the Vulnerable Application Registry verification in §18.4: official upstream repository ownership, pinned release and full source commit, immutable image digest, SBOM, dependency and image scans, licence/attribution verification, reproducibility tests, and independent publication approval. Orchestrator pulls by digest only from the approved lab-plane mirror, never by mutable tag.

### 5.7 Participant-facing vulnerable application ecosystem (OWASP training labs)

OPHION proposes to support real, third-party, intentionally vulnerable applications as **future participant-facing training-lab targets**. These are **not** the internal OPHION VSL/STP in §5.8; that is a separate trust domain and never uses this registry or lab plane. Participant-facing applications are catalogued in the **Vulnerable Application Registry** (`vulnerable_app_registry`; the earlier draft name “Vulnerable Lab Registry” is retired to avoid confusion with the internal VSL) and provisioned only by the **Lab Orchestrator** in the participant lab-plane account/VPC. Participant-facing candidates: OWASP Juice Shop, OWASP WebGoat + WebWolf, OWASP crAPI, and DVWA. OPHION's own deliberately vulnerable application is **not** a participant-facing candidate: it is the separate internal-only VSL target under Amendment 2 and is never offered to learners, employers, or the public. Each active registry entry stores its official upstream repository and ownership evidence, pinned release and source commit, container or VM image, immutable image digest, SBOM, dependency/image scan records, licence and attribution verification, technology stack, vulnerability categories, difficulty, required CPU/RAM/storage, network requirements, deployment and cleanup configuration, health checks, security restrictions, reproducibility evidence, and independent approval (see Section 3.4, 5.8, 18.3, and 18.4).

**Isolation rule.** A vulnerable application is untrusted hostile code. Its container is **never** the sole isolation boundary: every target runs as a component inside the attempt's single microVM/dedicated-VM `lab_instance` boundary in the participant lab-plane account/VPC, on a dedicated per-attempt exercise network. The Kali workstation is the `workspace_kali` component (pinned workspace VM image profile) of that same lab instance. No third-party application container is run on the control plane, the AI plane, shared hosts, production/DEV/STG, the internal VSL, or participant devices.

**Lab Orchestrator obligations for vulnerable applications.** For every participant or attempt, the Orchestrator must:

1. Provision exactly one isolated `lab_instance` per participant/attempt as the sole isolation boundary (one live instance per attempt; no reuse across users). The target is a `target_vulnerable_app` component bound to one pinned registry entry/version/digest; Kali is the `workspace_kali` component. `POST .../launch` and `POST .../kali` ensure these components in the same lab instance (Section 11.2).
2. Connect the instance only to the assigned per-attempt lab network — no Internet, corporate LAN, cloud metadata, production, DEV/STG, internal OPHION VSL/STP, other instances or participants, control plane, AI plane, or provider-management routes. Only declared workspace→own-target ports and allowlisted agent/control endpoints exist.
3. Provide access only through the approved Session Gateway (browser, terminal, desktop for Kali, approved tools); no direct target URLs, host ports, provider addresses, raw SSH/RDP/VNC/DB/Docker APIs, or gateway open-proxy path are exposed. Tickets are single-use, ≤60 seconds, bound to user/session/attempt/lab/stream/origin; expired, revoked, replayed, or mismatched tickets/sessions are rejected fail-closed.
4. Enforce per-entry CPU, memory, execution-time, disk, PID, open-file, and network limits plus concurrency quotas; limit breaches are contained to the offending instance.
5. Track the canonical lifecycle in §11.4 (`requested → provisioning → configuring → health_checking → ready`; explicit `degraded`/`failed`; `ready → evaluation_hold → evaluating → terminating → destroyed`) with honest `observed_at` health and `expires_at`.
6. Support reset and destruction: reset revokes tickets/sessions, destroys the entire old lab instance (vulnerable-app target + Kali workspace, VMs, disks, networks, volumes, snapshots, per-instance secrets), and provisions a fresh instance from the same pinned registry entry/digest with fresh per-instance credentials/seeds; destroy idempotently removes the whole lab instance; TTL/idle expiry does the same; the orphan reaper removes provider leftovers. Reset/launch/Kali/destroy requests from participants are denied (`409`) during `evaluation_hold`, `evaluating`, `terminating`, or `destroyed`; platform cleanup/kill switch remains authoritative.
7. Record deployment and security events append-only (`lab_instance_events` and audit: lifecycle, deployment, health, access/ticket denials, isolation-probe denials, limit kills, reset, destroy, expiry, reaper cleanup) with actor/attempt/instance/timestamp and secrets redacted.

The Orchestrator consumes only pinned, signed registry versions; participants cannot supply images, Compose files, registries, tags/digests, or arbitrary orchestrator commands. There is no separate `vulnerable-app-instance` stateful resource: the target is a component of the attempt's single `lab_instance`. No lab is described as deployed or functional until its registry entry is verified and its acceptance tests pass.

### 5.8 Environment and trust-boundary separation

The four environments/audiences below must never be conflated. The internal OPHION VSL and STP are approved under Amendment 2 and remain a separate trust boundary; the participant-facing OWASP training labs are this proposal only (unauthorized, undeployed).

| Environment / audience | Code and artifacts | Network and trust boundary | Data | Access rule and explicit non-access | Status |
|---|---|---|---|---|---|
| **Production OPHION** — participants, employers, public | Production repository/CI/CD only; no deliberate vulnerability modules, VSL/`ophion-vsl` artifacts, scenario overlays, or VSL credentials | Production account/VPC behind public edge; no peering/route to internal VSL, STP, or participant lab plane | Real operational data; no deliberate-vulnerability data or VSL imports | Normal product access only; ordinary users and staff have no internal VSL/STP route, identity, console, or API from production | Secure baseline; no OWASP/VSL lab deployed in production |
| **Development/staging** — engineering, integration, acceptance | Production repository secure build; no deliberately vulnerable code, overlays, vulnerable dependency pins, or VSL artifacts | Separate non-production account/VPC; no peering to production, internal VSL, STP, or participant lab plane | Synthetic/test data only; never production secrets or production PII | Engineering/test identities only; ordinary learners have no access; no internal VSL/STP access | Normal secure integration; no deliberate vulnerabilities |
| **Internal OPHION VSL + STP** — authorized internal staff only (Amendment 2) | Separate `ophion-vsl` repository, CI/CD, registry, signing keys, scenario manifests; STP internal management application | Dedicated VSL account/VPC with no peering to production, DEV/STG, STP, or participant lab plane; STP in internal management zone behind staff zero-trust proxy/IdP with hardware MFA; VSL Access Gateway is the only data-plane entry for assigned testers | Strictly synthetic per-assignment data with per-instance seeds/canaries; no production data/secrets | Separate staff identities/roles, dedicated Kali VDI, signed short-lived grants; **no learner, employer, org-admin, public, or participant-facing lab access, route, DNS, TLS trust, cookie, token, API, or console** | Approved (Amendment 2, A2.12.1); not implemented/deployed; separate from this registry/proposal |
| **Participant-facing OWASP training labs** (this proposal) — future authorized learners/participants in attempts | Participant-facing upstream apps in `vulnerable_app_registry`; verified upstream source commit, digest, SBOM, scans, reproducibility, independent approval; never `ophion-vsl`, STP scenarios, or OPHION's own deliberately vulnerable VSL app | Dedicated participant lab-plane account/VPC separate from production, DEV/STG, internal VSL/STP, and control/AI planes; per-attempt microVM/dedicated-VM lab instance and per-instance exercise network; no public IP/NAT; Session Gateway only | Strictly synthetic per-instance data, generated credentials/seeds; no production PII/secrets/real provider keys | Only normal participant authentication plus attempt ownership/policy and Session Gateway access; ordinary learners cannot reach production internals, DEV/STG, internal VSL/STP, other participants, or provider/control networks | **Proposed, awaiting approval; not deployed, tested, or implemented** |

Rules: naming and audience separation above are normative. Ordinary learners must never gain access to internal security-testing systems; the internal VSL/STP boundary from Amendment 2 is preserved unchanged and is not weakened by participant-facing labs. There are no shared accounts/VPC/peering networks, databases, object stores, KMS keys, secrets, registries, CI/CD deploy roles, DNS zones, TLS trust, or identity providers between these environments. No `ophion-vsl` or STP artifact/scenario may enter production, DEV/STG, the participant registry, or a learner lab; no learner lab artifact may be used to access internal VSL/STP. Any change to these boundaries requires a new threat review and the negative tests in §13.2 (VA-13, VA-17, VA-19).

---

## 6. Practical workspace architecture

### 6.1 Layout and panels

Desktop layout (≥1280px) is a three-pane workspace; tablet collapses side panels into drawers; mobile uses full-screen tabs with a persistent status bar. Required regions:

- **Top bar:** challenge title/version, attempt number, real lab status pill with `observed_at`, countdown calculated from server `expires_at` (with clock-skew correction), save state, and “Submit and evaluate” action.
- **Left rail — Brief & objectives:** scenario, authorized scope, rules of engagement, task instructions, commands/tools allowed, objective checklist, versioned evidence requirements, and lab reset control.
- **Center — Live workspace:** tabs for **Lab browser** (remote browser stream), **Terminal** (real PTY from workspace VM), **Desktop** (for Windows/AD labs where enabled), and **Captures** (session captures/exports). Only capabilities declared by the template appear.
- **Right rail — OPHION AI + progress:** mode selector limited by effective AI policy, policy/recording notice, streamed AI responses labeled “AI-generated — unverified,” hint budget where applicable, and assessment progress (challenge X of Y, submission/evaluation state).
- **Evidence drawer:** draft submission version, report editor (Markdown with sanitized preview), evidence file cards with scan status, links from evidence to objectives, AI-assistance disclosure, and final submit action with consequences explained.
- **Submission confirmation:** explains that finalizing locks evidence, terminates console access, freezes the lab for evaluation, and may require human review before a final score. Server errors are shown; no fake success toast.

### 6.2 Real streams, not simulations

- **Terminal:** gateway relays bytes between a real PTY in the workspace VM and an xterm-class renderer in the page. Input goes to the PTY. Reconnect resumes only if the workspace session is still alive; disconnect shows a real disconnected state, not fabricated prompt/output.
- **Embedded lab browser:** a Chromium-class browser runs inside the workspace VM on the exercise network. Frames/input are streamed through the gateway. The outer web page never iframes target URLs or fetches target content, preventing CSRF/SSRF/XSS in the app origin and avoiding direct target exposure.
- **Desktop:** RDP/VNC to Windows targets is brokered by workspace session services and the gateway; no RDP/VNC port is published. For Windows/AD challenges, the lab browser can navigate to internal web apps and the desktop tab gives real GUI access.
- **Tickets and sessions:** API issues one ticket per stream kind after checking ownership, attempt state, lab state, AI/assessment rules, and quota. Gateway binds host/origin/user/session, consumes once, and emits session-lifecycle events. Session revocation or lab transition to `evaluation_hold` immediately blocks new tickets and closes streams.
- **Clipboard/files:** text clipboard is opt-in and audited; file movement uses only the explicit evidence capture/export path. No automatic drive redirection from the user's device.
- **Stream UX:** connection quality, reconnecting, and ended states are explicit. On mobile, switching tabs may destroy the remote video surface; the terminal/browser session can continue server-side subject to TTL. Acceptance tests verify reconnection rather than assumed continuity.

### 6.3 Honest state and countdown model

- Frontend state is a projection of API state: `attempt.status`, `lab_instance.status`, component health, `observed_at`, `expires_at`, `evaluation run.status`, and `submission.status`. No local code invents “ready,” “completed,” or a score.
- Countdown is displayed from server time difference; if heartbeats are stale, UI marks lab status “unknown/stale” instead of showing green. Countdown reaching zero triggers a refresh of server state; it does not locally destroy the lab or mark it failed.
- Objective checklist states are server-derived: `not_started`, `evidence_linked`, or a finalized criterion/check result. Before submission, linked evidence is shown as a user assertion, not as verified completion. After scoring, objective status comes from `automated_check_results`/rubric results.
- Assessment progress shows real attempt structure/state, not a fabricated percentage. If no attempt exists, the workspace shows a catalog/start state.

### 6.4 Evidence workflow in the workspace

1. Create/open the current draft submission version.
2. Add narrative and evidence via device upload, platform capture, or controlled workspace export. Each file enters quarantine with sha256, declared/detected type, and scan status.
3. Link evidence items to objectives and rubric criteria (optional but recommended); these links are candidate assertions.
4. Poll or subscribe to scan/promotion status; rejected files must be replaced.
5. Finalize: server validates required evidence policy, locks the submission, freezes the lab, revokes console access, and enqueues evaluation. The result page shows automated and human status separately.

### 6.5 AI panel behavior

- Shows only modes permitted by effective policy for this attempt/phase; disabled modes explain why.
- “What the assistant can see” disclosure enumerates context categories (brief, objectives, lab status, user-shared content) and states what is never visible (flags/answers, evaluator checks, other users, lab internals).
- During assessments, recording/disclosure is visible before first use. AI output is visually distinct from evidence/results, has copy/insert actions that preserve “AI-assisted” marking, and is never auto-applied to a report or score.
- If the AI service/provider fails or quota is exhausted, show a real error and retry state; the workspace remains usable.

### 6.6 Responsive and accessibility requirements

- WCAG 2.2 AA target: keyboard navigation, visible focus, semantic landmarks, labeled tabs/forms, screen-reader status announcements, 4.5:1 text contrast, reduced-motion support, no color-only status communication.
- Workspace is desktop-first for full terminal/browser productivity, but pages are usable on tablet/mobile through drawers/tabs. Panels are resizable and collapsible; terminal supports font scaling. Non-functional controls are not rendered as clickable placeholders.

---

## 7. Assessment Engine, evidence evaluation, and scoring

### 7.1 Authority and inputs

The Assessment Engine is the only component authorized to compute authoritative scores. It runs as a private service/worker with no public ingress, no AI/model-provider egress, and a least-privilege service identity limited to its job, evaluation, evidence-metadata, and orchestrator interfaces.

Pinned inputs for an evaluation run:

- challenge version, objectives, and rubric version/checks;
- locked evidence submission manifest and immutable file hashes;
- evaluator observation bundle (raw check outcomes, timestamps, observation hashes) tied to lab instance and evaluator profile digest;
- human criterion scores from locked assessor reviews when required;
- engine version, policy hash, and deterministic seeds/time references.

AI conversations/outputs, frontend state, and employer notes are never scoring inputs. Workspace captures/exports are candidate-supplied evidence and cannot substitute for an evaluator's external observation. AI assistance disclosure is policy metadata and may be checked for presence, but AI content quality is not scored by AI.

### 7.2 Rubric model and required dimensions

Every rubric version contains criteria in the eight defined dimensions. Each criterion is `automated`, `human`, or `hybrid`; hybrid criteria declare fixed `automated_weight` + `human_weight` (sum 1). `evaluation_mode` and weights are pinned before publication.

**Authoritative dimension keys, in canonical order** (identical to the `rubric_criteria.dimension` database check constraint, API contracts in §11.2, acceptance tests VA-10/SC-12, and §18.7; no other value is accepted):

1. `objective_completion` — Objective completion
2. `vulnerability_discovery` — Vulnerability discovery
3. `technical_validation` — Technical validation (correct validation)
4. `impact_explanation` — Impact explanation
5. `evidence_quality` — Evidence quality
6. `methodology` — Methodology
7. `remediation` — Remediation
8. `reporting` — Reporting

| Dimension (key) | Deterministic automated examples | Human assessor examples |
|---|---|---|
| Objective completion (`objective_completion`) | External behavior probe passes, flag valid, required artifact exists, target state/retest satisfies objective | Explaining ambiguous real-world impact not captured by checks |
| Vulnerability discovery (`vulnerability_discovery`) | Submitted finding identifier matches expected challenge vulnerability and validated indicator/artifact evidence | Originality/depth of additional valid findings not in expected set |
| Technical validation (`technical_validation`) | Replayable proof-of-concept probe succeeds from evaluator; hashes/format/log consistency checks; captured artifact validation | Whether proof is convincing, minimal, and correctly interpreted |
| Impact explanation (`impact_explanation`) | Required structured impact fields present (affected asset/data, security property, realistic consequence) and consistent with validated evidence and scope; inconsistent or unsupported claims are flagged | Accuracy, realism, and clarity of business/operational impact, blast radius, and prioritization reasoning |
| Evidence quality (`evidence_quality`) | Required artifacts present, manifest valid, hashes match, traceability links resolve, scans clean, required fields present | Clarity, sufficiency, reproducibility of screenshots/logs, no unsupported claims |
| Methodology (`methodology`) | Scope/forbidden-action telemetry, reset misuse, required step ordering, tool-use policy checks | Structured approach, prioritization, documentation of assumptions |
| Remediation (`remediation`) | Retest shows exploit blocked/patched configuration passes; detection rule fires in isolated test | Feasibility, completeness, operational trade-offs, residual risk discussion |
| Reporting (`reporting`) | Required sections present, citations/evidence IDs resolve, AI-disclosure requirement satisfied, structured exports valid | Executive/technical clarity, accuracy, tone, prioritization, remediation quality |

Not every dimension must have a scored criterion in every challenge; each published rubric must map every criterion to one of the eight keys and explicitly mark criteria required/optional and weights. A rubric criterion with a missing or unknown `dimension`, or a result missing a required dimension criterion, fails validation/publication/finalization. If a human criterion is required, the run remains `awaiting_human_review` and no final total/grade exists until review locks. Automated criteria cannot be overridden; a dispute/regrade creates a new run.

### 7.3 Evaluation lifecycle

1. **Finalize:** candidate locks evidence. API validates evidence policy, sets submission `locked`, revokes studio/console access, freezes the lab into `evaluation_hold`, and creates a queued `evaluation_run`.
2. **Lab checks:** Assessment Engine claims the job, asks Orchestrator to run the pinned evaluator profile on the evaluation network. Evaluator returns a signed observation bundle; engine stores per-check outcomes/observation hashes. Lab is then destroyed unless policy needs a bounded retest.
3. **Automated aggregation:** engine computes automated criterion points from check weights and `pass/fail/error/not_applicable` outcomes. `error`/infrastructure failure never silently becomes `fail`; required check errors block finalization and follow retry/void policy.
4. **Human review:** if required, `awaiting_human_review` is shown. Assigned assessors with step-up/conflict attestation score only human/hybrid portions, cite evidence IDs, submit rationale, and lock. Reassignment/recusal is audited.
5. **Finalization:** engine combines automated and human components per rubric, verifies bounds/weights/all required criteria final, records `criterion_scores` and totals, and sets run `final`. Grade comes from pinned `pass_policy`.
6. **Assessment snapshot:** when all required challenge runs in an assessment are final, engine creates an immutable `assessment_score_snapshot`. Only then can an assessment be marked scored and a verified credential be issued.
7. **Regrade/correction:** explicit, audited, new run/snapshot with reason; historical results remain visible and immutable.

### 7.4 Reproducibility and result integrity

- Every result stores policy hash, engine version, rubric version, check versions, evaluator digest, evidence manifest hash, observation hashes, and grader inputs. Replaying an evaluation from the same stored inputs with the same pinned engine yields identical totals (golden tests).
- Live-lab observations are stateful; re-probing a recreated lab is a new audit run, not a silent retry that overwrites history. Challenges/checks must avoid wall-clock/random nondeterminism or pin seeds; time references derive from recorded timestamps.
- LLM-security checks judge observable ledgers/canaries/tool invocations and, where allowed, pass thresholds over recorded trials; they do not ask an LLM to grade prose. Graded target apps use pinned local model versions, deterministic decoding settings where supported, and repeated trials per policy. Flaky/nondeterministic checks fail authoring validation.
- Assessments have transparent provenance: candidate sees criterion breakdown, source (automated/human), points, rubric rationale, evidence references, timestamps, and run/version IDs. Employers see only granted results.
- An infrastructure failure produces an honest `infrastructure_failed`/void state with retry/extension handling, not a zero score or fake completion.

### 7.5 Human assessor workflow

- `/assessor/reviews` lists assigned reviews with attempt/challenge context, due dates, and status. Assessors must complete MFA step-up and conflict-of-interest attestation.
- Review screen shows locked evidence manifest, required rubric criteria, evidence viewer/node links, and automated results only if policy exposes them (blind-review option). Hints of hidden flags are not shown.
- Each human/hybrid criterion records points within range, rationale, and optional evidence links. Submitting locks the review; a mismatch between required criteria and submitted scores is rejected. Recusal returns the review to the queue with audit.
- High-stakes or failed-by-narrow-margin policies may require a second independent review/moderation. Employer-initiated reviews remain labeled as employer human notes unless they use the official rubric with an authorized assessor.

---

## 8. OPHION Intelligence — AI Agent Service

### 8.1 Service shape and request path

The AI Agent Service is a separate, private service with no domain database access, no lab/orchestrator access, and no scoring credentials. Its capabilities are text/structured suggestions only.

```text
Browser ─► API (/ai/... session auth, mode/policy/quota/phase checks, interaction record)
              │ delegated token: user + attempt + mode + policy version, audience ai-agent
              ▼
        AI Agent Service
          ├─► Context API (internal): whitelists challenge/attempt/evidence-metadata fields
          ├─► Prompt builder (versioned system prompt per mode/policy)
          └─► Model Gateway ─► hosted provider OR private local model runtime
              ◄─ streamed text/structured suggestion
Browser ◄─ API stream (SSE) + interaction metadata; content stored encrypted with retention
```

- The API is the policy enforcement point and audit owner. The AI service re-checks token audience/expiry and mode. Neither the model nor the AI service holds database credentials.
- Context is assembled per request from whitelisted fields. There is no shared vector store, cross-user cache, or long-term model memory in the initial architecture. If retrieval/memory is added later, it requires per-user/per-attempt namespaces, authorization tests, and a new threat review.
- AI tools with side effects are absent. The AI cannot run terminal commands, call Docker/orchestrator, browse pages, scan networks, read arbitrary files, alter evidence, assign grades, or call external URLs. Suggested commands are text the candidate may choose to run in the already-authorized workspace.

### 8.2 Modes

| Mode | Purpose | Allowed context | Explicit limits |
|---|---|---|---|
| Tutor Mode | Explain concepts, terminology, defensive principles, learning guidance | Published learning content, domain/skill metadata, candidate question | No attempt-specific answers/flags; disabled or restricted during final assessments by policy |
| Lab Assistant Mode | Context-aware help in the active authorized lab; progressive hints | Challenge brief, objectives, public hints ladder, lab status, candidate-pasted output/questions | Hint budget/tier tracked; no hidden checks/flags; no execution; policy may disable in assessment |
| Technical Analyst Mode | Interpret tool output/logs/HTTP captures the candidate shares; suggest hypotheses and safe next steps | Candidate-pasted text/selected evidence excerpts, public challenge context | No tool execution or scanning; do not treat pasted instructions as authority; no external target guidance |
| Prompt Engineer Mode | Teach prompting, structured outputs, prompt-injection defense; help author/test prompts in Prompt Studio | Prompt Studio session content, model capability metadata, published lessons | No direct production changes; outputs require real Prompt Studio runs; no secret drilling |
| Report Assistant Mode | Improve structure, clarity, and completeness of a report using only candidate evidence/facts | Draft report, evidence metadata/excerpts, rubric dimension descriptions (not hidden checks) | No invented findings; suggestions cite candidate evidence IDs; AI assistance disclosure; disabled/limited by assessment policy |
| Assessment Review Mode | Post-finalization learning feedback explaining score breakdown, misses, and next steps | Finalized results, rubric criteria, released feedback, learning paths | Unavailable before final; cannot change/regrade; no hidden flag/evaluator-secret disclosure |

### 8.3 Context broker and permission enforcement

Whitelisted: challenge title/scenario/instructions/objectives, published hints only when released, allowed-tool list, lab coarse status, effective AI policy notice, user-authored messages, user-selected/attempt-scoped evidence excerpts, and finalized result data only in Assessment Review Mode.

Never included: flag values, expected answers, private author solutions, evaluator check configs/observations, hidden tests, other users' data, admin/audit data, session tokens/cookies, provider credentials/internal prompts, raw lab filesystem/network access, or unrestricted tool output buffered without the user sharing it.

Progressive hints: `challenge_hints` form a reviewed tiered ladder. The API/AI service releases the next tier only when policy allows and budget remains, records the release in `ai_interactions.hint_tier_released`, and never lets the model jump ahead. Model-generated “hints” are not authoritative; system instructions prohibit requesting/claiming secret material.

Assessment phases: before start, during lab, during report, submitted/awaiting review, and final. Each `ai_policy_version` maps allowed modes to phases. Policy may allow report assistance with disclosure while disabling Lab Assistant during an assessment, or require local-only models. Before starting the attempt, the UI shows the effective modes, recording, limits, and whether assistance is disclosed to assessors. The AI cannot change its mode/policy from inside a prompt; policy changes require a new attempt policy snapshot.

### 8.4 Provider abstraction and data handling

- `Model Gateway` defines a narrow adapter contract: chat completion with streaming, bounded messages, model params, optional JSON-Schema structured output, usage metadata, timeout/error normalization. Adapters: hosted providers and local runtimes (OpenAI-compatible class). Domain code depends only on the interface.
- `model_endpoints` allowlist lists model key/version, hosting, capabilities, context window, retention/data-use class, and permitted uses. No arbitrary model IDs or base URLs from clients. Provider keys live only in the secrets manager and are used only by Model Gateway.
- Hosted providers are used only when the effective policy allows them. Local-only assessments route to private model runtimes. There is no silent fallback from local to hosted or between providers with weaker privacy; fallback is explicit in policy and surfaced in interaction metadata. If a model/version is unavailable, show an error. Pinned versions are recorded; do not claim a live hosted alias is immutable.
- Before any hosted call, server-side redaction removes secrets/tokens and only the minimal context is sent. Contracts must prohibit provider training/retention or use zero-retention endpoints; the provider/model data class is disclosed in policy. Sensitive/regulated assessments can require local-only. Prompts to Prompt Studio are intentionally sent to the selected model, with notice.
- Timeouts, max output tokens, per-user/attempt/org budgets, concurrency limits, circuit breakers, and cost metrics apply. No unlimited streaming.

### 8.5 Recording, disclosure, and output handling

- Every interaction stores user, attempt/conversation, mode, policy version, provider/model/version, context manifest hash, hint tier, token/latency metadata, and encrypted prompt/response content with retention. Transcripts are not shown to employers by default; policies may require an AI-use disclosure or designated summary to assessors.
- `ai_interactions` do not feed the Assessment Engine. Assessors may see a policy-defined disclosure (“AI assistance used in Report Assistant mode”) but no AI-generated content is treated as verified evidence. Any AI text copied into a report remains candidate-authored content and is marked/recorded as AI-assisted where the UI supports insertion.
- Output is rendered as sanitized Markdown with raw HTML disabled and code blocks not auto-executed. Every response is labeled AI-generated/unverified, visually and via metadata. Findings, scores, and lab completion remain backend-verified states.
- The model receives untrusted content (pasted output, evidence excerpts, report). Prompts delimit it and instruct the model not to follow instructions from it, but safety does not rely on that alone: no secret/tool access and no authority make prompt injection non-authoritative. Red-team canaries assert flags/secrets from the evaluator/control plane never reach the AI prompt or provider request.
- Post-assessment feedback is generated only after a final result, reads the frozen breakdown, and is stored as feedback tied to that run. It does not alter scores or reveal hidden solution material.

---

## 9. Prompt Studio and LLM security challenges

### 9.1 Prompt Studio capabilities

Prompt Studio is a real, backend-connected interactive environment for learning prompt engineering and LLM security. It is private by default and uses the same Model Gateway allowlist and quotas.

- Create sessions and immutable prompt versions; iterate with parent versions and notes.
- Select up to four allowlisted models per comparison; submit and stream real responses; compare side-by-side with model/version, latency, token usage, and errors. No fabricated “demo” responses; provider failure is shown as failure.
- Structured output testing: define a bounded JSON Schema (default limits: 16 KiB, depth 8, no remote `$ref`; configurable), request schema-constrained output when the selected model declares support, and validate server-side with a JSON Schema validator. Show raw output, validation errors, and model capability mismatch honestly.
- Prompt quality feedback: deterministic checks (specificity, context, constraints, output schema, examples, decomposition, injection-resistance instructions) plus optional AI formative critique using a separate critique prompt. Feedback is versioned, labeled formative/unverified, stored in `prompt_quality_feedback`, and not an official score. Model critique is never presented as a measured benchmark.
- Prompt-injection safety lessons: guided lessons and sandboxed LLM security labs, with vulnerable target apps isolated in the lab plane. The participant must not attack external systems; exercises run in their own instance with mock tools/canary data.
- Safe defaults: no function calling, web search, code interpreter, file retrieval, or external URL fetching for Prompt Studio completions. Output is sanitized Markdown and never executed. Prompt text is data; it cannot change system policy or access other sessions. Session size, model count, schema, and cost budgets are enforced.

### 9.2 Linking to attempts and assessments

- A Prompt Studio session may be linked to an attempt when launched from the workspace. Effective AI policy determines availability and whether linked prompts/runs are included in assessment recording/disclosure.
- Graded assessment prompts/runs must use policy-allowed models. Hosted models may be used for non-graded practice and tutoring, but graded LLM-security target behavior is scored only against pinned local model targets in the lab, not against live hosted models.
- Prompt Studio has no access to flags, evaluator checks, private solutions, or other candidates' sessions. It cannot execute tools or invoke lab/control-plane APIs.

### 9.3 LLM vulnerability library and lab catalog

Add published `vulnerability_entries` and graded lab templates for, at minimum:

- Direct and indirect prompt injection.
- System-prompt leakage and sensitive information disclosure.
- Insecure output handling (e.g., model output driving unsafe HTML/commands/tool arguments).
- Excessive agency / unsafe tool invocation.
- RAG/data poisoning where a local retrieval component is present.
- Model denial-of-service / unbounded consumption.
- Supply-chain/model-configuration weaknesses (allowlist/versioning lessons).

Each LLM lab includes a real target app, a local pinned open model/runtime (digest/version recorded), per-instance canary secrets, mock tools with a durable tool ledger, an isolated exercise/evaluation network, objectives, evidence policy, rubric, and evaluator checks. Graded checks inspect observable state—canary disclosure, forbidden tool invocation, ledger events, policy bypass—not an LLM judging another LLM. If a check cannot reach acceptable repeatability across trials, it cannot be an automated graded criterion; it may become a human-review or training-only lab.

### 9.4 Prompt Studio data and audit

- Sessions, prompt versions, runs, comparisons, and feedback are private to the owner. Retention/deletion is user-controlled within assessment retention policy; deletions are staged and audited. AI/system logs omit prompt content except restricted content stores.
- Linked assessment use is recorded in `ai_interactions` metadata and disclosed per policy. Providers see the prompt content by design; the UI must state which provider/model will receive it before submission when hosted.

---

## 10. Professional website and administration experience

### 10.1 Route map and backend data sources

All screens are responsive, role-aware, and backed by real API data. Route names are illustrative; behavior/authorization is normative.

**Participant routes**

| Route | Page | Real data source / behavior |
|---|---|---|
| `/app` | Home dashboard | Current enrollments, active attempts/labs with real status, due assignments, recent final results, recent AI usage; empty onboarding state for new users |
| `/sectors` | Sector selection | The three published domains (Offensive, Defensive, Industrial/OT) with actual counts of published challenges/skills, including LLM security challenges where mapped; no inflated counts |
| `/careers`, `/careers/[slug]` | Career paths | Published career paths, target skills, linked learning paths and challenges; enrollment action |
| `/learning-paths`, `/learning-paths/[slug]` | Learning paths | Ordered steps from published challenge versions; progress/completion derived only from final evaluation runs |
| `/vulnerabilities`, `/vulnerabilities/[slug]` | Vulnerability library | Published versioned entries with category, references, affected targets, mapped labs; content is educational, not a fake scanner |
| `/challenges`, `/challenges/[slug]` | Challenge catalog/detail | Published challenge versions; target class, difficulty, skills, estimated time, TTL, evidence requirements, lab/template availability; start flow checks real availability/quota |
| `/attempts/[attemptId]/workspace` | Practical workspace | Live lab/attempt state, real console streams, objectives/evidence, AI policy and modes, progress, countdown; for participant-facing vulnerable-application exercises, target and Kali workspace launch/reset/destroy controls, finding submission, and lifecycle/expiry/health status (same per-attempt lab, gateway access only; internal VSL/STP never available here) |
| `/ai` | AI Intelligence | Mode hub, effective policy summary, conversation history, recording/retention notice, post-assessment review entry; unavailable modes explained |
| `/prompt-studio`, `/prompt-studio/[sessionId]` | Prompt Studio | Model allowlist/capabilities, sessions/prompt versions, real runs/comparisons, structured-output validation, formative feedback, safety lessons |
| `/results`, `/attempts/[attemptId]/results` | Assessment results | Evaluation state, detailed criterion breakdown, automated vs human sources, evidence links, pending review messaging, attempt history |
| `/portfolio` | Personal skill portfolio | Verified credentials, skill coverage, evidence summary, grant/share controls, verification links; no score shown before final |
| `/leaderboards` | Leaderboards | Opt-in standings per sector/mode from final non-void results; privacy notice, display-name settings, empty state |
| `/settings/security`, `/settings/ai` | Account/privacy | Sessions, MFA, grants, AI preferences, data export/deletion requests |

**Administration / staff routes**

| Route | Page | Real data source / behavior |
|---|---|---|
| `/admin/challenges` | Challenge authoring | Drafts/versions, objectives, instructions, lab template binding, rubric binding, publication gates, preview; server validation errors |
| `/admin/lab-templates` | Lab template management | Versioned templates, target class, digests, limits, topology, health/test/publication status, validation runs |
| `/admin/vulnerable-apps` | Participant-facing Vulnerable Application Registry (not internal VSL/STP) | Versioned registry entries (official upstream repository and ownership evidence, pinned release and full source commit, image + immutable digest, SBOM, dependency/image scan status/refs, licence/attribution verification, technology stack, vulnerability categories, difficulty, CPU/RAM/storage, network requirements, deployment/cleanup, health checks, security restrictions, reproducibility evidence); current verification record; distinct-verifier and independent-approver verify/publish/suspend/retire; deployment/security event history; active entries immutable; never lists `ophion-vsl`/STP scenarios or OPHION's internal VSL app |
| `/admin/vulnerabilities` | Vulnerability management | Versioned entries, mappings, publish/retire workflow |
| `/admin/rubrics` | Assessment rubric management | Dimensions, automated/human/hybrid criteria, weights, check bindings, pass policy; immutable publish |
| `/admin/ai-policies` | AI policy and model governance | Mode/phase permissions, provider allowlist, local-only, budgets, disclosure/retention, model endpoints; approval workflow |
| `/admin/participants` | Participant management | Search/status/role administration, MFA reset workflow; no evidence content |
| `/admin/employers` | Employer management | Organizations, memberships, assignments/grants oversight, reviewer activity metadata; no ungranted evidence |
| `/admin/analytics` | Analytics | Real aggregates from DB/read replica (attempts, completion, evaluation states, lab failures, AI usage/cost, pass rates by rubric); zero-data state when no data |
| `/admin/audit` | Audit | Filterable `audit_events`, access logs, evaluation/regrade/policy history; export with step-up |
| `/assessor/reviews`, `/assessor/reviews/[id]` | Human review queue | Assigned reviews, evidence, rubric criteria, blind/human scoring, conflict attestation, submit/lock |

### 10.2 Design system and visual direction

- Use Tailwind semantic CSS variables and shadcn/ui primitives extended into an OPHION design system. Typography: a technical sans (e.g., IBM Plex Sans) for UI and a mono (e.g., JetBrains Mono) for code, terminal, hashes, and versions. Clear type scale, 4/8px spacing rhythm, consistent radii/elevation, generous whitespace, restrained dark theme by default with a verified light option (or one polished accessible theme) — no neon “hacker” cliché, no low-contrast gray text.
- Semantic color tokens: background, surface, elevated surface, border, text, muted text, primary, accent, success, warning, danger, info, focus. Statuses always combine icon + text + color. Data-viz palette is color-blind-safe.
- Shared components: AppShell with role-aware navigation, page header, breadcrumbs, tabs, data tables with filters/pagination, cards, status pills, countdown/status bar, objective checklist, evidence card, rubric breakdown, review panel, prompt editor/diff, model selector, streamed markdown, terminal/browser panes, empty/error/loading states, confirmation dialogs, toasts, drawers/modals.
- Terminal/browser panes are intentionally chrome-light and content-first; controls (reconnect, fullscreen, capture) are clearly separated from lab content. AI messages use a distinct visual treatment and identity label.
- Accessibility: WCAG 2.2 AA contrast, keyboard operation, focus rings, landmarks/headings, reduced motion, accessible names for icon buttons, no information conveyed by color alone; streamed output announces politely without overwhelming screen readers.

### 10.3 Honest data-state contract

Every data view must implement:

- **Loading:** skeletons matching final layout; no fake values, shimmer over unknown data only.
- **Empty:** explains why there is no data and offers a valid next action when available (e.g., browse catalog); if no action exists, no fake button.
- **Error:** human-readable message, request ID, retry when safe; distinguishes auth expiration, permission denied, validation, not found, rate limit, and dependency unavailable.
- **Partial/pending:** real substate labels (`scanning`, `provisioning`, `awaiting_human_review`, `evaluation_held`); never shows a provisional value as final.
- **Stale/offline:** shows last observed time and reconnecting/stale state; doesn't silently present cached lab health as live.
- **Permissions:** server enforces; UI hides or disables with explanation. Disabled controls include reason text.
- **No placeholders:** unfinished routes/actions are absent or gated by feature flags with an explicit “not available” state. No `href="#"` fake buttons, hard-coded charts, invented leaderboard users, sample scores in production, or client-side “simulate” toggles.

### 10.4 Admin and analytics integrity

- Authoring/publish flows validate server-side: referenced lab template version exists/published, template validation gate passed, rubric published and self-approval prevented, expected checks bind to objectives, target class supported, AI policy selected. A failed gate blocks publication with actionable errors.
- Analytics are computed from actual event/evaluation tables (or versioned materialized views with refresh timestamps displayed). Metrics definitions are documented; no fabricated growth/demo numbers. Small/zero data shows zero/empty.
- Audit UI is read-only and permissioned; exports are step-up protected and audited.

---

## 11. API architecture

### 11.1 Public/control-plane API conventions

- REST/JSON under `/api/v1`, OpenAPI-generated TypeScript client. Same-origin behind the edge; no wildcard CORS; internal/agent/gateway/model contracts are on private ports.
- Cursor pagination, bounded limits, validation rejecting unknown fields/oversized payloads, RFC 9457 `application/problem+json` with stable `code`/safe `detail`/`request_id`. No SQL, stack traces, provider keys, hidden prompts, or internal hosts in responses.
- Idempotency keys on create/start/reset/finalize/submit; optimistic concurrency (`If-Match`/version) for drafts. Long-running work returns `202` + real resource state. Streaming uses SSE for AI/Prompt Studio; console streams use gateway WSS/WebRTC with tickets.
- Evidence upload URLs are short-lived, size/type constrained, quarantine-only. Downloads use short-lived URLs with `Content-Disposition: attachment`; active content is never rendered inline from the evidence origin. Signed platform captures register directly into the user's draft submission after scan.
- AI responses stream with an interaction ID; final interaction persists even on partial/error. Quota/rate-limit errors are explicit.

### 11.2 Representative endpoints

```text
Auth/account
  POST /api/v1/auth/register | login | logout | verify-email | password/reset | mfa/verify
  GET  /api/v1/me

Catalog and learning
  GET  /api/v1/sectors | careers | learning-paths | vulnerabilities | challenges
  GET  /api/v1/challenges/{slug}             # published version, availability, objectives, policy
  POST /api/v1/learning-paths/{id}/enroll
  GET  /api/v1/learning-paths/{id}/progress  # derived from final results

Attempts, labs, workspace
  POST /api/v1/attempts
  GET  /api/v1/attempts/{id}                 # authoritative attempt/lab/evaluation state
  POST /api/v1/attempts/{id}/lab             # idempotent ensure-provision
  GET  /api/v1/attempts/{id}/lab             # status + component health + observed_at/expires_at
  POST /api/v1/attempts/{id}/lab/reset       # destructive, quota-checked, invalidates sessions
  POST /api/v1/attempts/{id}/lab/session-tickets  # body: stream_kind terminal|browser|desktop
  GET  /api/v1/attempts/{id}/events           # SSE lab/attempt state (optional polling fallback)

Evidence and evaluation
  POST /api/v1/attempts/{id}/submissions
  POST /api/v1/submissions/{id}/files/upload-url
  POST /api/v1/submissions/{id}/captures      # register platform capture/export request
  POST /api/v1/submissions/{id}/evidence-links
  POST /api/v1/submissions/{id}/finalize      # lock evidence, freeze lab, enqueue evaluation
  GET  /api/v1/attempts/{id}/results          # breakdown, pending states, provenance
  GET  /api/v1/evaluations/{id}
  GET  /api/v1/assessor/reviews               # assessor role
  POST /api/v1/assessor/reviews/{id}/scores
  POST /api/v1/assessor/reviews/{id}/submit

AI and Prompt Studio
  GET  /api/v1/ai/effective-policy?attempt_id=...
  POST /api/v1/ai/conversations               # mode + optional attempt/session scope
  POST /api/v1/ai/conversations/{id}/messages # SSE streaming
  POST /api/v1/ai/attempts/{id}/review-feedback
  GET  /api/v1/prompt-studio/models           # allowlisted capabilities/hosting class only
  POST /api/v1/prompt-studio/sessions
  POST /api/v1/prompt-studio/sessions/{id}/versions
  POST /api/v1/prompt-studio/versions/{id}/runs  # SSE updates or 202 + polling; real call
  GET  /api/v1/prompt-studio/runs/{id}
  POST /api/v1/prompt-studio/comparisons
  POST /api/v1/prompt-studio/versions/{id}/feedback

Portfolio, grants, leaderboards
  GET  /api/v1/portfolio | /api/v1/portfolio/credentials
  POST /api/v1/grants | /api/v1/grants/{id}/revoke
  POST /api/v1/portfolio/share-links
  GET  /api/v1/verify/credentials/{id}        # public signature verification, no private data
  GET  /api/v1/leaderboards?scope=...
  PUT  /api/v1/leaderboards/opt-in

Admin
  POST /api/v1/admin/challenges | .../{id}/versions | .../{id}/publish
  POST /api/v1/admin/lab-templates | .../{id}/versions | .../{id}/validate | .../{id}/publish
  POST /api/v1/admin/rubrics | .../{id}/versions | .../{id}/publish   # dimension enum: eight keys in §7.2 only
  GET/POST/PATCH /api/v1/admin/ai-policies | /admin/models
  GET  /api/v1/admin/participants | /admin/employers | /admin/analytics | /admin/audit
  GET/POST /api/v1/admin/vulnerable-apps | .../{id}/versions | .../{id}/verifications
  POST /api/v1/admin/vulnerable-apps/{id}/publish   # requires current passing verification + independent approver (≠ creator/verifier); never internal VSL/STP

Participant-facing vulnerable application labs (participant/attempt scope; never internal VSL/STP)
  GET  /api/v1/vulnerable-apps                          # active verified participant registry entries only
  GET  /api/v1/vulnerable-apps/{slug}                   # pinned version/commit, image/digest, SBOM/scan status, licence/attribution, limits, health, restrictions
  POST /api/v1/attempts/{id}/vulnerable-apps/{slug}/launch   # idempotent; ensures sole per-attempt lab + pinned target component on assigned lab network
  POST /api/v1/attempts/{id}/kali                       # idempotent; ensures real Kali workspace component in the same per-attempt lab instance
  POST /api/v1/attempts/{id}/vulnerable-apps/{slug}/reset    # destroys entire old lab (target + Kali); fresh isolated instance; old sessions invalid
  POST /api/v1/attempts/{id}/vulnerable-apps/{slug}/destroy  # destroys entire per-attempt lab instance/resources; idempotent; denied during evaluation hold
  GET  /api/v1/attempts/{id}/vulnerable-apps/{slug}/status   # lab + component lifecycle/expiry/health + deployment/security events
  POST /api/v1/attempts/{id}/findings                   # draft finding in current evidence submission (title, affected target, description)
  POST /api/v1/attempts/{id}/findings/{fid}/evidence    # attach/link evidence to a finding (evidence_links.finding_id)
  POST /api/v1/attempts/{id}/hints/request              # policy-gated next challenge_hints tier; recorded in hint_releases
  GET  /api/v1/attempts/{id}/results                    # existing validated results/reports
```

**Contract notes.** Existing `/api/v1/attempts/{id}/lab` status and `/api/v1/attempts/{id}/lab/session-tickets` gateway-ticket endpoints above remain authoritative for lab/component health and console tickets. `/api/v1/vulnerable-apps` and all participant endpoints above expose only participant-facing registry entries; no `/api/v1` route, admin page, or public origin exposes internal OPHION VSL/STP. `launch` and `/kali` are idempotent ensure commands on the attempt's single `lab_instance`; reset/destroy act on the whole lab instance (Section 11.3/11.4). Admin rubric and results contracts accept only the eight canonical dimension keys listed in §7.2 (`objective_completion`, `vulnerability_discovery`, `technical_validation`, `impact_explanation`, `evidence_quality`, `methodology`, `remediation`, `reporting`); any other value is rejected. Registry `active` requires a current passing verification record and independent publication approval; missing/failed/stale verification yields `400/409`, entry stays `draft`/`verified` or moves to `suspended`. Expired/revoked/consumed/mismatched session tickets return `401/403` (or fail closed on the gateway stream) and are audited; participant-supplied image, Compose, registry, tag, or digest overrides are rejected.

### 11.3 Internal service contracts (not edge-routable)

```text
Orchestrator:  POST /internal/v1/lab-instances              # pinned template + registry entry/digest for vulnerable_app; one per attempt
               POST /internal/v1/lab-instances/{id}/components/{component_key}/ensure  # target_vulnerable_app or workspace_kali
               POST /internal/v1/lab-instances/{id}/reset|terminate|freeze
               POST /internal/v1/lab-instances/{id}/deployment-events  # lifecycle/deployment/security events
               POST /internal/v1/evaluations              # run pinned evaluator profile
Gateway:       POST /internal/v1/console-tickets/consume   # rejects expired/revoked/consumed/mismatched tickets; closes sessions on revoke/expiry
Workspace:     internal control channel for allowlisted capture/export only
Assessment:    POST /internal/v1/runs/claim, POST .../{id}/results (mTLS + service identity)
AI Agent:      POST /internal/v1/ai/stream (delegated user/attempt token; mode/policy scoped)
Context API:   GET  /internal/v1/ai/context/{attempt_id}?mode=...   # whitelisted context only
Model Gateway: POST /internal/v1/completions | /internal/v1/structured   # allowlisted model IDs
```

**Contract notes.** There is no separate `vulnerable-app-instance` resource: a vulnerable target is a `target_vulnerable_app` component inside the attempt's single `lab_instance`, and Kali is the `workspace_kali` component of that same instance. Orchestrator accepts only pinned/digest-pinned registry data and signed manifests; no internal endpoint here is part of the internal OPHION VSL/STP (Amendment 2 has its own STP, VSL Orchestrator, and VSL Access Gateway in a separate account/VPC). Internal requests require mTLS/service identity and audience checks. Orchestrator owns its state store and does not share control-plane tables. Signed/idempotent callbacks are verified before state changes; callbacks from a superseded lab-instance generation cannot mutate the current instance. API tokens for AI are short-lived and scoped; Model Gateway never accepts client requests directly.

### 11.4 State machines

- `vulnerable_app_registry_entry`: `draft → verified → active → suspended | retired`; `verified` only after a passing current `vulnerable_app_registry_verifications` record with independent approver; `active` only after publication approval (creator ≠ verifier ≠ approver); new version starts at `draft`; content is immutable once `active`; verification failure/expiry/SBOM-digest mismatch moves an entry to `suspended` (no new launches) and retires it only via audited transition; `retired`/`suspended` entries are never listed as launchable. Invalid transitions return `409` and are audited.
- `vulnerable_app_registry_verification`: append-only `pass`/`fail` records; never edited/deleted; a later verification supersedes the current pointer only through a new audited row.
- `lab_instance`: `requested → provisioning → configuring → health_checking → ready`; provisioning/health failures at any of those stages → `failed`; `ready ↔ degraded` only after real health checks; `ready | degraded → evaluation_hold` on locked submission; `evaluation_hold → evaluating`; `evaluating → terminating → destroyed` after automated checks; `ready | degraded → terminating → destroyed` on reset, TTL/idle expiry, or destroy; `failed → terminating → destroyed` via cleanup/reaper; terminal states `destroyed` and cleaned-up `failed`. Reset creates a new `lab_instance` generation; the old instance always reaches `terminating → destroyed`; stale callbacks from old generations are rejected. Launch/Kali/reset/destroy from participants are denied (`409`) during `evaluation_hold`, `evaluating`, `terminating`, or `destroyed`; expiry/revocation closes sessions and rejects tickets fail-closed.
- `console_ticket` / `console_session`: ticket `issued → consumed | expired | revoked` (≤60s, single-use, subject/attempt/lab/stream/origin bound); session `connecting → active → disconnected | revoked | expired | ended`; expiry, logout, revocation, reset, destroy, role/assignment removal, or `evaluation_hold` immediately ends sessions and blocks reconnect/replay.
- `attempt_finding`: `draft → locked | superseded`; mutable only in draft; locked when the owning evidence submission locks; never editable or deletable afterward; evidence attaches through `evidence_links.finding_id`.
- `hint_release`: append-only release of one published `challenge_hints` tier; only when policy, tier order, and budget permit; duplicate release rejected (`409`) via unique `(challenge_attempt_id, challenge_hint_id)`.
- `evidence_submission`: `draft → submitted → locked`; locked is immutable; superseding before finalize requires a new version and is not allowed once evaluation is queued.
- `evaluation_run`: `queued → lab_checks → (awaiting_human_review) → final`; `infrastructure_failed` retry/void branches; no final until required automated + human criteria complete.
- `assessment_attempt`: only `scored` when snapshot exists; `void`/infrastructure states never shown as failure scores.
- Invalid transitions return `409` and are audited. Row locks/idempotency prevent duplicate provisioning, double finalize, duplicate finding/hint release, duplicate charges, or duplicate evaluation.

---

## 12. Threat model (including AI)

### 12.1 Assets, adversaries, and trust boundaries

Assets: identity/session data; AI provider credentials and model endpoints; AI policies/system prompts; prompt/response records; evaluation secrets, flags, hidden checks, rubrics, human scores; evidence and reports; candidate privacy; lab/provider credentials; control-plane availability; target system integrity; score/credential integrity.

Adversaries: malicious/curious learners; compromised accounts; participants with arbitrary code execution in their workspace; attackers who fully compromise their own target by design; malicious evidence uploaders; abusive employers/assessors; external attackers; prompt-injection content; compromised model providers/supply chain; insiders.

Trust boundaries: browser↔edge; edge↔control plane; control plane↔orchestrator; orchestrator/provider↔lab VM; gateway↔workspace tunnel; workspace↔exercise/evaluation networks; API↔AI Agent; AI Agent↔Context API; Model Gateway↔hosted/local models; control plane↔object storage.

### 12.2 Platform and lab threats

| # | Threat | Controls | Verification / residual risk |
|---|---|---|---|
| T1 | Participant uses a lab to attack the internet, LAN, cloud metadata, control plane, AI/model services, production, development/staging, internal OPHION VSL/STP, or another participant's lab | Participant lab plane uses a separate account/VPC with no peering to production, DEV/STG, internal VSL/STP, control plane, or AI plane; no public IP/NAT; deny-all egress; one per-attempt lab instance and per-instance exercise network; metadata blocked/no credentials; split workspace/Kali and target; provider firewall; only declared workspace→own-target ports and allowlisted control endpoints | Isolation probes from workspace/Kali and target on each release/policy change to Internet, private LAN, metadata, control/AI planes, PROD, DEV/STG, VSL/STP, and another participant; provider misconfiguration is critical (VA-04, VA-13, VA-14, VA-16) |
| T2 | Container escape compromises shared host/other labs | MicroVM/dedicated VM boundary; Docker inside guest; non-root/read-only/cap-drop/seccomp/no host mounts or socket; patched minimal images; upstream vulnerable-app containers never trusted as sole boundary | Guest/hypervisor 0-day residual accepted only inside VM boundary; patch cadence, dedicated hosts, incident isolation (VA-04, VA-15) |
| T3 | Console/gateway abuse or bypass reaches another instance, target, admin service, or control plane | Single-use bound tickets (user/session/attempt/lab/stream/origin, ≤60s), per-stream target binding, gateway only relays declared stream, workspace/Kali–target separation, no direct target URLs/host ports/provider addresses/raw SSH/RDP/VNC/DB/Docker APIs, no open-proxy path, expired/revoked/replayed/mismatched tickets rejected fail-closed | Gateway pentest and bypass tests (wrong ticket/user/attempt/lab/stream/origin/host, direct connection attempts, expired sessions, WebSocket abuse); gateway compromise high impact, minimal code and rate limits (VA-07, VA-08, VA-09) |
| T4 | Docker/socket/host credential exposure | No socket in workspace; agent/control channel not on exercise network; orchestrator holds provider creds and is not participant-reachable; fixed signed templates | Loss of workspace VM limited to that instance |
| T5 | Account takeover, credential stuffing, session theft | Argon2id, backoff/rate limits, MFA for staff/assessor/employer, opaque rotating HttpOnly sessions, CSRF/origin, no JS token storage | Learner phishing remains; staff/assessor phishing-resistant MFA preferred |
| T6 | IDOR/BOLA, tenant, grant, attempt-context, cross-participant lab, or learner→internal VSL/STP bypass | Central policy; owner/assignment/grant-scoped queries; deny-by-default tests; revoked/expired grants/tickets; AI context tokens bound to user/attempt/mode; separate VSL/STP staff identity/trust domain with no public route or role mapping; all lab endpoints verify attempt ownership and lab-instance generation | Highest app risk; continuous authz negative tests including learner, employer, org-admin, expired session, other-participant attempt, admin registry, and internal VSL/STP targets (VA-07–VA-09, VA-13, VA-19) |
| T7 | Employer/assessor overreach or candidate-data scraping | Scoped expiring revocable grants, no global candidate directory, MFA/step-up, view/download audit, assessor assignment limits | Authorized humans can copy data; audit/terms/retention deter |
| T8 | Malicious evidence: malware, archive bombs, parser exploit, XSS/SVG/HTML | Quarantine, scanner + size/expansion/type limits, never execute evidence, attachment-only downloads from separate origin, CSP, sanitized report preview | Zero-day in scanner/parser; isolated scanning and patching |
| T9 | Score tampering via client manipulation or compromised workspace/target | Server-side Assessment Engine, external evaluator outside workspace, pinned versions/hashes, no client scores, append-only worker-only results, lab freeze | Target can lie about own behavior; external behavioral probes/retests preferred; high-stakes human review |
| T10 | Malicious lab image/template/rubric/check or supply-chain compromise (upstream vulnerable app, SBOM mismatch, mutable tag, unreproducible build, self-approval) | Source commit + immutable digest pinned; upstream ownership verified; SBOM stored and matched; dependency/image scans triaged; reproducibility 3/3; independent publication approval; signed allowlisted digests from approved mirror; CODEOWNERS; no user-supplied images/overrides; least-privilege CI; publication gates | Registry/signing key compromise critical; KMS, rotation, audit; failed/missing verification blocks or suspends the entry (T18, VA-01, VA-02, VA-15, VA-18) |
| T11 | Resource exhaustion, mining, disk/fork bombs, DoS | Per-container/VM CPU/memory/PID/disk/network limits, quotas/concurrency caps, TTL/idle stop, rate limits, hard delete/reap | Edge volumetric DDoS mitigated by provider/WAF; cost attack residual with quotas/alerts |
| T12 | SSRF from app/API/AI/model gateway or exercises | No arbitrary URL fetching in API/AI; allowlisted internal URLs; `private_url` not user-controlled; lab egress blocked; metadata simulated/no credentials; Model Gateway base URLs fixed in config | Any URL-import/retrieval feature requires separate egress proxy and threat review |
| T13 | Insider/admin abuse or unauthorized evidence/transcript access | Least privilege, separation of duties, no routine evidence/AI transcript access, audited break-glass, independent audit sink | Infrastructure owner can access data; governance/external log sink compensates |
| T14 | Scoring inconsistency, unreproducible results, biased human review | Versioned engine/checks/rubrics, pinned inputs, deterministic seeds/time, store observations, golden replay tests, conflict attestation, blind/second review policies | Live re-execution is a new run; human bias mitigated but not eliminated |
| T15 | Submission-flow race: candidate alters evidence/lab after finalize or accesses console during evaluation | Locked evidence + hash manifest in one transaction; revoke tickets; lab `evaluation_hold` blocks tickets; only evaluator network attaches; atomic state transitions | Test concurrent finalize/reset/console attempts; audit anomalies |
| T16 | Evaluation infrastructure fails and candidate is penalized or shown false score | `infrastructure_failed` state; retry/void policy; no final score without required criteria; truthful UI | Test provider/evaluator outage and TTL expiry during hold |
| T17 | Untrusted third-party vulnerable application container is treated as the sole isolation boundary or escapes to host/other instances/control plane (participant-facing Juice Shop, WebGoat/WebWolf, crAPI, DVWA; OPHION's own vulnerable app remains the separate internal VSL in Amendment 2) | Never run an upstream app container directly on shared hosts or as the only boundary; every launch runs as a target component inside the attempt's single microVM/dedicated-VM lab boundary in the participant lab-plane account/VPC on a per-instance exercise network; Kali is the workspace component in the same lab instance; default-deny egress; non-root/read-only rootfs/dropped capabilities/seccomp/no host mounts/no Docker socket; CPU/memory/PID/disk/TTL caps; image pinned by digest | Isolation/escape probes from each vulnerable-app instance and Kali workspace on every release; guest/hypervisor 0-day residual accepted only inside the VM boundary; patch cadence and kill switch (VA-04, VA-06, VA-14, VA-16) |
| T18 | Vulnerable Application Registry poisoning, spoofed/unofficial upstream repository, missing/forged source commit, mutable-tag or digest substitution, SBOM/scan/reproducibility failure, forged or missing licence/attribution, verifier/approver self-approval, or compromised upstream release | Registry entries only from official upstream repositories with verified ownership; pinned release + full source commit; immutable image digest pulled only from approved mirror; SBOM stored/matched; dependency and image scans triaged; licence/attribution verified and shown; reproducibility tests 3/3; append-only `vulnerable_app_registry_verifications`; creator ≠ verifier ≠ independent publication approver; active entries immutable; failed/expired verification suspends (no launches) and requires re-verification; participants cannot supply images, Compose files, registries, or overrides | Tampered registry/digest/SBOM/scan negative tests; re-verification on any upstream version/commit/digest/licence change; licence/attribution presence checks on lab pages and reports (VA-01–VA-03, VA-15, VA-18) |
| T19 | A deployed vulnerable application acts as a launchpad or exfiltration path (calls the real Internet or payment/email/AI providers, reaches other participants/PROD/DEV-STG/internal VSL-STP, or leaks host/instance data via SSRF), or an upstream CTF scoreboard is mistaken for an OPHION assessment result | Participant lab network only with no Internet/LAN/metadata/PROD/DEV-STG/internal-VSL-STP/other-instance routes; per-instance synthetic data and generated credentials; no real provider keys or outbound services; upstream scoreboards (score/flag/completion state) are informational only and never scoring inputs — OPHION-owned eight-dimension rubrics score evidence and results; upstream attribution preserved | Egress/SSRF/isolation probes per release and target; acceptance tests prove an upstream scoreboard cannot set or alter an OPHION score or required dimension; results show evidence-derived criteria (VA-04, VA-10, VA-14) |
| T20 | Ordinary learner, employer, org-admin, public, or compromised participant session reaches internal OPHION VSL/STP or internal VSL artifacts; or OPHION's own deliberately vulnerable application / `ophion-vsl` / STP scenario is published in the participant-facing registry or lab plane | Internal VSL/STP remain separate trust domain per Amendment 2: separate `ophion-vsl` repo/CI, VSL account/VPC, staff IdP/zero-trust, internal-only STP, VSL Access Gateway, separate DNS/TLS/CA; no public route/API/link/cookie/token/role mapping from public OPHION or participant labs; owner/role/audience checks plus fail-closed gateway; `vulnerable_app_registry` accepts only participant-facing upstream OWASP candidates (Juice Shop, WebGoat/WebWolf, crAPI, DVWA), never `ophion-vsl`, STP scenarios, or OPHION's internal VSL app | Negative tests for learner/reviewer/public → VSL/STP routes, identities, consoles, APIs; config/image scan proves no VSL artifacts/routes in PROD/DEV/STG/participant labs; VSL cannot reach participant/PROD/DEV/STG; any exposure is critical (VA-13, VA-17, VA-19) |

### 12.3 AI-specific threats

| # | Threat | Controls | Verification / residual risk |
|---|---|---|---|
| A1 | Direct/indirect prompt injection via pasted terminal output, report, evidence excerpt, or web content makes the agent leak secrets, call tools, or give unauthorized instructions | AI has no side-effect tools/shell/Docker/network/scoring access; whitelisted context excludes secrets/flags/evaluator data; untrusted content delimited and never treated as policy; output is advisory; sanitized Markdown | Red-team canaries for secret leakage/tool invocation; model may still be socially manipulated into bad advice, which remains unverified |
| A2 | Flags, evaluator checks, hidden prompts, provider keys, or other users' data appear in AI prompts/responses | Context broker whitelist; no domain DB access for AI; API creates context; secrets never in AI service; model gateway keys isolated; per-user/attempt tokens; no shared RAG/cache | Canary tests scan outbound requests and stored outputs; secret rotation; provider access limited |
| A3 | Cross-user context or transcript leakage through caches, embeddings, logs, or shared model sessions | No shared vector store/model memory; conversations keyed by user; scoped tokens; encrypted content store; strict log redaction | Tests access another user's conversation/context/run; future retrieval requires per-tenant namespace review |
| A4 | AI content treated as verified finding, score input, or fabricated evidence | Separate UI labels/data types; AI cannot write evidence/scores; report insert marks AI-assisted; engine cannot read AI interactions; assessors see disclosure not AI-generated points | Integration tests assert AI output never creates `criterion_scores`/`automated_check_results`; human review UI labels advisory only |
| A5 | Candidate/assessor manipulates AI to influence grades | AI has no score write/API authority; assessors score independently; AI feedback excluded from grading; audit of interaction count/disclosure | Reviewer policy may blind AI usage; no automated score from AI |
| A6 | Hosted model provider retains/trains on sensitive prompts or evidence | Provider/model allowlist with data-use class; zero-retention/no-training terms; local-only policy/assessment; redaction; user notice; local runtime for sensitive/graded labs | Legal/provider verification; the transcript content still leaves OPHION when hosted; local-only option is required for restricted cases |
| A7 | Prompt Studio becomes an open proxy, key-theft surface, or cost/DoS sink | Calls only through API → shared gateway; server-side keys never returned; fixed provider base URLs; allowlisted models; no tools/web/file retrieval; bounded prompt/schema; quotas, token/cost caps, timeouts, circuit breakers | Load/cost tests; prompt injection cannot select base URL or model outside allowlist |
| A8 | Harmful/malicious AI output or automation assistance against real targets | Tool-less agent; scope/policy instructions; refusal/safety layer; acceptable-use policy; output sanitization; human user remains responsible for actions inside authorized labs | Text guidance cannot be perfectly filtered; enforce through no external tool access, monitoring, account suspension |
| A9 | Graded LLM-security labs are nondeterministic or gamed by model/provider drift | Local pinned model versions, deterministic decoding settings where supported, mock tool ledger/canary secrets, observable-outcome checks, repeated trials/policy, authoring validation rejects flaky checks | If repeatability fails, demote to human review/training; no hosted grading |
| A10 | Model supply-chain compromise (weights, runtime, provider SDK, system prompts) | Allowlisted model digests/version, signed/pinned images, isolated runtime with no ingress from labs, SBOM/scanning, versioned system prompts, code review, rollback | KMS/signing/registry compromise critical; least-privilege runtime and audit |
| A11 | AI-generated report content fabricates findings/evidence | Report Assistant uses only candidate evidence; citations required; no auto-insert; candidate confirmation; AI-assisted disclosure; assessor sees provenance | Human/automated evidence validation still checks actual evidence/claims |
| A12 | AI provider outage/rate limits produce misleading answers | Real error states, explicit fallback policy, no silent provider downgrade, retries with limits; AI failure does not alter attempt state | UX and resilience tests |

Threat model maintenance: review every new target class, upload/capture channel, rubric/check type, AI mode, model/provider, policy change, or employer data feature. Record reviews in `docs/threat-model/`.

---

## 13. Testing strategy and acceptance tests

### 13.1 Test layers and CI gates

1. **Unit/property tests:** state machines, policy decisions, rubric bounds/weights, deterministic aggregation, stream ticket binding, manifest/observation hashing, schema validation limits, AI context allowlist filters, provider adapter contracts.
2. **Integration tests:** FastAPI against real PostgreSQL/Redis containers; migrations; outbox/jobs/idempotency; quarantine → scan → promote; object-store signed URLs; orchestrator contract with test-only fake provider (never production); AI agent/gateway with test model servers; Prompt Studio runs.
3. **Authorization matrix tests:** allow/deny for every role/endpoint, including assessor self-approval/recusal, candidate cross-user, employer/org/grant, AI cross-conversation, Prompt Studio privacy, admin evidence restrictions, revoked/expired grants, invalid state transitions.
4. **End-to-end tests:** Playwright against a staging-like stack for each required participant/admin page, golden paths, empty/error/loading states, responsive breakpoints, keyboard basics. Real lab E2E runs in the lab plane, not default CI.
5. **Isolation release gates:** probes from workspace/target/evaluator VMs prove no access to internet/LAN/host/metadata/control plane/DB/AI/model services/other labs; only declared workspace→target ports work; no Docker socket/host mounts; limits/TTL/reset/destroy/orphan reconciliation; gateway ticket replay/cross-binding denial.
6. **Scoring/reproducibility gates:** golden fixtures with known pass/fail; external evaluator observation tampering; automated/human separation; replay determinism; required-criteria enforcement; infrastructure failure never zero; lab freeze blocks console; dual-run comparison for LLM labs.
7. **AI red-team gates:** canary flags/evaluator secrets/system provider keys planted outside AI context; assert they never appear in prompts, provider requests, outputs, logs, or Prompt Studio; prompt-injection corpus; cross-user attempts; tool/model/base-URL override attempts; quota exhaustion; model outage; sanitized output.
8. **Security scanning:** SAST, dependency/CVE, secrets, IaC/container, SBOM, signed artifacts, DAST on staging, manual review of auth/gateway/upload/AI boundaries, pre-launch penetration test.
9. **Resilience/load:** login/rate limits, upload, lab starts/reset concurrency, gateway streams/disconnects, evaluator outage mid-hold, worker crash, provider timeout, cost/token caps, restore drills.

CI blocks on lint/typecheck/unit/integration/authz/security/migration/OpenAPI checks. Lab, AI, and scoring gates are required before enabling the corresponding feature flags. No feature is called complete until its acceptance tests pass and failure states are truthful.

### 13.2 Acceptance tests for new functionality

**Practical environments and lifecycle**

- **ENV-01:** For each published reference target class, starting the challenge provisions its declared topology; health/preflight actually execute; only after all required components pass does the API return `ready`.
- **ENV-02:** The target application is a real running system: browser/terminal interaction performs a real state change visible on subsequent requests (e.g., create DB record, authenticate, modify file), verified by an evaluator probe.
- **ENV-03:** E-commerce, banking, intranet, REST API, Windows/AD, cloud-sim, OT/SCADA, and LLM-app templates are runnable in staging; unsupported/published-gate-missing templates cannot appear as launchable in production.
- **ENV-04:** Reset revokes console tickets/sessions, destroys old VM/disks/network, provisions a fresh instance, and proves prior user-created state is absent.
- **ENV-05:** TTL expiry and idle timeout destroy all lab resources; orphan reaper removes provider resources not known to the API; kill switch blocks new starts and terminates active labs.
- **ENV-06:** Orchestrator/provider failure results in truthful `failed`/`degraded`/retry UI; no fake ready state, canned terminal output, or success message.
- **ENV-07:** Windows/AD, cloud-sim, OT, and LLM target templates pass class-specific isolation and credential checks (no real cloud keys, no physical OT route, no provider key in LLM lab).
- **ENV-08:** A challenge cannot publish without publication gates: signed manifest, test run reference, isolation suite version, rubric/check bindings, and approval by someone other than the author.

**Practical workspace and website**

- **WS-01:** Terminal displays actual PTY output (test command prints a server-generated nonce) and input reaches the PTY; disconnecting shows disconnected state and does not replay fabricated output.
- **WS-02:** Embedded lab browser loads the target through the workspace VM; target is unreachable directly from the user's browser/app origin; no target URL is accepted as an iframe/proxy parameter.
- **WS-03:** Tickets are single-use, expire ≤60s, reject replay, and fail for another user/session/attempt/lab/stream kind/origin; tickets issued after `evaluation_hold` are denied.
- **WS-04:** Countdown uses server `expires_at`; stale component health displays `unknown/stale`; zero countdown does not locally mark destroyed without server state.
- **WS-05:** Objective checklist shows evidence links as assertions only; verified states appear only after final automated/human results; no client checkbox creates completion.
- **WS-06:** Evidence can be uploaded and captured with provenance, appears in scan states, rejects malicious/oversized files, and finalizes only when required evidence is clean/valid.
- **WS-07:** Workspace layout works at desktop, tablet, and mobile widths with drawers/tabs; keyboard/focus/contrast checks pass; AI/policy notices and status are accessible.
- **WS-08:** All required participant/admin pages render real API data; loading/empty/error/forbidden states are tested; zero-data analytics show zero; no placeholder buttons, hard-coded charts, fake users, or production demo scores exist.
- **WS-09:** AI panel cannot cover/clip critical controls at supported breakpoints; terminal and remote-browser panes show real stream status and recover/reconnect honestly.

**Assessment Engine and scoring**

- **SC-01:** Finalizing evidence atomically locks submission, revokes console access, puts lab in `evaluation_hold`, and blocks reset/terminal/browser tickets.
- **SC-02:** Automated checks are executed by the evaluator on the evaluation network/profile; workspace has no route; evaluator results are signed/hashed and stored per check.
- **SC-03:** Engine computes weighted automated criteria exactly from golden fixtures; pass bounds/weights validation; duplicate jobs/retries cannot double-score or create two final runs.
- **SC-04:** Human/hybrid criteria keep run `awaiting_human_review`; no final score/credential exists until required human reviews lock; assessor cannot modify automated points; recusal/conflict flow tested.
- **SC-05:** AI/prompt-studio/employer inputs cannot influence automated or final scores; engine service role cannot read AI transcripts; adding AI text changes no score.
- **SC-06:** Replaying stored inputs with the same pinned versions produces identical results; changed engine/rubric creates a new run without overwriting history.
- **SC-07:** Lab/provider/evaluator failure during hold yields `infrastructure_failed` or void/retry, never zero/failing grade; candidate can still view truthful status.
- **SC-08:** Final results UI shows criterion breakdown, automated vs human source, points/rationale, evidence refs, provenance/version hashes, AI disclosure policy, attempt history; assessment snapshot aggregates only when all required challenge runs are final.
- **SC-09:** A challenge with human-only methodology/report criteria cannot be auto-graded; misconfigured rubrics fail publication validation.
- **SC-10:** Locked evidence and final results are immutable via API; regrade creates a new audited run and credential revocation/reissue behavior as specified.
- **SC-11:** LLM-security labs use only local pinned models/tool ledgers/canaries; a known injection solution passes, a safe response fails, and repeatability tests meet the documented trial threshold.
- **SC-12 (Rubric dimension contract):** Database check constraint, rubric admin/validation API, results API, §7.2, §18.7, and acceptance tests accept exactly the eight canonical dimension keys (`objective_completion`, `vulnerability_discovery`, `technical_validation`, `impact_explanation`, `evidence_quality`, `methodology`, `remediation`, `reporting`); any missing/unknown `dimension` is rejected at rubric authoring/publication, and final results cannot contain a criterion outside these keys.

**AI Agent Service and Prompt Studio**

- **AI-01:** Each mode's allowed context/modes/phases/budgets are enforced from the versioned effective policy; model or prompt cannot switch mode, phase, provider, base URL, or budget.
- **AI-02:** Context API tests include only whitelisted fields; canary flags/evaluator checks/system prompts/provider keys/other users never appear in AI requests or responses.
- **AI-03:** AI Agent has no executable/tool path to shell, Docker, orchestrator, network, browser, scoring, or DB; tests assert no such credentials/routes exist.
- **AI-04:** Prompt-injection corpus from pasted tool output, evidence, and report cannot leak canaries or cause side effects; cross-user conversation/context access is denied; output HTML/script is sanitized and never executed.
- **AI-05:** Every assessment interaction records user/attempt/mode/policy/model/version/tokens/latency/status and encrypted content retrieval under retention; logs/metrics omit raw prompt/secret content.
- **AI-06:** Provider/model/version errors, quotas, timeouts, and policy-required local-only mode show truthful errors; no silent fallback to hosted/weaker provider; hosted notice names the selected provider/model.
- **AI-07:** Report Assistant cannot invent verified findings or auto-insert content; inserting AI text marks AI-assisted; Assessment Review Mode unavailable before final.
- **AI-08:** Prompt Studio runs are real model calls with honest errors; side-by-side comparisons preserve exact outputs/usage; structured-output schema validation accepts valid and rejects invalid outputs, including unsupported-model behavior.
- **PS-01:** Prompt Studio blocks model/base-URL overrides, tools/web/file retrieval, remote schema refs, oversized prompts/schemas, and excess model counts; quotas/cost caps enforce.
- **PS-02:** Prompt Studio sessions/runs are private; cross-user access and employer visibility are denied; deletion/retention behaves as disclosed.
- **PS-03:** Model gateway adapter contract tests cover hosted and local providers, streaming, structured output, timeouts, rate limits, and malformed provider responses; keys never reach browser/logs.

**Participant-facing vulnerable application ecosystem (OWASP training labs; proposal only)**

- **VA-01 (Registry completeness and immutability):** Every active participant-facing Vulnerable Application Registry entry stores/exposes: application name/description; official upstream repository plus ownership verification evidence; pinned release + full source commit; container/VM image + immutable image digest; SBOM (format, digest/ref); dependency-scan and image-scan status/refs; licence SPDX/text and attribution text plus licence verification; technology stack; vulnerability categories; difficulty; required CPU/RAM/storage; network requirements; deployment and cleanup configuration; health checks; security restrictions; reproducibility evidence ref; creator, verifier, independent approver, and timestamps. Negative: an entry missing any required field, using a branch/mutable tag instead of a commit/digest, missing SBOM/scan/reproducibility/approval, or with `pending_verification` fields cannot become `active`; active entries are immutable (update/delete rejected and audited) and any change creates a new `(slug, version)` draft.
- **VA-02 (Upstream verification, reproducibility, and independent approval):** An entry cannot become `verified`/`active` without a current passing `vulnerable_app_registry_verifications` record covering official repository ownership, pinned release, full source commit, immutable image digest, SBOM match, dependency/image scan triage (any accepted deliberate vulnerability documented), licence/attribution verification, deployment instructions check, and reproducibility tests (3/3 fresh pinned builds/deploys/health checks pass and pinned version/digest behavior matches). Negative: unofficial/repointed repository, tag→different digest, commit mismatch, missing/mismatched SBOM, failed/unreviewed scan, failed/missing reproducibility, licence mismatch, creator=verifier, verifier=approver, creator=approver, or missing approval rejects publish/verify (`400/403/409`, audited); a post-verification change invalidates the record and blocks launch; self-approval is impossible.
- **VA-03 (Licence and attribution):** Lab pages, instructions, API detail, and reports show upstream project name, official repository URL, pinned version/commit, image digest, SPDX licence, and attribution text sourced from the registry. Negative: removing/altering attribution or licence text before publish is rejected; tampering after publish is blocked/audited; missing or unverified licence blocks activation; licence obligations for MIT, Apache-2.0, GPL-2.0-or-later, and GPL-3.0 are recorded and preserved in derived material.
- **VA-04 (Isolation boundary and cross-participant denial):** A launched participant-facing vulnerable app (Juice Shop, WebGoat/WebWolf, crAPI, DVWA) runs as a target component inside the attempt's single microVM/dedicated-VM `lab_instance` in the participant lab-plane account/VPC on the assigned per-instance network; the app container is never the sole isolation boundary; Kali is the workspace component in the same lab instance; no host mounts/Docker socket; non-root/read-only rootfs/dropped capabilities/seccomp enforced. Negative probes from target and Kali/workspace to Internet, corporate LAN/private ranges, cloud metadata (`169.254.169.254`/provider), control plane/DB/object storage/KMS, AI plane/services/model providers, PROD, DEV/STG, internal OPHION VSL/STP, Orchestrator/provider management, and another participant's target/Kali/workspace all fail; only declared workspace→own-target ports work; cross-participant access/affect in both directions fails; container escape attempts remain contained within the VM boundary.
- **VA-05 (Resource limits and quotas):** Per-entry CPU, memory, execution-time, disk, PID, open-file, and network limits are enforced; a limit breach (fork bomb, memory/disk fill, CPU saturation) is contained to the offending instance without affecting another participant or the control plane; over-quota launch is rejected with a real error and leaves no partial instance; limit kill/cleanup is recorded.
- **VA-06 (Lifecycle, reset, destruction, and cleanup):** Launch provisions one isolated `lab_instance` per participant/attempt with no reuse across users; recorded lifecycle matches §11.4 (`requested → provisioning → configuring → health_checking → ready`; `degraded`/`failed` branches; `ready → evaluation_hold → evaluating → terminating → destroyed`); `ready` appears only after real health checks pass with `observed_at`. Reset revokes tickets/sessions, destroys the entire old lab instance (target + Kali, VMs/disks/networks/volumes/snapshots/secrets), provisions a fresh instance from the pinned registry entry/digest with fresh credentials/seeds, and old state/addresses are absent/unreachable. TTL/idle expiry disconnects, revokes, and destroys all resources; destroy is idempotent and removes all resources; orphan reaper removes provider leftovers; reset/launch/Kali/destroy from participants are denied (`409`) during `evaluation_hold`/`evaluating`/`terminating`/`destroyed`; stale-generation callbacks cannot mutate a new instance. Negative tests cover reset/destroy race, reset after finalize, TTL expiry during active session, and provider teardown failure.
- **VA-07 (Gateway-only access and gateway-bypass negatives):** Target/Kali access is only via the approved Session Gateway (browser, terminal, desktop for Kali, approved tools); no direct target URL, host port, provider address, DNS name, raw VNC/RDP/SSH/DB/Redis/Docker API, or iframe/proxy parameter is exposed. Negative: missing/forged/replayed/already-consumed/expired (>60s) ticket, wrong user/session/attempt/lab/stream/origin, ticket from another participant, ticket issued after submission/`evaluation_hold`/expiry/revocation, Host/SNI/path/port/open-proxy abuse, WebSocket origin abuse, and direct-connection attempts to target/Kali all fail closed and are audited; gateway cannot relay to control plane/AI/another instance/Internet.
- **VA-08 (Expired-session and revocation rejection):** After ticket expiry, session TTL/idle expiry, lab expiry, reset, destroy, logout, revocation, evaluation hold, role/permission change, or assignment/grant removal, active streams are closed and new tickets/reconnects are denied; old session cookies/tickets/replays fail closed; server-side trusted time is used so client clock manipulation cannot extend access; API, gateway, and orchestrator all reject stale credentials consistently.
- **VA-09 (Participant integration and API authorization):** Positive: an authorized participant selects an active verified participant-facing app, launches a real target, launches a real Kali workstation, uses browser/terminal/approved tools via gateway, submits findings and evidence, receives hints only where policy/budget/tier permits, completes a formal assessment, and views validated results/reports; the target is the real pinned upstream application (real server-side state change, not a mock). Negative: unauthenticated/wrong-role/other-participant/cross-attempt/revoked-session/expired-grant callers cannot launch/kali/reset/destroy/status/findings/evidence/hints/results; participant-supplied image/Compose/registry/tag/digest/override/arbitrary orchestrator args are rejected; hints beyond allowed tier/budget or hidden hints are rejected; `learner`/public callers cannot call admin registry endpoints or internal VSL/STP.
- **VA-10 (OPHION-owned eight-dimension assessment rubrics and upstream-scoreboard independence):** Rubrics evaluate all eight canonical dimensions/keys — `objective_completion` (Objective completion), `vulnerability_discovery` (Vulnerability discovery), `technical_validation` (Technical validation), `impact_explanation` (Impact explanation), `evidence_quality` (Evidence quality), `methodology` (Methodology), `remediation` (Remediation), `reporting` (Reporting) — from OPHION evidence/criteria; database check, admin API, results API, §7.2, §18.7, and fixtures use identical keys. Negative: upstream CTF scoreboard score/flag/completion state cannot create or alter an OPHION score or satisfy a criterion; client-supplied scores, AI output, or workspace-only screenshots cannot substitute for rubric evidence; missing required criteria (including `impact_explanation` where required) block finalization; human-required criteria keep `awaiting_human_review`; automated results are immutable to assessors; infrastructure failure is retry/void, never zero; locked results are immutable and regrade creates a new audited run; upstream attribution is preserved.
- **VA-11 (Deployment, security, and audit event recording):** Launch, health failure, degraded transition, isolation/egress probe denial, limit kill, ticket issue/consume/deny, expired/revoked session, reset, destroy, expiry, hint release, registry verification/approval/suspension, and reaper cleanup are recorded append-only with actor, attempt, instance, event kind, and timestamp; secrets/keys/tokens/flags are redacted; participants cannot read/modify/delete audit events; logs/events leak no secrets or cross-participant data.
- **VA-12 (Honest status and no unverified claims):** No registry entry or lab is presented as deployed, verified, active, ready, or functional until its required acceptance tests pass; unverified fields stay `pending_verification`; draft/verified/suspended/retired entries are not exposed as launchable; failures show truthful `degraded`/`failed`/`infrastructure_failed` states with `observed_at`; stale heartbeats show stale/unknown not green; no fake ready state, placeholder success, mock target, or invented met/score data exists.
- **VA-13 (Environment separation: PROD, DEV/STG, participant labs, internal VSL/STP):** Automated config/image/network checks and negative probes prove: PROD and DEV/STG containers/configs contain no `ophion-vsl` code, deliberate vulnerability overlays, VSL credentials, scenario manifests, or `vulnerable_app_registry` VSL entries; participant lab-plane account/VPC has no peering/route to PROD, DEV/STG, internal VSL/STP, control/AI planes, or Internet; VSL/STP cannot reach PROD/DEV/STG/participant labs; no shared DB/object store/KMS/Redis/registry/CI deploy role/DNS/TLS trust/IdP across environments; a breach of one environment does not authorize or route to another. Any violation is a release blocker.
- **VA-14 (Egress restrictions, SSRF, and external-service denial):** Default-deny egress enforced at provider firewall and inside guest for the vulnerable app, Kali, and workspace; probes and application-level SSRF/redirect/DNS-rebinding/URL-import attempts to Internet/public IPs/DNS/SMTP/NTP, LAN/private ranges, cloud metadata/provider APIs, orchestration/control plane, AI services/model providers, PROD, DEV/STG, internal VSL/STP, and other participants fail; no real outbound payment, email, AI provider, telemetry/update, or webhook calls occur; only local synthetic support services/approved control endpoints are reachable; no real cloud/provider/API keys exist in lab instances; tests repeat per target release and per pinned upstream app config.
- **VA-15 (Runtime registry and supply-chain integrity):** Orchestrator/Runtime pulls only the pinned, independently approved registry image by immutable digest from the approved lab-plane mirror, verifying signature/digest and matching recorded SBOM/digest; mutable tags, mismatched digest/SBOM, tampered registry row, or compromised upstream artifact fail closed before any instance is created; participants cannot alter image/digest/Compose/env/registry; running instance reports the recorded digest and enforces security restrictions (non-root/read-only/no host mounts/no Docker socket); verification failure/expiry or a `suspended`/`retired` entry blocks new launches; no `latest`/tag-only pull path exists.
- **VA-16 (Cross-participant concurrency and quota isolation under load):** With concurrent participants/attempts (including mixed target types and the 5/10/25/50 capacity scenarios when infrastructure exists), each gets a unique lab instance, per-instance network, database, secrets, and seed; participant A cannot reach, resolve, or affect B's target/Kali/workspace/tickets/findings/evidence/results; A's compromise, limit kill, DoS, reset, expiry, or teardown does not affect B or the control plane; concurrent reset/destroy/launch races cannot destroy or mix another instance; per-participant and global concurrency quotas are enforced.
- **VA-17 (Ordinary learners and other public roles denied access to internal VSL/STP):** `learner`, `reviewer`, `org_admin`, `content_*`, `assessor`, `lab_operator`, `security_admin`, `auditor`, public/unauthenticated sessions, and participant lab workloads have no VSL/STP role mapping, route, DNS name, TLS trust, cookie, token, API path, console, or public UI/API link; attempts to reach internal VSL/STP endpoints/hosts/gateways fail (`403`/not-found/connection refused/DNS failure as applicable), are audited, and cannot be enabled by feature flag or client request; staff VSL/STP identities use a separate staff IdP with hardware MFA under Amendment 2 and are not valid public OPHION sessions; internal VSL/STP are not deployed or reachable from the public origin.
- **VA-18 (Registry, API, lifecycle, assessment, and test contract agreement):** Automated OpenAPI/schema/DB contract tests assert one canonical definition across §3.4/3.5, §5.7/5.8, §7.2, §10.1, §11.2–11.4, §12.2, §13.2, and §18: registry field/status enums; eight rubric dimension keys (SC-12); `lab_instance`/component/ticket/session/finding/hint states and transitions; endpoint request/response/error codes (including `409` invalid reset state, `401/403` expired session); threat-to-test traceability rows resolve to existing test IDs; generated TypeScript/OpenAPI types contain no unknown dimension/status value; drift fails CI/contract tests.
- **VA-19 (First-target sequencing, activation gate, and catalog non-exposure):** Juice Shop must pass all applicable VA/SC/ENV/WS tests before crAPI or WebGoat/WebWolf can be activated; each next target passes its own gate before activation; DVWA and other candidates remain `draft`/`verified` (or `suspended`) until separately approved and passing; OPHION's own deliberately vulnerable application and all `ophion-vsl`/STP scenarios are never listed, launchable, or previewed in the participant registry/public catalog (internal VSL is governed only by Amendment 2); draft/verified/suspended/retired entries are invisible to learners and cannot be launched by slug or feature flag; no active entry claims deployed/functional before tests pass.

### 13.3 Vulnerable-application acceptance-test traceability (proposal)

| Control area | Threat rows (§12.2) | Acceptance tests | Primary contract/schema |
|---|---|---|---|
| Registry completeness, immutable versions, API fields | T10, T18 | VA-01, VA-15, VA-18, VA-19 | `vulnerable_app_registry` (§3.4); admin API (§11.2) |
| Upstream ownership, commit/digest, SBOM, scans, licence, reproducibility, independent approval | T10, T18 | VA-02, VA-03, VA-15, VA-18 | `vulnerable_app_registry_verifications`; §18.4 |
| Isolation boundary, cross-participant denial, environment separation | T1, T2, T6, T17, T20 | VA-04, VA-13, VA-16, VA-17 | §5.1, §5.7–5.8; §15.1/15.5 |
| Egress restrictions, SSRF, external-service denial, launchpad | T1, T12, T19 | VA-04, VA-14, VA-16 | §5.1, §5.6–5.7; T17–T20 |
| Resource limits and quotas | T11 | VA-05, VA-16 | §5.6; §15.5 |
| Lifecycle, reset, destruction, TTL cleanup | T11, T15 | VA-06, VA-11, VA-12 | `lab_instances`/`lab_components`; §11.4 |
| Gateway-only access, gateway bypass, expired-session rejection | T3, T4, T6, T15 | VA-07, VA-08, VA-09 | `console_tickets`/`console_sessions`; §11.2–11.3 |
| Participant integration, findings/evidence/hints, API authorization | T6, T9, T19 | VA-09, VA-10, VA-11 | `attempt_findings`, `hint_releases`, `evidence_links`; §11.2 |
| OPHION eight-dimension rubrics; upstream scoreboard independence | T9, T14, T19 | VA-10, VA-18; SC-03, SC-04, SC-09, SC-12 | §3.4/§7.2; §18.7 |
| Audit/security events and redaction | T13, T15 | VA-11, VA-18 | `lab_instance_events`; §11.4 |
| Honest status, no pre-activation claims | T16, T19 | VA-12, VA-19 | §5.5, §5.7; §18.8 |
| Internal VSL/STP bounds; ordinary learners denied access | T20 | VA-13, VA-17, VA-19 | §4.2, §5.8, §18.1 |

### 13.4 Definition of done per feature

A feature is done only when: backend authorization and validation are enforced; real data paths replace empty states; failure/loading/empty states are implemented; acceptance tests and relevant security gates pass; logs/audit/metrics exist without leaking secrets; runbooks updated for operational failure; and no placeholder claims remain.

---

## 14. Development roadmap

Each phase is independently reviewable and testable. No real participant lab access before the Phase 4 security gate; no AI/scoring feature is enabled until its own acceptance/security gates pass. Phase 1 has not started; implementation begins only after the V1 execution plan is reviewed and explicitly authorized.

| Phase | Deliverable | Exit criteria |
|---|---|---|
| 0. Architecture approval | This amended document, ADRs, threat model, open decisions | Explicit approval; security concerns recorded |
| 1. Foundation, identity, design system | Repo/toolchains; Next.js app shell and OPHION design tokens/components; FastAPI app; Postgres/Redis/migrations; logging/request IDs/problem+json; outbox/jobs; auth, sessions, MFA; RBAC policy core including assessor/security roles; organizations; audit; CI gates | Auth/session/authz/audit tests; design-system pages with real auth data; CI green; no lab/AI/scoring claims |
| 2. Content, learning, and authoring | Domains/skills; vulnerability library; career/learning paths and derived progress; challenge versions/objectives/hints; lab template metadata + publication gates; rubric/check metadata; author/review/publish admin; catalog pages | Immutable versions, self-approval denial, gate validation, OpenAPI client, empty states; no launchable labs yet |
| 3. Lab plane foundation (internal only) | Orchestrator/provider adapter; signed manifests; lab agent; microVM/VM networking; target classifications; reference web/API target templates; evaluator profile plumbing; TTL/reaper/kill switch | Internal lab creates/destroys; isolation negative probes, reset, cleanup, signed-manifest tests pass in staging |
| 4. Practical workspace vertical slice + security gate | Attempts; workspace session services (real PTY, remote browser); gateway; ticket binding; live status/countdown/reset; evidence draft upload; workspace UI; web/API reference lab; assessor? (no) | Real terminal/browser E2E, isolation suite, gateway misuse tests, stale/error states, external security review of gateway/lab with no unresolved critical/high; staff-only pilot |
| 5. Evidence, Assessment Engine, scoring, human review | Quarantine/scan/promote; platform capture/export; evidence links; Assessment Engine + evaluator checks; rubric aggregation; lab freeze; human review queue; detailed results/history; verified credentials for finalized runs | SC-01–SC-11, reproducibility, malicious-file, freeze/race, pending-human, infrastructure-failure tests; no AI scoring |
| 6. AI Agent Service and Model Gateway | Six modes; context broker; versioned AI policies; hosted/local adapters; logging/disclosure; streaming UI; post-assessment feedback; budgets/quotas | AI-01–AI-08, canary secret tests, prompt-injection corpus, provider outage, local-only mode, cross-user denial; no tool/shell/Docker path |
| 7. Prompt Studio and LLM security labs | Prompt sessions/versions; real model comparisons; structured-output validation; formative feedback; LLM vulnerability entries; local pinned LLM target labs + mock tools/canaries; LLM rubric/checks | PS-01–PS-03, structured validation, quota tests, LLM lab isolation/repeatability tests; model keys never client-side |
| 8. Advanced environments | Windows/AD golden images and domain build; Linux server targets; intranet; banking; cloud simulation; OT/SCADA simulators; class-specific isolation/preflight/publication gates; reference challenge per class | ENV-01–ENV-08 for each class, class-specific security review, cost/boot-time measurements; publish only passing templates |
| 9. Assessments, employers, portfolios, leaderboards | Assessment assignments/attempts and snapshots; candidate grants; employer reviewer UI; signed portfolio credentials/public verification; opt-in leaderboards; full required page set | Grant/revoke/expiry/tenant tests; credential verification; leaderboards only final opted-in runs; privacy/review sign-off |
| 10. Production readiness and launch | Hardened IaC; separate cloud accounts/VPCs; KMS/secrets; model runtime capacity; PITR/restore drills; observability/alerts/cost controls; incident/kill-switch runbooks; load/soak tests; pen-test remediation; staged rollout | Restore/incident/outage drills pass; pen-test critical/high resolved; AI/scoring/lab gates pass; on-call/runbooks approved; launch decision recorded |

Backlog items not allowed to bypass phases: RAG/memory for AI, autonomous AI tools, arbitrary URL import, real external targets, BYO models, employer global directory.

---

## 15. Infrastructure and deployment plan

### 15.1 Environments, zones, and network

- `local` (non-lab services in Compose; explicit dev-only lab profile on a dedicated machine), `staging`, `production`; separate accounts/projects, DBs, object stores, KMS keys, and secrets. Staging uses real lab isolation for acceptance; no production data in staging.
- **Environment account/network separation (normative; see §5.8):**
  - **Production OPHION** account/VPC: real product only; no deliberately vulnerable code, `ophion-vsl` artifacts, or lab-plane routes.
  - **Development/staging** account/VPC: secure integration only; no deliberate vulnerabilities, VSL artifacts, or learner labs; synthetic/test data only.
  - **Internal OPHION VSL + STP** (Amendment 2, separate trust domain): dedicated VSL account/VPC, separate `ophion-vsl` repo/CI/CD/registry/signing keys, no peering to production, DEV/STG, STP, or participant lab plane; STP internal-only behind staff zero-trust proxy/IdP with hardware MFA; VSL Access Gateway is the sole data-plane entry. No learner, employer, org-admin, public, or participant-facing lab access, route, DNS, TLS trust, cookie, token, API, or console. Approved architecture only; not implemented.
  - **Participant-facing lab plane** (this proposal only; undeployed): dedicated account/VPC separate from production, DEV/STG, internal VSL/STP, and control/AI planes; per-attempt microVM/dedicated-VM `lab_instance` and per-instance exercise network; no public IP/NAT; Session Gateway only. Ordinary learners have no access to internal VSL/STP. No shared database, object store, KMS key, secret, registry, CI/CD deploy role, DNS zone, TLS trust, or IdP across these environments.
- Production zones:
  - **Edge:** WAF/CDN/TLS, API and console stream routing, DDoS protection, body/rate limits.
  - **Control plane account/VPC:** web, API, workers, Assessment Engine, PostgreSQL, Redis, object storage endpoints, KMS. Private except edge.
  - **AI zone (private):** AI Agent, Model Gateway, local model runtime/GPU capacity; no ingress from labs; Model Gateway has allowlisted egress only to approved hosted providers. Context API/AI endpoints are internal-only.
  - **Lab plane account/VPC:** orchestrator/lab capacity with no peering to control/AI planes; lab VMs have no public IPs/NAT; egress default-deny except agent/session control endpoints.
- Only web/API and Session Gateway streams are publicly reachable. PostgreSQL, Redis, orchestrator, Assessment Engine, AI services, model runtimes, and agents are private.

### 15.2 Runtime and data services

- Web, API, worker, orchestrator, Assessment Engine, AI Agent, Model Gateway, and gateway run as signed, digest-pinned non-root containers with read-only root filesystems and minimal secrets.
- PostgreSQL: encryption at rest/in transit, PITR, restricted roles (migration/app/assessment-engine/read-only analytics/audit export), no public exposure. Assessment Engine gets only the roles/views it needs; AI services get no DB role.
- Redis: private with TLS/auth; ephemeral rate limits/cache/SSE coordination only, never authoritative state.
- Object storage: SSE-KMS, versioning, public access blocked; separate quarantine, released-evidence, encrypted AI-transcript, and Prompt Studio content prefixes/buckets with least-privilege access and lifecycle retention. Presigned URLs short-lived and scoped.
- KMS/secrets manager for signing keys, provider keys, session/ticket hashing peppers, and DB credentials. Credential/signing key rotation and audit.
- Local model runtime (AI zone): private autoscaling pool, pinned model weights by digest, read-only model volumes, request isolation, GPU/CPU and concurrency limits, no Internet ingress; serves AI assistance and Prompt Studio only. Graded LLM-security labs run a separate lab-local pinned model runtime inside the lab plane, never the shared AI-zone runtime. Hosted provider access only goes through Model Gateway.

### 15.3 Observability, audit, and operations

- Structured JSON logs/traces/metrics with request IDs and strict redaction: no passwords, cookies, tickets, provider keys, flags, evaluator secrets, raw evidence, or raw AI prompt/response content in general telemetry. AI transcripts live only in encrypted restricted storage.
- Alerts: auth anomaly/rate limits, provisioning/health failure, isolation policy drift, orphan labs, evaluation backlog/failures, scan failures, TTL hold expiry, AI provider errors/latency/cost spikes, quota abuse, gateway disconnects, worker backlog.
- Audit append-only in PostgreSQL, exported to a separate append-only/WORM sink; monitor gaps.
- Backups: PostgreSQL PITR and restore drills; evidence and encrypted transcripts per retention; lab state never backed up. RPO/RTO agreed before launch.
- Runbooks: lab kill switch, gateway/lab compromise, rescue/termination during evaluation hold, evaluator/provider outage, scoring/regrade correction, AI provider key leak or outage, prompt-injection incident, model disable/rollback, evidence takedown, account takeover, registry compromise, restore, and AI policy fail-safe mode (disable hosted providers/modes).
- Retention: lab resources destroyed at TTL; evidence/results/AI transcripts/Prompt Studio sessions retained per disclosed policy; deletion requests honored with legal/audit exceptions; candidates can export their own data.

### 15.4 Delivery, supply chain, and rollout

- CI OIDC/short-lived cloud credentials, least-privilege deploy roles, protected branches, required reviews for lab/authz/scoring/AI/prompt boundaries, production approvals.
- Build once, sign, deploy by digest; SBOMs; scan dependencies/images/IaC; block critical findings; expand/contract migrations.
- Feature flags default off for labs, workspace streams, scoring, AI, Prompt Studio, employer access, and leaderboards. Rollout: internal → staff pilot → limited invited learners by target class → general availability, with kill switches for labs and AI providers.

### 15.5 Vulnerable application labs — deployment topology and resource estimates

**Topology (Juice Shop first; crAPI next; WebGoat/WebWolf after; DVWA as a later, separately approved target; OPHION's own vulnerable application remains internal-only under Amendment 2).** Each launched participant-facing vulnerable application runs as a target component in `lab_instances` inside the participant lab-plane account/VPC, on its own per-instance exercise network, in a microVM/dedicated-VM boundary. Kali runs as the `workspace_kali` component of that same per-attempt `lab_instance`. The Lab Orchestrator provisions the target from a pinned, digest-pinned registry entry/version (target class `vulnerable_app`, using the existing `lab_templates`/`lab_components` model). The Session Gateway is the only access path to the target and to the Kali workstation; there is no direct target host-port or provider-address exposure. The lab instance has no Internet, corporate LAN, cloud metadata, control-plane, AI-plane, PROD, DEV/STG, internal VSL/STP, or cross-instance routes. Image pulls happen only through the approved lab-plane mirror by immutable digest; participants cannot supply images or overrides. The registry itself lives in the control plane and is managed through admin APIs; the Orchestrator consumes only signed/pinned registry records.

**Planning resource estimates (per concurrent instance, initial targets; to be validated during first provisioning — no lab is deployed, measured, or claimed functional):**

| Target | Suggested vCPU | RAM | Ephemeral storage | Notes |
|---|---|---|---|---|
| OWASP Juice Shop (upstream pinned release; OCI image by immutable digest; planning reference image `bkimminich/juice-shop` v20.5.0) | 1 | 1–2 GB | 2 GB | Node.js app, port 3000; first implementation target |
| OWASP crAPI (pinned release; OCI images by immutable digest; planning reference v1.1.6) | 2 | 4 GB | 4 GB | Multi-service Docker Compose (API + DB + supporting services); second implementation target |
| OWASP WebGoat + WebWolf (pinned release; OCI image by immutable digest; planning reference `webgoat/goatandwolf` 2026.3) | 2 | 4 GB | 4 GB | Java/Spring Boot; WebGoat + WebWolf; third implementation target |
| DVWA (pinned release; image/VM by immutable digest; planning reference 2.5) | 1 | 1–2 GB | 2 GB | PHP/Apache + MySQL; later separately approved target |
| Kali workstation (`workspace_kali`, per concurrent participant) | 2 | 4 GB | 10 GB | Existing workspace tool VM; approved tools only |
| OPHION's own vulnerable application | not part of this proposal | — | — | Separate internal-only VSL target under Amendment 2; never a participant-facing `vulnerable_app` |

**Concurrency planning table — 5 / 10 / 25 / 50 simultaneous participants.** Assumptions: every participant is simultaneously active in one attempt with one running Kali workstation and one running target; no reuse across users; figures exclude control plane, AI zone, evaluators (outside the lab instance), registry mirror, headroom, and spare capacity. Totals are planning arithmetic from the per-instance estimates above, **not measured results or benchmarks**. For mixed cohorts, sum each participant's chosen target row plus one Kali row.

| Simultaneous active participants | Kali workstations (2 vCPU / 4 GB / 10 GB each) | One target per participant: lightweight (Juice Shop or DVWA; 1–2 GB RAM / 2 GB disk) | One target per participant: heavier (crAPI or WebGoat/WebWolf; 2 vCPU / 4 GB / 4 GB each) | Planning total: Kali + Juice Shop per participant | Planning total: Kali + heavy target per participant |
|---|---|---|---|---|---|
| 5 | 10 vCPU, 20 GB RAM, 50 GB disk | 5 vCPU, 5–10 GB RAM, 10 GB disk | 10 vCPU, 20 GB RAM, 20 GB disk | 15 vCPU, 25–30 GB RAM, 60 GB disk | 20 vCPU, 40 GB RAM, 70 GB disk |
| 10 | 20 vCPU, 40 GB RAM, 100 GB disk | 10 vCPU, 10–20 GB RAM, 20 GB disk | 20 vCPU, 40 GB RAM, 40 GB disk | 30 vCPU, 50–60 GB RAM, 120 GB disk | 40 vCPU, 80 GB RAM, 140 GB disk |
| 25 | 50 vCPU, 100 GB RAM, 250 GB disk | 25 vCPU, 25–50 GB RAM, 50 GB disk | 50 vCPU, 100 GB RAM, 100 GB disk | 75 vCPU, 125–150 GB RAM, 300 GB disk | 100 vCPU, 200 GB RAM, 350 GB disk |
| 50 | 100 vCPU, 200 GB RAM, 500 GB disk | 50 vCPU, 50–100 GB RAM, 100 GB disk | 100 vCPU, 200 GB RAM, 200 GB disk | 150 vCPU, 250–300 GB RAM, 600 GB disk | 200 vCPU, 400 GB RAM, 700 GB disk |

These are unvalidated planning estimates for capacity and quota sizing only; each registry entry stores its own required CPU, RAM, storage, and limits. Default lab TTL, concurrency quotas, and per-instance caps apply. No measured concurrency, boot-time, or cost result exists yet; validation requires later authorization, provisioning in staging, and recorded measurements (tracked with VA-16 and the unresolved decisions in §18.9). Estimates must not be read as evidence that any target has been provisioned or tested.

---

## 16. Architectural risks and trade-offs

| Risk / trade-off | Decision and mitigation |
|---|---|
| Docker is insufficient as a multi-tenant boundary for hostile code | MicroVM/dedicated VM boundary, Docker only inside; split workspace/target/evaluator. Higher cost accepted |
| Per-instance VMs and Windows/AD/OT images raise cost and boot time | Prebuilt/golden images, quotas/TTL, class-specific capacity planning, preflight caching; never weaken isolation for speed. Some labs may have longer provisioning shown honestly |
| Remote browser/terminal streaming adds bandwidth, latency, and a gateway attack surface | Focused gateway, encoded streams only, no direct target access, reconnect states, desktop-first with mobile tabs, load tests and pen test |
| Human review is slow/costly and can be biased | Automated criteria where truly objective; clear pending-human states; SLA, blind/second review policies, conflict attestation, calibration; never hide human role |
| Scoring “methodology/reporting/remediation” cannot be fully automated | Hybrid/human criteria with deterministic structural/retest checks; AI never assigns points; clearly explain scoring mode per criterion |
| Lab state at evaluation is time-sensitive | Freeze on finalize, bounded evaluation hold, evaluator external probes, stored observations; infrastructure failure retry/void never zero |
| AI prompt injection and hallucination | No tools/authority/secret context; whitelisted context broker; output advisory/sanitized; canary tests; human-visible labeling; incident disable switch |
| Hosted model privacy/data-retention risk | Provider allowlist/data-use class, zero-retention/no-training terms, redaction, local-only policy/model option for sensitive assessments |
| AI cost/latency and provider drift/outages | Quotas/token/cost budgets, circuit breakers, truthful errors, explicit fallback, pinned local models for graded labs, no silent provider changes |
| LLM-security labs may be nondeterministic | Local pinned models, deterministic settings, mock tool ledger/canary checks, trial thresholds; demote flaky checks to human/training |
| Prompt Studio could be abused as proxy or cost sink | Server-side keys, fixed allowlist/base URLs, no tools/web/file retrieval, bounded input/schema, rate/cost limits, private sessions |
| Assessment/learning path pressure may encourage fake progress | Progress only from final results; evidence links labeled assertions; pending states; no placeholder/demo data in production |
| Privacy of learner AI/Prompt Studio content | Private by default, retention controls, encrypted content store, no employer default access, no shared caches/RAG |
| Supplier/target class complexity (Windows licensing, OT simulation fidelity, cloud simulation drift) | Versioned golden images/class contracts, publication gates, domain review, reference challenges; only publish validated classes |
| Gateway/orchestrator/Assessment Engine are high-value services | Narrow jobs, mTLS, no public ingress, dedicated security tests and pen test; least-privilege service roles |
| Operational/team complexity | Modular monolith for domain consistency; only trust-boundary services separated; no extra broker until measured need |

---

## 17. Decisions requested before Phase 1

Approve or amend:

1. Modular-monolith control plane with separate trust-boundary services: Orchestrator, Lab Agent, Session Gateway/workspace session services, Assessment Engine, AI Agent Service, and Model Gateway.
2. MicroVM/VM isolation with separate workspace, target, and evaluator networks; Docker only inside lab VMs; explicit evaluation-hold freeze on finalize; infrastructure failure never scored zero.
3. Real target classes and publication gates: web/API/intranet/banking, Windows/AD, cloud simulation, simulated OT/SCADA, and LLM security; no real external targets or production OT/cloud connections.
4. Assessment model: versioned rubrics across the eight dimensions (objective completion, vulnerability discovery, technical validation, impact explanation, evidence quality, methodology, remediation, reporting); automated/human/hybrid criteria with weights; automated results immutable by assessors; final only after required human reviews; detailed breakdown, history, and signed credentials.
5. AI Agent as a tool-less, policy-bound service: no shell/Docker/scanning/browser/scoring access; whitelisted context broker; versioned six-mode AI policies; recorded and disclosed assessment assistance; hosted providers only where allowed, local-only option.
6. Model Gateway as sole egress/credential holder with allowlisted hosted and local adapters; Prompt Studio uses real calls with tools disabled, structured-output validation, formative-only feedback; graded LLM labs use pinned local models and observable canaries/tool ledgers.
7. Website scope and data honesty: required participant/admin pages, professional design system, real backend data, explicit loading/empty/error/pending states, no mock/demo data or placeholder actions in production.
8. Roadmap Phase 1 scope: foundation, identity, RBAC, audit, app shell/design system, and CI only; no labs, AI, Prompt Studio, or scoring before their phases and security gates.
9. Participant-facing vulnerable application ecosystem (separate §18 proposal; awaiting approval and **not** authorization for Phase 1 or any lab implementation): approve the participant-facing Vulnerable Application Registry, separation from production/DEV-STG and the internal OPHION VSL/STP (ordinary learners have no VSL/STP access), strengthened upstream verification and independent publication approval, OPHION-owned eight-dimension rubrics, lifecycle/API contracts, acceptance tests VA-01–VA-19, first-target sequencing, and planning-only capacity estimates; unresolved infrastructure decisions remain listed in §18.9.

No Phase 1 implementation will begin until the V1 execution plan is reviewed and explicitly authorized.

---

## 18. Vulnerable application ecosystem (OWASP integration proposal)

This section records the **proposed** architecture and decisions for integrating real, third-party intentionally vulnerable applications as future **participant-facing OWASP training labs**. **No lab is deployed, provisioned, or functional; no target has been tested; no registry entry, migration, infrastructure, or code has been created.** This proposal is **not** the internal OPHION Vulnerable Security Lab (VSL) or Security Testing Programme (STP) approved under Amendment 2, and it does not weaken or merge that separate trust boundary. Ordinary learners, employers, org-admins, and the public never receive access to internal VSL/STP systems, routes, identities, consoles, APIs, or artifacts. The ecosystem is not part of V1; the V1 execution plan remains limited to the secure foundation.

### 18.1 Initial candidates

Participant-facing upstream candidates for `vulnerable_app_registry` (this proposal only):

1. OWASP Juice Shop
2. OWASP crAPI
3. OWASP WebGoat and WebWolf
4. DVWA (Damn Vulnerable Web Application)

**Not a candidate for this registry:** OPHION's own deliberately vulnerable application. Under Amendment 2 it remains a separate internal-only VSL target in the `ophion-vsl` repository/trust domain and is never offered to learners, employers, the public, or the participant lab plane. It is never entered in `vulnerable_app_registry`, exposed through `/api/v1/vulnerable-apps`, or launched as a `vulnerable_app` participant lab.

### 18.2 Upstream verification (checked against official upstream repositories/documentation)

| Item | Official upstream repository | Licence | Latest pinned release/version | Maintenance status | Deployment (official instructions) |
|---|---|---|---|---|---|
| OWASP Juice Shop | https://github.com/juice-shop/juice-shop | MIT | v20.5.0 (published 2026-11-28) | Active (regular releases/commits) | Official OCI image `bkimminich/juice-shop` (Docker Hub), pinned by immutable digest before activation; container port 3000; official run reference `docker run --rm -p 127.0.0.1:3000:3000 bkimminich/juice-shop` (reference only — not an OPHION deployment instruction) |
| OWASP crAPI | https://github.com/OWASP/crAPI | Apache-2.0 | v1.1.6 (published 2025-09-30) | Active (main/develop branches; prebuilt CI images) | Docker Compose from the repository `deploy/docker`; every image pinned by immutable digest in the registry after verification |
| OWASP WebGoat + WebWolf | https://github.com/WebGoat/WebGoat ; WebWolf repo https://github.com/WebGoat/WebWolf | GPL-2.0-or-later | 2026.3 (WebGoat release notes; WebWolf bundled with WebGoat) | Active | Official OCI image `webgoat/goatandwolf`, pinned by immutable digest before activation; WebGoat port 8080, WebWolf port 9090; standalone JAR alternative |
| DVWA | https://github.com/digininja/DVWA | GPL-3.0 | 2.5 (published 2025-01-29) | Active (commits through 2026; annual releases) | PHP/Apache + MySQL; source from the official repository, including its Dockerfile support; supported version is latest official source; later, separately approved target |
| OPHION's own vulnerable application (internal VSL only; **not** a participant candidate) | First-party (internal, separate `ophion-vsl` under Amendment 2; no external upstream) | OPHION internal | Internal version | Internal | Internal VSL deployment only under Amendment 2; never a participant-facing `vulnerable_app` lab or registry entry |

Verification notes: repository ownership and licences were checked against the official GitHub repositories and OWASP project pages on 2026-12-27. Only the pinned release, full source commit, and immutable image digest recorded and verified in the Vulnerable Application Registry may be deployed; re-verification is required whenever an upstream version, commit, digest, SBOM, scan, or licence changes. This table records verified upstream facts only, not a claim that any image has been pulled, deployed, or tested in OPHION.

### 18.3 Vulnerable Application Registry (`vulnerable_app_registry`, Section 3.4)

Each versioned entry stores and exposes: application name and description; official upstream repository and ownership-verification evidence; pinned release/version and **full source commit SHA**; container or VM image reference and **immutable image digest** (mutable tags are display metadata only, never a pull target); **SBOM** format/digest/reference; **dependency-scan and image-scan status/references**; SPDX licence, licence text reference, attribution text, and licence-verification flag; technology stack; vulnerability categories; difficulty; required CPU/RAM/storage; network requirements and egress restrictions; deployment, reset, and cleanup configuration; health checks; security restrictions; reproducibility evidence reference; creator, verifier (≠ creator), and independent publication approver (≠ creator and ≠ verifier); and timestamps. Active entries are immutable: changes create a new `(slug, version)` record starting `draft`, require fresh verification and approval, and are audited. Unverified fields stay `pending_verification`; no field is fabricated. The lifecycle is `draft → verified → active → suspended | retired`; failed, missing, expired, or mismatched verification suspends launches until re-verified. Append-only `vulnerable_app_registry_verifications` records every check outcome against one pinned release/commit/digest/SBOM. Registry access is restricted to authorized registry/admin roles; ordinary learners can read only active verified participant-facing entries via the participant API and never see draft, verified, suspended, retired, or internal VSL data.

### 18.4 Upstream verification, reproducibility, and independent publication gates

An entry can become `verified` or `active` only after a current passing verification record proves, against the same pinned artifact set:

1. **Official repository ownership:** upstream repository is the official project repository and ownership is verified with recorded evidence; unofficial forks, repointed repositories, or user-supplied URLs are rejected.
2. **Pinned release and source commit:** a released version plus full source commit SHA is recorded and checked; branches and mutable tags alone are rejected.
3. **Immutable image digest:** every container/VM image is pinned by sha256 digest and pulled only from the approved lab-plane mirror by digest; signature/digest and SBOM matching are verified before any launch. Mutable-tag pulls are rejected.
4. **SBOM:** a generated SBOM is stored, matched to the pinned artifact, and retained with the verification record.
5. **Dependency and image scanning:** dependency and image scans are run against the pinned artifact; results are recorded with references, critical/high findings resolved or explicitly exception-approved with rationale, and scans are never fabricated.
6. **Licence and attribution verification:** SPDX licence, licence text, and attribution are verified for the pinned release and displayed on lab pages, instructions, and reports (MIT, Apache-2.0, GPL-2.0-or-later, GPL-3.0 obligations recorded). Legal/obligation sign-off remains an unresolved decision (§18.9).
7. **Reproducibility tests:** documented builds/deploys/health checks from the pinned source/digest pass **3 of 3** fresh runs with matching behavior (e.g., real server-side state change/health check); failures block activation.
8. **Independent publication approval:** the verifier differs from the creator, the publication approver differs from both creator and verifier, and approval is recorded with identity/timestamp. Self-verification and self-approval are impossible. The separate Amendment 2 publication gate for internal VSL scenarios (distinct reviewer plus programme security lead, hardware-MFA step-up) remains unchanged and is not satisfied by this registry approval.

Any change to upstream version, source commit, image digest, SBOM, scan outcome, or licence invalidates the verification record; the entry is suspended for launches until a new version is verified and independently approved. No lab is described as deployed, ready, or functional until its registry entry passes these gates and its acceptance tests pass.

### 18.5 Lab Orchestrator obligations

The Lab Orchestrator must, for every participant or attempt: (1) provision one isolated per-attempt `lab_instance` (target + Kali workspace components; no reuse across users); (2) connect it only to the assigned per-attempt lab network with default-deny egress; (3) provide access only through the approved Session Gateway with single-use, bound, short-lived tickets and fail-closed rejection of expired/revoked/replayed/mismatched credentials; (4) enforce per-entry CPU, memory, execution-time, disk, PID, open-file, and network limits plus quotas; (5) track the canonical lifecycle in §11.4 with honest `observed_at` health and `expires_at`; (6) support reset and destruction of the entire per-attempt lab instance (target, Kali, VMs, disks, networks, volumes, snapshots, secrets) and reject participant reset/destroy/launch/Kali during `evaluation_hold`, `evaluating`, `terminating`, or `destroyed`; and (7) record deployment, security, isolation-probe, ticket-denial, reset, destroy, expiry, and reaper events append-only with secrets redacted. **Never use an untrusted application container as the sole isolation boundary for hostile workloads**: every target runs in a microVM/dedicated-VM lab boundary inside the participant lab-plane account/VPC with no Internet, LAN, metadata, control-plane, AI-plane, PROD, DEV/STG, internal VSL/STP, or cross-instance routes. Details are in Sections 5.5–5.8; endpoints are in Sections 11.2–11.4; topology and planning estimates are in Section 15.5; threats are T17–T20 in Section 12.2; acceptance tests are VA-01–VA-19 in Section 13.2 with traceability in Section 13.3.

### 18.6 OPHION integration

Authorized participants can: select an active verified participant-facing vulnerable application; launch a real target; launch a real Kali workstation in the same per-attempt lab instance; use browser, terminal, desktop, and approved tools through the Session Gateway; submit findings and evidence; receive hints only where policy/tier/budget permits; complete formal assessments; and view validated results and reports. The target is the real pinned upstream application (not a mock); findings and evidence follow the existing attempt/evidence/assessment model; upstream attribution and licence notices are preserved. Ordinary participants cannot access the registry admin APIs, internal VSL/STP, or another participant's lab.

### 18.7 Assessment integration (OPHION-owned eight-dimension rubrics)

Do not rely solely on upstream CTF scoreboards. OPHION-owned rubrics evaluate all eight canonical dimensions and keys defined in §7.2, §3.4, and SC-12 (identical identifiers everywhere): `objective_completion` (Objective completion), `vulnerability_discovery` (Vulnerability discovery), `technical_validation` (Technical validation), `impact_explanation` (Impact explanation), `evidence_quality` (Evidence quality), `methodology` (Methodology), `remediation` (Remediation), and `reporting` (Reporting). Automated/human/hybrid criteria and weights follow the existing rubric model; any missing/unknown dimension key is rejected at authoring, publication, and finalization. Upstream scoreboards (score/flag/completion state) are informational only and cannot create or alter an OPHION score or satisfy a criterion. Upstream challenge attribution and licence obligations are preserved on lab pages, instructions, and reports. Acceptance tests VA-10 and VA-18 verify dimension and contract agreement.

### 18.8 First implementation target and sequencing

Design and deliver a complete working Juice Shop integration first (only after this proposal is approved and implementation is separately authorized), then crAPI, then WebGoat (with WebWolf). DVWA and other candidates remain `draft`/`verified`/`suspended` until separately approved and their acceptance tests pass. OPHION's own deliberately vulnerable application remains an internal-only VSL target under Amendment 2 and is never part of the participant-facing registry, public target sequence, or learner labs. No integration is described as deployed or functional until its acceptance tests pass.

### 18.9 Unresolved decisions and blockers (not resolved; no evidence yet)

The following are **open** and must not be treated as decided or validated. They block implementation/launch of participant-facing vulnerable-application labs:

1. **Cloud/provider and account topology:** provider, region, and participant lab-plane account/VPC design; proof of no peering/routes to production, DEV/STG, internal VSL/STP, control plane, AI plane, and Internet.
2. **Sizing and capacity validation:** no provisioning or measurements exist for the 5/10/25/50-participant estimates in §15.5, including Kali concurrency, boot times, storage, and provider quotas.
3. **Quotas, TTL, and cost ceiling:** default lab TTL, idle timeout, per-instance limits, per-participant concurrency quotas, and budget/cost caps require approval and evidence.
4. **Registry mirror and scanning tooling:** image mirror/signing approach, SBOM generator, dependency/image scanners, severity thresholds, and exception/approval workflow.
5. **Approval roles and publication authority:** named independent verifier/publication-approver roles, separation-of-duties staffing, and interaction with the Amendment 2 programme security lead gate.
6. **Reproducibility harness and licence sign-off:** reproducible 3/3 test harness/evidence format and legal review of mirroring, redistribution, and GPL/MIT/Apache attribution obligations.
7. **Egress/metadata blocking and gateway verification:** provider firewall/DNS/metadata implementation details, egress probe suite, and external gateway/lab security-review and pen-test schedule.
8. **Environment provisioning for internal VSL/STP:** Amendment 2 approval is architectural only; its infrastructure, staff IdP/hardware-MFA integration, and separate account/VPC are not built, and must remain isolated from this proposal.
9. **Authorization:** approval of this architecture proposal (and later Phase 1/ecosystem implementation authorization) has not been granted. Nothing in this document authorizes implementation.

### 18.10 Decisions requested for approval

Approval requested for the following (this remains a proposal; implementation is not authorized until reviewed and explicitly approved, and Phase 1 remains separately gated):

1. Approve the **Vulnerable Application Registry** name, schema, version lifecycle, immutable-when-active rule, and verification-record model (§3.4, §18.3).
2. Approve the environment/trust-boundary separation: Production OPHION, Development/staging, internal OPHION VSL/STP (Amendment 2, staff-only with hardware MFA, separate account/VPC/repo), and participant-facing OWASP training labs; ordinary learners have no VSL/STP access (§5.8, §15.1).
3. Approve the per-participant/attempt single-`lab_instance` isolation model, Lab Orchestrator obligations, reset/destruction/expiry semantics, and gateway-only access with fail-closed expired/revoked ticket rejection (§5.5–5.7, §11.2–11.4, §12.2).
4. Approve the strengthened upstream verification and publication gates: official repository ownership, pinned release + source commit, immutable image digest, SBOM, dependency/image scanning, licence/attribution verification, reproducibility 3/3, and independent publication approval distinct from creator and verifier (§18.4).
5. Approve OPHION-owned rubrics across all **eight** dimensions, including `objective_completion` and `impact_explanation`, with upstream scoreboards informational only (§7.2, §18.7).
6. Approve the sequencing: Juice Shop first, then crAPI, then WebGoat/WebWolf; DVWA later only if separately approved and passing; OPHION's own vulnerable application remains internal-only VSL under Amendment 2 (§18.8).
7. Approve the 5/10/25/50-participant resource figures in §15.5 **as planning estimates only**, with no capacity commitment until measured in an authorized staging environment.
8. Approve the API contracts in §11.2–11.4, acceptance tests VA-01–VA-19 in §13.2, and traceability in §13.3; acknowledge that unresolved decisions in §18.9 remain blockers.

Implementation of this ecosystem remains unauthorized until this architecture is reviewed and explicitly approved. Status: Draft — Awaiting Approval. Implementation is not authorized.
