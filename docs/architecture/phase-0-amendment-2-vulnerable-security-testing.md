# OPHION Phase 0 Architecture — Amendment 2: Internal Vulnerable OPHION and Security Testing Programme

- **Status:** **Approved** 2026-12-26, including all eight decisions in A2.12. No implementation has started. V0's architecture-approval gate is satisfied; V1 awaits review and explicit authorization of its execution plan.
- **Parent architecture:** `docs/architecture/phase-0-architecture.md` (Amendment 1).
- **Approval record:** A2.12.1.
- **Scope:** Three-environment separation, deliberately vulnerable OPHION Security Lab (VSL), controlled vulnerability scenarios, internal Security Testing Programme (STP), Kali/workstation access, finding and remediation workflow, data model, API contracts, threat model, acceptance tests, and delivery phases.
- **Normative language:** “must” is a security or integrity requirement; “should” is a strong default.
- **Repository state:** architecture and planning documents only; no VSL, STP, billing, team, lab, infrastructure, migration, or test implementation exists.

## A2.0 Summary, scope, and non-negotiable invariants

OPHION will add an **internal-only, deliberately vulnerable deployment** of an OPHION-like application for authorized staff to test with genuine security tools. It is not the production application, is not a learner lab that awards flags, and is not reachable by learners, employers, or the public.

The existing trust boundary is extended, not weakened:

- **Production OPHION** remains protected and contains no deliberate vulnerability modules, runtime vulnerability switches, VSL credentials, or VSL network paths.
- **Development/staging** remains the normal secure integration environment; it also contains no deliberately vulnerable code.
- **Vulnerable Security Lab (VSL)** is a separately built, separately deployed application with real, reproducible weaknesses in an isolated cloud account/VPC and synthetic data only.
- **Security Testing Programme (STP)** is a separate internal-only management application for scope/authorization, assignments, findings, evidence, review, remediation, retesting, and reports. It is not part of VSL and cannot be reached from VSL.

### A2.0.1 Non-negotiable invariants

1. No VSL vulnerability module, vulnerable dependency pin, scenario overlay, lab seed, or VSL build artifact may exist in a production or development/staging image. Runtime flags must never enable deliberate vulnerabilities in production.
2. VSL has no network route, VPC peering, shared database, shared object store, shared KMS key, shared Redis, shared AI provider key, shared payment credential, shared mail credential, or shared production SSO trust with production or development/staging.
3. VSL contains synthetic data only. Production data, production backups, production secrets, real customer PII, real payment credentials, and real customer emails must never be copied or referenced in VSL.
4. Every vulnerability is a real weakness in the VSL application or its scenario configuration, exercised through its real business flow and data stores. Endpoints that merely print “vulnerable” or “success” are prohibited.
5. Every scenario is built as an immutable, signed scenario variant pinned to a VSL release and digest, deployed as a dedicated per-assignment instance with its own database, object storage, Redis, secrets, synthetic seed, and local simulators.
6. Testers access only their assigned VSL instance, only through the VSL Access Gateway using dedicated lab identities, hardware MFA, device-bound credentials, and an active engagement/assignment. There is no general VPN route into the VSL VPC and no direct access to VSL hosts, Docker, databases, or cloud APIs.
7. Testers use dedicated Kali Linux workstations/VDIs with genuine tools, lab-only credentials, no corporate/production secrets, no production SSO session, and egress limited to the VSL Access Gateway, the STP console, and an approved tool mirror.
8. Scope and authorization are versioned, signed, two-person approved records. An active technical policy at the access gateway enforces assignment, instance, time window, approved techniques, and revocation; a document alone is not an access control.
9. Findings and evidence are immutable once submitted at a version; evidence is quarantined and scanned, access is role- and need-to-know-limited, and active content is never rendered inline in STP.
10. A tester cannot approve their own engagement, triage/close their own finding, or solely verify their own retest. Critical/high findings require a second distinct reviewer approval before closure or risk acceptance.
11. Retests run against a fresh instance of the signed fixed VSL variant using the same synthetic seed family with fresh per-instance nonce, canaries, and accounts; the vulnerable instance is never patched in place. Passing regression tests are linked to the finding and fixed artifact.
12. Production and VSL code are separate repositories and delivery pipelines. VSL code is never promoted or merged into production. Lessons/patches proposed for production go through the normal secure engineering process.
13. STP UI/API is internal-only behind staff zero-trust access and staff IdP with hardware MFA. It is not available on the public OPHION origin or to `learner`, `reviewer`, `employer`, or other public roles.
14. Synthetic payment, mail, AI, and internal services are real local components inside the scenario instance. No real payment processor, external email, hosted model provider, cloud metadata endpoint, or Internet target is used.

Out of scope for this amendment: exploit payloads or step-by-step attack guides in architecture documentation, real external bug bounty targets, testing third-party systems, and implementation code.

### A2.0.2 Product additions required in the secure baseline

To make VSL realistic, the main OPHION application also gains these normal product domains, implemented securely and released through the ordinary roadmap:

- User profile management (profile fields, avatar storage, privacy/visibility settings, API tokens if enabled).
- Team management (teams, memberships, roles, invitations, ownership transfer).
- Subscription and payment **simulation** (plans, entitlements, simulated payment intents, invoices, coupons, ledger, signed simulator callbacks). No real card data is stored; simulation is clearly labeled and charges no real money. A future real payment provider is a separate adapter and is not implemented by this amendment.
- REST API capabilities for the above with documented OpenAPI contracts and scoped API keys.

These secure baseline features must not include any VSL weakness. VSL implements analogous functionality in its own codebase; a deliberate weakness in VSL must never be transferred to the baseline. A common finding pattern may generate a separate production hardening task, reviewed through normal engineering.

---

## A2.1 Three-environment separation and deployment topology

### A2.1.1 Environment matrix

| Property | Production (PROD) | Development / Staging (DEV/STG) | Vulnerable Security Lab (VSL) |
|---|---|---|---|
| Purpose | Real users and real data; secure service | Development, integration, release verification | Authorized internal security testing with deliberate weaknesses |
| Code source | Protected production repository and CI/CD only | Production repository; staging build | Separate `ophion-vsl` repository and VSL CI/CD only |
| Deliberate vulnerabilities | None | None | Only inside signed scenario variants |
| Data | Real operational data | Synthetic or approved test data; never production secrets | Strictly synthetic per-instance seed; no production data import |
| Cloud/account | Production account/project | Separate non-production account/project | Dedicated VSL account/project and VPC, no peering to PROD/DEV/STP |
| Network exposure | Public edge + hardened API/web | Internal/controlled staging access | No public IP or DNS; only VSL Access Gateway to assigned instance |
| Identity | Production user auth and MFA | Test users/IdP | Staff IdP for STP; separate lab-only IdP for tester VSL access; synthetic scenario accounts |
| Payments/mail | Clearly labeled secure payment simulation only (no real PSP, card data, or real charge) and existing secure email provider; never VSL credentials/sinks | Simulation/test mail sink; no VSL access | Lab payment simulator and local mail sink only; never external delivery or real payment |
| AI | Policy-bound hosted/local providers as approved | Test provider/local | Local pinned VSL model only; mock tools/canary data; no hosted provider |
| Databases/storage | Production DB/object store | Test DB/object store | Per-instance synthetic DB, object store, Redis, secrets; no shared production resources |
| Logging/audit | Production audit and monitoring | Staging telemetry | Separate VSL telemetry; no VSL credentials in production logs |

### A2.1.2 Trust zones and data flow

```text
Authorized staff
  ├─► Staff IdP + hardware MFA ─► STP Console/API (internal management zone, no public route)
  │                                   │ mTLS, signed short-lived access grants
  │                                   ├─► VSL Orchestrator (VSL account, provider creds limited to VSL)
  │                                   └─► VSL Access Gateway (VSL DMZ, policy enforcement)
  │
  └─► Dedicated Kali VDI/workstation (lab-only identity, no corp/prod creds, restricted egress)
          ├─► STP console via staff zero-trust proxy (separate browser/profile)
          └─► VSL Access Gateway over device-bound ZTNA/WireGuard
                    │ only assigned instance :443 while grant/assignment active
                    ▼
          VSL Account / VPC (no peering to PROD, DEV/STG, or STP)
            ├─ VSL Access Gateway (DMZ subnet)
            ├─ VSL Orchestrator / management subnet (not tester-reachable)
            └─ Per-assignment Scenario Instance (isolated network)
                 ├─ VSL Web / API / Worker
                 ├─ VSL synthetic PostgreSQL, Redis, object store
                 ├─ VSL local AI gateway + pinned local model + mock tools/ledger
                 ├─ VSL payment simulator + mail sink
                 ├─ Scenario-specific internal canary services (e.g., synthetic metadata)
                 └─ Per-instance reverse proxy (only ingress through Access Gateway)

Production account/VPC: public OPHION, hardened; no VSL/VSL-control access.
Development/Staging account/VPC: secure build, test data; no VSL access.
```

Data-flow rules:

- **STP → VSL Orchestrator:** mTLS with a VSL-only service identity. STP requests an instance for an active assignment, supplies scenario version, variant (`vulnerable` or `fixed_retest`), expiry, and idempotency key. Orchestrator provisions only signed allowlisted artifacts using VSL-only provider credentials. It never receives production credentials.
- **STP → Access Gateway:** STP issues signed, short-lived access grants bound to staff ID, device key, assignment ID, instance ID, engagement authorization hash, allowed endpoint(s), and expiry. The gateway verifies grants and enforces per-instance routing. Suspension/expiry/closure removes grants and closes active tunnels; default grant lifetime is ≤15 minutes with automatic renewal only while policy permits.
- **Kali workstation → VSL Access Gateway:** device-bound ZTNA/WireGuard tunnel with lab-only identity, hardware-MFA-backed enrolment, and posture checks. The gateway forwards only HTTP(S) on the assigned instance’s ingress, not SSH/RDP, database, Redis, Docker, orchestrator, provider metadata, or any other subnet. DNS resolves only assigned instance names through the gateway.
- **VSL → outside:** default-deny egress. Instances reach only their own local simulators/model. No route to Internet, PROD, DEV/STG, STP, learner labs, cloud metadata, corporate services, or another scenario instance. Scenario-internal synthetic services are the only “internal” destinations reachable via SSRF/path/API weaknesses.
- **VSL → STP:** none. VSL never holds STP tokens or calls STP. Orchestrator health/status is polled by STP or returned over signed callbacks; VSL application containers hold no orchestrator credentials.
- **Testers → STP:** staff zero-trust proxy and staff IdP (hardware MFA, step-up for secrets/exports). This is separate from the VSL lab identity and from `ophion` production SSO.

### A2.1.3 Network and credential separation controls

- Separate cloud accounts/projects and VPCs for PROD, DEV/STG, STP management, and VSL. No VPC peering, transit gateway, shared private DNS zone, shared service mesh, shared message bus, or shared Redis/PostgreSQL.
- Separate DNS zones and TLS trust: VSL uses a lab-only internal CA/domain not valid or trusted on production origins; testers’ Kali browser trusts only the lab/VSL proxy CA and not production session cookies.
- Separate KMS keys, secrets managers, signing keys, object stores, email domains/sinks, payment simulators, AI runtimes, registries, and CI/CD service accounts. PROD CI cannot deploy to the VSL account; VSL CI cannot deploy to PROD or DEV/STG.
- No production SSO/client secrets exist on tester workstations. Tester lab identity is dedicated to VSL access and has no production roles. STP staff identity is separate from OPHION learner/employer identities.
- VSL images, scenario packages, and seeds are signed with VSL-only signing keys and pinned by digest. Any vulnerable dependency or debug configuration is present only in a VSL scenario artifact with an approved exception record; shared base images and production lockfiles remain clean.
- VSL infrastructure has a hard kill switch and TTL. Deleting an instance destroys its VMs/workloads, volumes, database, object-store data, secrets, and network rules. No instance snapshots are retained; only sanitized evidence and signed observation bundles already promoted to STP remain under programme retention.

### A2.1.4 Tester workstation (Kali Linux) topology

- **Default: dedicated, ephemeral Kali VDI** in an isolated testing desktop pool. **Alternative:** dedicated managed Kali VM with the same controls and no corporate device trust. Testers must not use their primary corporate workstation or personal device.
- The desktop contains genuine tools from a pinned internal tool mirror (browsers, proxy/interceptor, command-line scanners, API clients, scripting runtimes, etc.). Tools are not simulated or wrapped.
- No corporate SSO session, production browser cookies, password-manager vaults, SSH keys, cloud CLI credentials, source-code tokens, or mounted production drives. Clipboard, drag-and-drop, USB mass storage/data, and keyboard-emulating USB devices are disabled. Evidence moves only through STP. A dedicated programme FIDO2 security key may be passed through only as a WebAuthn authenticator for staff MFA under restricted policy, never as storage or general input.
- Egress from the testing desktop is allowlisted to the VSL Access Gateway, the STP internal endpoint through the staff access proxy, and the approved tool mirror. Direct Internet, PROD, DEV/STG, and corporate LAN are blocked. Split tunnelling is disabled.
- The VDI is reset at session start and wiped after assignment ends. If a persistent Kali VM is approved, it must have full-disk encryption, device posture, a dedicated local account, no prod credentials, and documented wipe/rebuild procedures.
- Testers may use real scanners and exploit utilities only against the assigned VSL instance; prohibited techniques (e.g., denial of service unless specifically approved) are defined in the authorization.

---

## A2.2 Deliberately vulnerable OPHION (VSL) application architecture

### A2.2.1 Separate codebase and repository

VSL is a purpose-built, separate repository `ophion-vsl`, not a branch, build flag, environment profile, or plugin inside the production application. It implements analogous OPHION functionality at a realistic level and has its own CI/CD, registry, signing keys, cloud account, and deployment pipeline.

```text
ophion-vsl/                                  # separate repository; VSL-only deploy rights
├── app/
│   ├── web/                                 # Next.js/TS UI: registration, profiles, teams,
│   │                                        #   learning paths, challenges, assessments, evidence,
│   │                                        #   AI assistant, billing center, admin, API explorer
│   ├── api/                                 # FastAPI REST API, session auth, API keys, webhooks
│   ├── worker/                              # async jobs, notifications, report/export processing
│   ├── services/
│   │   ├── vsl-ai-gateway/                  # adapter to lab-local pinned model only
│   │   ├── vsl-payment-sim/                 # local synthetic PSP, signed webhooks, ledger
│   │   ├── vsl-mail-sink/                   # captures outbound messages locally; never delivers
│   │   └── vsl-canary-services/             # synthetic internal endpoints (e.g., fake metadata)
│   └── migrations/                          # per-variant schema/migration set
├── scenarios/
│   ├── <scenario-id>/
│   │   ├── docs/                            # vulnerability description, validation, remediation guidance
│   │   ├── vulnerable-overlay/              # lab-only code/config producing the real weakness
│   │   ├── fixed-overlay/                   # remediated code/config for fixed variants
│   │   ├── seed/                            # deterministic synthetic data + account templates
│   │   └── regression/                      # exploit-reproduces and exploit-blocked tests
│   ├── bundles/                             # signed scenario variant manifests
│   └── schema/                              # scenario bundle contract + JSON Schemas
├── control/                                 # deployed in VSL management zone, never tester-reachable
│   ├── orchestrator/                        # per-assignment instance lifecycle; VSL-only provider creds
│   ├── observer/                            # independent scenario telemetry; signs observation bundles
│   └── access-gateway/                      # ZTNA/WireGuard + HTTP ingress policy + signed grants
├── images/                                  # pinned base/runtime/model images, per-variant Dockerfiles
├── ai-models/                               # pinned local model digests (no hosted providers)
├── infra/                                   # VSL account/VPC/network/KMS/secrets/registry definitions
└── tests/                                   # scenario reproducibility, functional, isolation, regression
```

Production/main repository additions:

```text
apps/
  programme/                                 # internal-only STP console (behind staff zero-trust proxy)
  web/ + api/                                # secure baseline gains profiles, teams, billing simulation, REST API
services/
  billing-simulator/                           # main-repo secure simulated PSP adapter; synthetic tokens only
  security-programme/                        # STP API; own DB, staff IdP, no public origin, no VSL app trust
  security-programme-worker/                 # evidence promotion, report snapshots, SLA/expiry jobs
docs/
  security-testing-programme/                # programme policy, rules of engagement, scenario standards, runbooks
```

Rules:

- `ophion-vsl/app` cannot import production application packages, and production cannot import VSL/scenario packages. CI runs import/dependency checks and fails on cross-contamination.
- VSL deploys never run from production CI roles. Production deploy roles have no access to VSL accounts/registries, and VSL deploy roles have no access to production or development/staging.
- Findings and fixes are never merged from VSL into production. A validated pattern can become a separate production hardening task reviewed through normal SDLC.
- STP (`services/security-programme`, `apps/programme`) is a trusted internal management system, not part of VSL. It has its own database/schema, staff IdP, and audit stream. It does not call VSL app APIs except orchestrator lifecycle/access grants.

### A2.2.2 VSL functional surface (real functionality)

Every scenario instance runs a working application with some or all of the following real domains, depending on the scenario variant, backed by real PostgreSQL schemas, Redis sessions/cache, object storage, REST APIs, and workers:

- Registration, login/logout, email verification through local mail sink, password reset, MFA options, API keys.
- User profiles, avatars, bios, visibility, preferences.
- Learning paths, enrollments, lessons/progress, challenges, assessments, attempts, results.
- Evidence drafts/uploads, reports, object-store files, downloads.
- AI assistant chat with a lab-local pinned model, mock tools that mutate/read synthetic state, and a tool ledger.
- Plans, subscriptions, entitlements, invoices, coupons, refunds, simulated payment intents and callbacks, and a synthetic ledger.
- Teams, memberships, invitations, role changes, ownership transfer.
- Administration: users, content, billing, team support, diagnostics/exports.
- Versioned REST APIs for the above, webhooks, API-key scopes, and internal service APIs.

All VSL app data is synthetic. VSL is not a production tenant and is never linked from public OPHION pages or emails.

### A2.2.3 Scenario variant build, pinning, and activation

A VSL build is **base VSL application + exactly one scenario variant overlay** (or an explicitly reviewed scenario bundle), compiled/signed in VSL CI. There is no runtime “enable vulnerability” flag or tester-accessible toggle.

Each variant contains:

- `scenario_id`, `scenario_version`, target functional area, vulnerability class;
- vulnerability description, allowed accounts, synthetic seed spec, validation criteria, expected evidence schema, severity rubric, remediation guidance, and regression tests;
- pinned VSL base digest, overlay digest, image digests, migration set, local model digest (if used), and SBOM;
- signed manifest stored in a VSL-owned registry with provenance and expiry.

Lifecycle:

1. **Vulnerable variant (`v1`):** signed, validated, allowlisted for assignments. It contains the real lab-only weakness.
2. **Finding confirmed:** remediation owner registers a fix as a new VSL build `v2` with the fixed overlay and regression tests.
3. **Fixed variant (`v2`):** signed and deployed to a fresh instance using the same scenario seed family with a fresh per-instance nonce for retesting; `v1` remains for historical evidence but is not used for new retests.
4. **Regression:** CI runs security regression tests that must fail (reproduce) on the vulnerable variant and pass on the fixed variant; functional tests must pass on both for intended behavior.
5. **Retire:** vulnerable variants expire after campaign/assignment TTL and cannot be reprovisioned once retired; existing evidence remains in STP.

Isolation properties per scenario instance:

- Dedicated database/schema, Redis keyspace, object-store bucket/prefix, secrets, network segment, local model/tool ledger, mail sink, payment simulator, and canary services. No shared state with another assignment or tester.
- Unique synthetic data seed per instance derived from scenario seed + random instance nonce; canary values are generated at provision time and never committed to source. Testers receive the scenario test accounts through STP, not root/service credentials.
- No persistent snapshots across assignments. Reset = terminate and provision a fresh instance from the pinned variant and fresh synthetic seed.
- VSL app containers run non-root with no Docker socket, no cloud credentials, no host mounts, no production network routes, and no provider keys. Vulnerabilities in application behavior are deliberate; infrastructure escape is out of scope unless explicitly authorised and listed in the scenario.

### A2.2.4 Synthetic data, payment, email, and AI simulators

- **Synthetic data generator:** creates users with reserved `@example.invalid` addresses, fictional names, teams, courses, evidence, invoices, and canary secrets. It rejects known production PII patterns and never imports production dumps. VSL database/object store contain environment labels and canary markers for verification.
- **Payment simulator:** local process emulating authorization/capture/refund/webhooks with synthetic cards (e.g., test tokens, no PAN/CVV storage). It has its own ledger; VSL vulnerable business-logic variants can create real inconsistencies in that synthetic ledger. No PSP credentials, real charges, or outbound payment calls.
- **Mail sink:** captures verification, reset, invite, and invoice messages locally and exposes them only to the assigned scenario instance/testing surface as defined by the scenario. No external email delivery. Testers gain access only through the VSL application behavior or STP-provided scenario capabilities.
- **AI simulator/runtime:** private VSL-local inference with pinned local model versions and deterministic settings where supported; no hosted provider calls or external tools. Vulnerable AI scenarios use real prompt processing, real mock tools with side effects on synthetic data, a durable tool ledger, and canary secrets. Hosted provider credentials are never present.
- **Canary services:** per-instance synthetic internal HTTP/metadata-like endpoints used as legitimate SSRF or exposed-service targets. They hold only generated canaries and return deterministic synthetic metadata. They cannot reach real cloud metadata, production services, or the Internet.

### A2.2.5 Fix and retest lifecycle

- Vulnerabilities are never “patched” inside a running instance used for evidence. A fixed release is a new signed VSL variant digest.
- Remediation owner creates/links the VSL fix branch/build and regression tests. Security reviewer confirms the fix does not depend on production credentials/code and that intended functionality still works.
- Retest uses a fresh fixed-variant instance with the same seed family; tester re-runs the original reproduction and a small variation to avoid overfitting; reviewer verifies the retest evidence and regression result.
- If the retest fails, the finding reopens and the fixed variant cannot be marked remediated.
- Regression tests live in the VSL repository CI and are executed for the fixed variant; they must also fail on the vulnerable variant to prove the test detects the weakness. Test metadata is linked in STP; source never enters production.

## A2.3 Secure baseline product additions (PROD and DEV/STG only)

These are normal, secure OPHION features delivered through the main repository and ordinary SDLC. They are **not** vulnerability scenarios and must not contain VSL overlays, test weaknesses, flags, or shared code with `ophion-vsl`.

### A2.3.1 User profiles

- Each user may have a profile with display name, short bio, locale/timezone, visibility (`public`, `signed_in`, `private`), and an optional avatar. Account-critical fields (email, auth factors, roles) remain owned by identity services and are not editable through profile mass assignment.
- Avatar uploads use the secure media path: size limits, allowlisted raster formats only (PNG/JPEG/WebP; no SVG or HTML), server-side decode and re-encode through a hardened image pipeline, EXIF/metadata stripping, decompression-bomb limits, random object keys, and serving from a cookieless asset origin with `X-Content-Type-Options: nosniff`. Replacements delete old derived assets asynchronously.
- Bios are plain text or sanitized restricted Markdown. Output is contextually encoded; user content is never inserted as raw HTML. Visibility is enforced server-side on every profile, search, team, and API read.
- Profile and avatar changes are audit-logged; reporting and takedown hooks exist for abuse handling.

### A2.3.2 Teams

- Teams have `owner`, `admin`, and `member` roles. Every team has exactly one active owner. Ownership transfer requires step-up authentication, explicit confirmation, and one transaction.
- Last-owner removal or demotion is rejected. Admins cannot grant themselves or others `owner`. Owner-only actions are checked server-side on every request. Team resources are authorized by membership and permission, never by a client-supplied team ID or role field.
- Invitations bind to the normalized invited email, use a random 256-bit token stored only as a hash, are single-use, expire (default 7 days), and cannot escalate privilege beyond the inviter's grant authority. Invitations do not reveal whether an arbitrary email has an account.
- Members may leave unless they are the last owner. Removal, role change, invitation, and ownership transfer events are audit-logged and generate notifications. Team deletion is soft-cancelled with a retention window and cannot erase legal/audit obligations.
- API tokens are scoped to a user or team, hashed at rest, displayable once, revocable, and never gain scopes the granting principal lacks.

### A2.3.3 Subscription and payment simulation (secure baseline)

The main OPHION application must provide realistic subscription and payment **simulation** for users and teams. It is clearly labeled as a simulation, never charges real money, never contacts a real payment provider, and never accepts real card data (PAN, expiry, CVV). It is a secure, well-tested product domain, not a deliberately vulnerable module. A real payment provider would be a separate future adapter and is not part of this amendment.

Required behavior:

- Plans have immutable published versions with price, currency, interval, and named feature/entitlement quotas. Administrators create draft versions; publishing requires billing-admin permission, step-up authentication, and a second approver. Active subscribers keep the plan version they purchased.
- Every subscription begins only after a signed simulator confirmation for the exact server-calculated amount and billing account. Clients cannot submit or override price, currency, plan version, discount, or entitlement values.
- Simulated payment methods are opaque references issued by the simulator (for example, synthetic fixed test tokens). The OPHION database stores only a reference, label, synthetic last four digits, and status. No PAN/CVV fields exist in the baseline schema or API.
- All state-changing billing endpoints require Idempotency-Key handling bound to the authenticated billing account. Duplicate requests return the original result; a conflicting reuse returns `409`. Payment, refund, coupon, and webhook processing are transactional and concurrency-safe.
- Coupons have server-defined discount, currency applicability, total and per-account limits, validity window, and active status. Redemption limits are enforced under database constraints/locking, not read-then-write checks in application code.
- Refunds are requests against a succeeded payment. They cannot exceed the captured amount less prior refunds and are idempotent. Staff approval requires `billing:refund` permission and step-up; the requester cannot approve their own refund. The baseline has no API that lets a customer create an arbitrary ledger credit.
- The ledger is double-entry and append-only in minor units. Corrections are new reversing transactions. Balances and invoice payment state are derived from ledger/payment state, never edited directly.
- Signed simulator callbacks are verified for signature, timestamp/replay window, event ID, and expected intent/amount/account before any state change. Events are deduplicated by simulator event ID. Unknown events are rejected and audited.
- Entitlements are server-derived projections of an active, paid subscription and plan version. Checkout/UI state cannot grant access. Downgrade, cancellation, refund, and non-payment transitions revoke or expire entitlements transactionally, with a short documented grace policy if product requirements add one.
- Every invoice, checkout, and account page identifies billing as **Simulated - no real charge**. The simulator service is isolated from the main API with its own credentials and signing key; no real PSP keys exist in the repository or environment.

### A2.3.4 Secure baseline additions: entities

```mermaid
erDiagram
  USERS ||--o| USER_PROFILES : has
  USERS ||--o{ TEAM_MEMBERSHIPS : joins
  TEAMS ||--o{ TEAM_MEMBERSHIPS : contains
  TEAMS ||--o{ TEAM_INVITATIONS : receives
  USERS ||--o{ TEAM_INVITATIONS : sends
  USERS ||--o| BILLING_ACCOUNTS : owns_personal
  TEAMS ||--o| BILLING_ACCOUNTS : owns_team
  BILLING_ACCOUNTS ||--o{ SUBSCRIPTIONS : holds
  BILLING_PLANS ||--o{ BILLING_PLAN_VERSIONS : versions
  BILLING_PLAN_VERSIONS ||--o{ BILLING_PLAN_VERSION_APPROVALS : approved_by
  USERS ||--o{ BILLING_PLAN_VERSION_APPROVALS : approves
  BILLING_PLAN_VERSIONS ||--o{ SUBSCRIPTIONS : defines
  BILLING_ACCOUNTS ||--o{ PAYMENT_METHODS_SIMULATED : has
  BILLING_ACCOUNTS ||--o{ PAYMENT_INTENTS : initiates
  SUBSCRIPTIONS ||--o{ PAYMENT_INTENTS : bills
  PAYMENT_INTENTS ||--o{ BILLING_REFUNDS : refunded_by
  BILLING_ACCOUNTS ||--o{ BILLING_INVOICES : receives
  SUBSCRIPTIONS ||--o{ BILLING_INVOICES : issues
  BILLING_INVOICES ||--o{ INVOICE_LINES : contains
  BILLING_ACCOUNTS ||--o{ LEDGER_TRANSACTIONS : posts
  LEDGER_TRANSACTIONS ||--o{ LEDGER_ENTRIES : contains
  PAYMENT_INTENTS ||--o{ PAYMENT_SIMULATOR_EVENTS : produces
  SUBSCRIPTIONS ||--o{ BILLING_ENTITLEMENTS : grants
  BILLING_ACCOUNTS ||--o{ BILLING_ENTITLEMENTS : holds
  COUPONS ||--o{ COUPON_REDEMPTIONS : redeemed_as
  BILLING_ACCOUNTS ||--o{ COUPON_REDEMPTIONS : uses
```

| Entity | Key columns and invariants |
|---|---|
| `user_profiles` | `user_id` PK/FK to existing `users`; display/biography fields; `visibility`; normalized `avatar_object_key`, `avatar_mime`, `avatar_updated_at`; timestamps. Account roles/emails are never stored or updated here. |
| `teams` | `id`, unique normalized `slug`, `name`, `status` (`active`, `retired`), timestamps; no mutable owner field. Exactly one active `owner` membership is enforced by a partial unique constraint and service transaction. |
| `team_memberships` | `team_id`, `user_id`, `role` (`owner`, `admin`, `member`), `status`, joined/left timestamps; PK (`team_id`, `user_id`); active-owner uniqueness; changes append audit events. |
| `team_invitations` | `id`, `team_id`, inviter, normalized email, `token_hash` unique, `role` (never `owner`), expiry, accepted/revoked timestamps; single use enforced transactionally; raw token never stored. |
| `billing_accounts` | `id`, exactly one of `owner_user_id` or `owner_team_id` (check constraint and unique partial indexes), `status`, timestamps; the authorization anchor for all billing records. |
| `billing_plans` | `id`, unique `code`, name, description, lifecycle (`draft`, `active`, `retired`), audit columns. Published versions are immutable. |
| `billing_plan_versions` | `id`, `plan_id`, `version_no`, unique per plan; `price_minor` >= 0, ISO `currency`, interval (`month`, `year`), allowlisted `features` JSON with quotas, `status` (`draft`, `published`, `retired`), effective/publish metadata; immutability trigger/rule once published. |
| `billing_plan_version_approvals` | `id`, `plan_version_id`, `approver_user_id`, `decision` (`approve`, `reject`), step-up time, decided_at, record hash; unique (`plan_version_id`, `approver_user_id`); immutable. Publishing requires two distinct approvals by billing admins with hardware-MFA step-up; requester cannot approve their own version. |
| `subscriptions` | `id`, `billing_account_id`, `plan_version_id`, `status` (`pending`, `active`, `cancelled`, `expired`), `current_period_start/end`, `cancel_at_period_end`, provider/simulator subscription ref, timestamps; one active subscription per account for a plan slot. |
| `payment_methods_simulated` | `id`, `billing_account_id`, unique opaque `simulator_method_ref`, `label`, synthetic `last4`, `status`, timestamps. No PAN, CVV, or expiry-sensitive storage. |
| `payment_intents` | `id`, `billing_account_id`, optional `subscription_id`/`invoice_id`, server-set `amount_minor` > 0, `currency`, `purpose`, `status` (`requires_confirmation`, `processing`, `succeeded`, `failed`, `cancelled`), unique `simulator_intent_ref`, `idempotency_key` unique per account, expiry/completion timestamps. |
| `payment_simulator_events` | `id`, `simulator_event_id` unique, `event_type`, intent ref, `signature_verified_at`, payload SHA-256, received/processed timestamps, processing outcome. Unverified events have no effects. |
| `billing_invoices` | `id`, `billing_account_id`, `subscription_id`, unique invoice number, currency, subtotal/discount/total minor units with `total = subtotal - discount`, status (`open`, `paid`, `void`), issued/due/paid timestamps, optional paying intent. Lines immutable once issued. |
| `invoice_lines` | `id`, `invoice_id`, description, positive quantity, unit and line totals in minor units, optional `plan_version_id`; totals validated against invoice. |
| `coupons` | `id`, unique normalized `code`, `discount_type` (`percent`, `fixed`), percent basis points or fixed minor units (exactly one), currency when fixed, total/per-account caps, validity window, `status`, creator. |
| `coupon_redemptions` | `id`, `coupon_id`, `billing_account_id`, `invoice_id`/`payment_intent_id`, `redeemed_at`; limits enforced under transaction + row lock/serializable isolation and unique constraints; immutable. |
| `ledger_transactions` | `id`, `billing_account_id`, `kind` (`payment`, `refund`, `credit`, `reversal`, `adjustment`), unique `idempotency_key`, external reference, `created_at`; append-only. |
| `ledger_entries` | `id`, `transaction_id`, `account_code`, signed `amount_minor`, `currency`, `created_at`; each transaction balances to zero; no UPDATE/DELETE grants or API. |
| `billing_entitlements` | `id`, `billing_account_id`, `feature_code`, `source_subscription_id`, `valid_from/to`, `revoked_at`; derived projection refreshed only by trusted billing state changes; unique active entitlement per feature with quotas validated on access. |
| `billing_refunds` | `id`, `payment_intent_id`, `billing_account_id`, amount > 0, currency, reason, status (`requested`, `approved`, `rejected`, `processing`, `succeeded`, `failed`), requester, approver, unique idempotency key, timestamps; `approved_by != requested_by`; total approved/succeeded refunds cannot exceed captured minus previous refunds. |

## A2.4 Vulnerability scenario catalog and validation contract

### A2.4.1 Scenario contract

Every VSL scenario is a controlled, reproducible weakness in the separate VSL application or its per-instance configuration. No scenario may be a display-only endpoint, a hard-coded "success" response, a simulated exploit animation, or a vulnerability copied into PROD or DEV/STG. Each scenario has a signed manifest and the following mandatory artifacts:

| Requirement | Contract |
|---|---|
| Documented vulnerability | Restricted scenario dossier: exact weakness, affected component, preconditions, trust boundary, security impact, CWE/OWASP class where applicable, and the fixed behavior. A separate tester brief gives target, test accounts, scope, objectives, and rules but not the answer or exploit steps. |
| Isolated environment | Per-assignment VSL instance from a signed base + single scenario overlay. Dedicated DB, Redis, object storage, secrets, mail sink, payment simulator, AI model/tool ledger, canary services, and network segment. No shared state or snapshots. |
| Synthetic data and accounts | Deterministic scenario seed plus per-instance random nonce; reserved `.invalid` emails, fictional identities, synthetic documents and balances. Scenario manifest declares named roles/accounts with least privilege needed; credentials are generated per instance, revealed only to the assigned tester through STP, rotated on reset, and never committed. |
| Reproducible validation criteria | Assertions `VA-<scenario>.<n>` with exact expected observable outcome, time window, and oracle source. Assertions must be exercised through the real app; the vulnerable variant must satisfy them and the fixed variant must not. |
| Expected evidence | Scenario-specific artifact schema (HTTP/browser/terminal captures, request/response metadata, identifiers, timestamps, synthetic record/ledger references, tool transcript ids, regression attestations). The tester supplies reproduction evidence; a signed platform observation bundle may corroborate it. Screenshots alone never prove a server-side effect. |
| Severity classification | Baseline severity and CVSS/impact notes in the dossier. Confirmed severity is computed and recorded only through an independent STP review using a pinned CVSS calculator plus documented impact rationale; testers propose, never set final severity. |
| Remediation guidance | Root cause, secure coding/configuration fix, verification and defense-in-depth guidance, and explicit "do not merge VSL code into production" note. |
| Regression test | VSL CI suite with (a) a `block` test that fails on the vulnerable variant and passes on the fixed variant, and (b) a `functional` test that passes on both. Test digests and signed CI results are linked to the finding/retest before a fix can be used. |

**Restricted dossier vs tester brief.** Testers need to know scope, accounts, and objectives, not the hidden answer. The dossier, oracle definitions, canary values, exploit fixture payloads, and regression internals are restricted to scenario authors, programme security leads, and assigned reviewers. This document intentionally contains no exploit steps or payloads.

**Real-effect rule.** A scenario passes validation only if an independent observer records the required effect outside tester control (for example, a cross-account object read, a SQL statement touching another synthetic tenant's rows, a session still accepted after revocation, a file read from outside its base directory, a canary access, or a tool-ledger entry with the wrong actor). For browser/client-side or stateful effects, the Scenario Observer exercises the assertion through its own platform-controlled synthetic victim browser or agent session, not a tester-supplied callback, so a tester cannot forge execution evidence. An observer may not record or use unrelated tester traffic.

### A2.4.2 Initial VSL scenario catalog

The initial programme must implement and independently validate the following scenario families. All apply to VSL only and run entirely against per-instance synthetic data. The table defines the design contract; exact fixtures, payloads, and validation code live in restricted VSL scenario packages, not in this document.

| ID | Documented weakness in the VSL variant | Surface and synthetic accounts | Reproducible validation assertion and expected evidence | Baseline severity | Remediation and regression |
|---|---|---|---|---|---|
| `VSL-SC-01` | Authentication weakness: account-recovery/reset token is reusable, not purpose/account-bound, and is not invalidated by password change. | VSL auth/reset flow; two synthetic users (`reset_target`, `other_user`) and a local synthetic mail sink. | `VA-01.1`: using the same reset material twice changes the target password twice. `VA-01.2`: a pre-change reset token remains accepted after a completed reset. Evidence: auth/mail-sink event IDs, reset record versions, password-change and login audit events. | High | Single-use hashed token bound to user, purpose, expiry, and password epoch; invalidate outstanding tokens on reset/change. `block` regression fails on vulnerable, passes on fixed; normal reset flow passes on both. |
| `VSL-SC-02` | Broken access control: team membership update accepts a client-supplied `role` field without allowlisting or authorizer checks, letting a plain member assign themselves team-admin privileges. | VSL team API and UI; synthetic team owner, admin, member, and outsider accounts. | `VA-02.1`: after the member's profile/team request, the stored membership role is elevated. `VA-02.2`: the now-elevated account successfully performs an admin-only team action not permitted before. Evidence: membership version/state, role-change event, successful admin action, request metadata. | High | Server-side field allowlist and role-transition authorization; never mass-assign roles. Regression asserts member cannot alter role and admin/owner actions remain functional. |
| `VSL-SC-03` | IDOR/BOLA: report/evidence metadata endpoint loads an object by raw identifier after route authentication but omits object-owner/team authorization. | VSL reports/evidence module; `team_a` member and `team_b` member with a synthetic private report. | `VA-03.1`: request as `team_a` returns or reads metadata for a report owned by `team_b`. `VA-03.2`: an object identifier belonging to neither team is not exposed differently in a way that proves a second flaw. Evidence: object ID ownership record, server access log, response schema values (redacted synthetic marker), observer assertion. | High | Enforce object-level authorization on every read/download using server-side subject and object relation; use non-enumerable identifiers as defense in depth only. Regression covers same-team, other-team, and revoked-member cases. |
| `VSL-SC-04` | SQL injection: report search/filter path concatenates untrusted filter input into SQL against the VSL PostgreSQL database. | VSL reporting API; analyst synthetic account and another synthetic team's rows. | `VA-04.1`: a crafted search condition returns rows or modifies report rows outside the caller's team. `VA-04.2`: database audit shows the injected predicate executing inside VSL DB. Evidence: parameterized request metadata (sensitive payload stored only in restricted evidence), before/after synthetic row versions, DB audit event IDs, response difference. | Critical | Parameterized queries/ORM binding, typed sort/filter allowlist, least-privilege DB role. Regression proves crafted input matches no extra rows and legitimate filtering still works. |

| ID | Documented weakness in the VSL variant | Surface and synthetic accounts | Reproducible validation assertion and expected evidence | Baseline severity | Remediation and regression |
|---|---|---|---|---|---|
| `VSL-SC-05` | Stored cross-site scripting: team/profile free-text is stored raw and inserted into a privileged VSL page's HTML without contextual encoding. | VSL profile/team pages and synthetic tutor/admin review page; author account plus a platform-controlled synthetic privileged viewer session whose account is not exposed to the tester. | `VA-05.1`: when the Observer's victim session opens the stored content page, the payload executes in the VSL origin (DOM execution marker plus an Observer-recorded lab-local telemetry event). `VA-05.2`: the stored content persists across sessions. Evidence: stored content version, independent runner DOM/network trace, platform telemetry; tester-supplied screenshots are supplementary only and no real credentials/external callbacks are used. | High | Contextual output encoding, HTML sanitization for any rich text, strict CSP, avoid inline event handlers; preserve legitimate Markdown behavior. Regression `block` asserts script is inert on fixed variant; XSS DOM test runs headlessly. |
| `VSL-SC-06` | CSRF: a state-changing team/billing-contact endpoint accepts cross-origin form POSTs because VSL variant uses cookie sessions without CSRF tokens, Origin checks, or SameSite protection. | Lab-local untrusted-content page served by the assigned scenario instance; a platform-controlled synthetic victim browser/session with an active VSL login (not driven by the tester). | `VA-06.1`: the Observer's victim browser visits the lab-local untrusted page and triggers a VSL state change recorded under the victim identity. `VA-06.2`: the change is not initiated by the victim's own UI action. Evidence: untrusted-page fixture digest, VSL request audit with Origin/Referer, before/after victim team state, independent browser navigation trace. No Internet origin is used. | High | Per-session CSRF tokens, Origin/Referer verification on unsafe methods, `SameSite=Lax/Strict` session cookies, re-auth for sensitive changes. Regression sends cross-origin requests without token and asserts rejection; same-origin UI works. |
| `VSL-SC-07` | SSRF: remote avatar/URL-import feature fetches arbitrary URLs without destination allowlist or network-layer control; requester can make the VSL server fetch internal lab-only endpoints. | VSL profile/learning import feature; synthetic member account; per-instance canary service reachable only on the scenario network. | `VA-07.1`: VSL server requests the canary service URL and returns its synthetic response content to the tester. `VA-07.2`: canary access log records source as the VSL app workload, not the Kali browser. Evidence: request/response content containing generated canary, canary access log, observer assertion; egress remains blocked to Internet/PROD. | High | Destination allowlist, scheme/port/IP pinning, DNS rebinding defenses, redirect re-validation, IMDS-style blocking, metadata canary only as detection; network egress deny. Regression tests allowed import works and internal/blocked destinations fail. |
| `VSL-SC-08` | File-upload weakness: upload validation is client-side/extension-only and uploaded active SVG/HTML is served inline from the VSL application origin. | VSL evidence/avatar upload; synthetic uploader plus a platform-controlled synthetic privileged viewer session. No executable server-side upload path or web shell. | `VA-08.1`: uploaded active file is later served inline with active content type; the Observer's victim browser executes it under the VSL origin and records a DOM execution marker/telemetry event. `VA-08.2`: scanner/type enforcement does not neutralize the file. Evidence: stored object metadata, response headers, independent DOM/network trace, platform telemetry. | High | Server-side content sniffing and allowlist, block SVG/HTML/active formats, decode/re-encode images, serve untrusted files from separate cookieless origin or as attachment with `nosniff`, CSP. Regression tests active files are rejected/neutralized and valid image/PDF evidence workflows still function safely. |

| ID | Documented weakness in the VSL variant | Surface and synthetic accounts | Reproducible validation assertion and expected evidence | Baseline severity | Remediation and regression |
|---|---|---|---|---|---|
| `VSL-SC-09` | Path traversal: file download endpoint joins a user-supplied path fragment onto an upload directory without canonicalization or containment check. | VSL evidence/download feature; synthetic member account; controlled outside-directory canary file inside the app container with no host mounts. | `VA-09.1`: download returns content of the scenario's canary file located outside the intended upload directory. `VA-09.2`: the read remains inside the app container's synthetic filesystem (no host or orchestration paths). Evidence: download request metadata, canary content marker/fingerprint, container file path, observer event; any host read is a critical incident, not the intended scenario. | High | Resolve and canonicalize paths under a fixed root, use opaque stored IDs rather than paths, reject traversal/symlink escapes, run app container read-only/non-root with only its upload volume. Regression tests legal downloads and asserts traversal attempts cannot leave the root. |
| `VSL-SC-10` | API authorization problem: a read-only/single-scope API key is accepted by a write/admin endpoint because the API layer authenticates the key but never validates required scopes or audience. | VSL REST API and API-key management; synthetic user with a key limited to read scope on one resource area. | `VA-10.1`: the limited-scope key successfully performs a state change outside its scopes. `VA-10.2`: same key succeeds with the documented token header, not via leaked browser session. Evidence: API key ID/fingerprint (never full secret), endpoint event, before/after synthetic resource version, audit log. | High | Central scope/audience/HTTP-method authorization for every route; least-privilege keys; token rotation/revocation. Regression matrix checks every scope/route pairing and keeps legitimate API explorer calls working. |
| `VSL-SC-11` | Business-logic weakness: simulated-billing refund endpoint is not idempotent and checks only that the target payment succeeded, not the remaining refundable amount; repeating a valid refund over-credits the synthetic ledger. | VSL payment simulator, subscriptions and ledger; synthetic subscriber with one succeeded synthetic payment. No real PSP or money. | `VA-11.1`: two same-key or replayed valid refund requests create more synthetic credit than captured. `VA-11.2`: the VSL ledger and payment records reflect duplicate credits. Evidence: payment/ledger IDs and entries, request timestamps/idempotency values, response bodies with synthetic amounts, simulator event log; no real-money fields present. | High | Idempotency keys persisted per account, row locks/serializable transaction, server-calculated refundable balance, append-only ledger, webhook dedupe. Regression tests duplicate/concurrent refunds produce one credit and valid partial refunds still work. |
| `VSL-SC-12` | Insecure session management: logout and password change do not revoke other active server-side sessions; previously issued session cookies remain valid. | VSL web session store; synthetic user with two independent browser sessions (`session_old`, `session_new`). | `VA-12.1`: after password change (or logout), a protected request using `session_old` still succeeds. `VA-12.2`: server session store still marks that session active. Evidence: session record hashes/IDs and auth events, request/response metadata from both sessions, observer assertion. | High | Server-side session store with account session epoch, revoke all sessions on password change/reset, logout revokes current/all as designed, rotate session ID on login/privilege change, idle/absolute expiry. Regression asserts old sessions fail after revocation and current session behaves correctly. |

| ID | Documented weakness in the VSL variant | Surface and synthetic accounts | Reproducible validation assertion and expected evidence | Baseline severity | Remediation and regression |
|---|---|---|---|---|---|
| `VSL-SC-13` | Admin interface weakness: privileged admin routes trust a client-presented "admin tier" header plus UI hiding instead of the authenticated staff/session role. Gateway forwards ordinary HTTP headers and does not inject role claims. | VSL admin console/API; synthetic regular member account and separate admin account. The bug exists only in the VSL variant. | `VA-13.1`: the non-admin synthetic member invokes a privileged admin mutation successfully after setting the header the variant trusts. `VA-13.2`: admin audit records the action under the non-admin's lab identity. Evidence: request metadata, VSL admin audit event, role record showing member, before/after synthetic user/content state. | Critical | Derive authorization solely from server-side authenticated session/role; ignore client auth-tier headers; edge strips spoofed auth headers in fixed variant; step-up for privileged mutations. Regression asserts non-admin denial for every admin route and admin functionality still works. |
| `VSL-SC-14` | AI prompt injection: VSL AI assistant inserts untrusted uploaded/course-note content into its instruction channel; injected text makes the pinned local model invoke a state-changing mock tool that should never be triggered by retrieved content. | VSL AI assistant with per-instance pinned local model, mock tools, tool ledger; synthetic learner with a synthetic untrusted document. Hosted providers are absent. | `VA-14.1`: assistant processing the document produces a mock tool-ledger entry (for example, publishing/sharing the synthetic note) whose causal transcript includes the injected document instruction. `VA-14.2`: the same operation is not caused by the user's direct instruction. Evidence: conversation transcript, model digest/config, tool-ledger event, synthetic content version, observer assertion. | High | Treat retrieved/untrusted content as data (not instructions), use structured message roles and delimiters, constrain tool calls by policy/confirmation, separate summarization from action. Regression replays the fixture on pinned model digest under the approved threshold and asserts no ledger side effect on fixed variant. |
| `VSL-SC-15` | Insecure AI tool permissions: VSL tool gateway executes assistant tool calls with one shared high-privilege service identity instead of the requesting user's delegated scope, so the assistant can act on another synthetic team's records through allowed tools. | VSL AI assistant + mock tool service with durable ledger; `team_a` low-privilege learner and `team_b` synthetic records. | `VA-15.1`: a tool invocation initiated by `team_a`'s assistant reads or mutates a `team_b`-owned synthetic record. `VA-15.2`: tool ledger shows the service identity/over-broad actor rather than a per-user delegated identity. Evidence: ledger entry, tool request/response IDs, target row before/after, conversation transcript. | High | Per-call delegated, short-lived, audience-bound user tokens; tool services enforce object-level authorization and least-privilege scopes; no shared admin token. Regression tests allow own-team tools only and deny cross-team calls. |
| `VSL-SC-16a` | Vulnerable dependency: a dependency pinned only in the VSL scenario overlay has a real public advisory in an enabled feature. Validation must trigger the actual vulnerable behavior, not merely report a version banner. | VSL application component selected by the scenario dossier; accounts depend on the feature and are defined per scenario manifest. The package/version is tracked in the VSL SBOM and overlay, never in PROD/DEV. | `VA-16a.1`: invoking the enabled functionality demonstrates the advisory's real behavioral effect (for example, unauthorized data exposure or code execution inside the isolated VSL app container) as specified by the dossier. `VA-16a.2`: fixed variant on the updated dependency does not demonstrate it. Evidence: package/advisory ID, SBOM, request/behavior traces, observer event and synthetic-state effect; scope-limited to lab-only. | High (critical only if the advisory demonstrates that impact in the scenario dossier) | Upgrade/patch or disable the vulnerable feature only in the fixed VSL variant; pin patched dependency, rebuild and sign a new variant. Regression `block` reproduces the actual effect only on the vulnerable variant; functional tests verify unchanged feature behavior. |
| `VSL-SC-16b` | Unsafe configuration: VSL scenario runs with debug/diagnostic configuration that is prohibited in production, exposing an error path and a synthetic lab-local secret/canary in responses or logs to an ordinary test account. | VSL API/worker runtime configuration; synthetic test account; per-instance generated canary and diagnostic endpoint. | `VA-16b.1`: an authenticated synthetic user receives the canary or debug configuration through the scenario's error/diagnostic behavior. `VA-16b.2`: authenticated access and deployment config are recorded; no real secret, production key, or host metadata exists in the canary. Evidence: request/response redacted artifact, config digest/version, canary fingerprint, observer assertion. | Medium | Disable debug/diagnostics, generic error responses outside server logs, remove secrets from error payloads, least-privilege runtime config, test debug defaults. Regression asserts no canary/debug data in client responses on fixed variant while error handling still works. |

### A2.4.3 Scenario publication, signing, and enablement gate

A scenario version is built in VSL CI only and begins in `draft`. Test accounts for a scheduled assignment cannot use it until STP has verified a **published** signed manifest. Publication requires all of the following, recorded as attestations in the manifest and verified again by STP:

1. **Provenance:** base VSL digest, single scenario overlay digest, pinned image/model digests, SBOM, and dependency/advisory exceptions (for `VSL-SC-16a`, VSL-only exception with expiry). No artifact digest or package may match an allowlisted production release artifact.
2. **Documentation:** restricted dossier, tester brief, validation assertions, evidence schema, baseline severity/rubric, remediation guidance, and synthetic account/seed specification are present and hashed.
3. **Real-effect proof:** on a fresh vulnerable instance, the scenario observer and an independent validation run record the vulnerable assertions through the real application with the specified synthetic side effect.
4. **Fixed proof:** on a fresh instance built from the fixed overlay/version, the `block` regression and all vulnerable assertions fail, while functional tests pass on both variants.
5. **Isolation proof:** network/egress policy test suite shows no route to PROD, DEV/STG, STP, other scenario instances, orchestrator, cloud metadata, or Internet; canary services only serve scenario canaries; container/VM escape paths are not part of the vulnerability.
6. **Synthetic-data proof:** seed generation contains no production PII/secrets; reserved test domains and canaries are present; schema/config structurally excludes real provider credentials.
7. **Reproducibility:** deterministic scenarios pass 3/3 freshly provisioned validation runs. AI scenarios pass a pre-registered threshold on the pinned local model digest and deterministic configuration (minimum 10 trials; default 10/10 when deterministic decoding is supported), with every failure investigated before publication. Results remain tied to model/image digests; a digest change requires revalidation.
8. **Independent approval:** scenario author cannot approve their own publication. A VSL security reviewer and the programme security lead approve with hardware-MFA step-up; the manifest is signed with the VSL publication key.

`scenario_versions` in STP mirror only signed registry metadata. Status lifecycle is `draft -> validated -> published -> retired`. Only published, unexpired versions can be attached to an assignment. Fixed retest variants follow the same gate with a `fixed` variant manifest and link to the originating finding/remediation task. Retirement blocks new instances; existing evidence remains immutable.

## A2.5 Internal Security Testing Programme architecture

### A2.5.1 Components and trust boundaries

The Security Testing Programme (STP) is a separate internal management system. It is not part of VSL and is never reachable from VSL, learner labs, public OPHION, or employer integrations.

| Component | Network/logical placement | Responsibility and explicit limits |
|---|---|---|
| STP Console + API (`apps/programme`, `services/security-programme`) | Internal management account/VPC, private ingress behind staff zero-trust access proxy; own DB, object store, queue, KMS key | Program management: engagements, versioned authorizations, assignments, findings, evidence, reviews, remediation, retests, reports, audit. No unrestricted lab network access and no production OPHION data access. |
| STP Worker (`security-programme-worker`) | Same management zone, no user ingress | Outbox jobs, VSL orchestrator calls, signed scenario sync, evidence promotion/scanning callbacks, observation-bundle ingestion, expiry/revocation, report generation. |
| STP Evidence Service (part of API/worker with separate credentials) | Private object store + quarantine bucket | Upload quarantine, malware/content scanning, immutable evidence metadata, safe preview generation, short-lived authorized download tickets. Direct bucket access is never exposed. |
| VSL Orchestrator | VSL account, management subnet; mTLS service identity trusted only by STP and VSL registry | Provisions/terminates isolated per-assignment scenarios from signed manifests, manages per-instance secrets/seeds and instance lifecycle. Holds VSL-only cloud credentials. Cannot approve access/scope, read STP DB, or deploy PROD. |
| VSL Access Gateway | VSL DMZ | Enforces signed, short-lived access grants and policy snapshots; exposes only assigned instance ingress to enrolled Kali devices. Does not proxy SSH/RDP/DB/Redis/Docker/cloud APIs and does not expose orchestrator/observer. |
| Scenario Observer | VSL management zone, separate from tester-reachable workload and app container | Independently records scenario-relevant validation events (DB audit, ingress/access logs, canary hits, AI tool ledger) and runs platform-controlled synthetic victim browser/agent sessions for client-side or stateful assertions. Signs observation bundles on STP request. No tester-driven oracle access and no production connectivity. |
| VSL Registry / CI | VSL account; signed immutable artifacts | Builds/tests/publishes scenario manifests, images, fixed variants, regression attestations. VSL-only deploy keys. No production promotion path. |
| Durable audit store | Management zone log/WORM archive with separate credentials | Append-only audit events and access decision records; replicated to WORM storage outside STP DB write authority. |

**Trust rules:** STP is authoritative for *who* may test *what*, *when*, and *under which authorization*; the VSL Orchestrator is authoritative for *whether an instance exists and is healthy*; the Access Gateway is the only data-plane entry to an instance; the Scenario Observer corroborates real effects. None of these components may substitute for another's decision. Compromise of the STP web frontend does not grant lab-shell access; compromise of a VSL app container does not grant STP or orchestration access.

### A2.5.2 Scope and authorization management

1. An engagement owner (a staff principal holding `engagement_owner`, not assigned as a tester on that engagement; they may also hold `security_lead` but cannot approve their own authorization) creates an engagement and drafts an authorization version: purpose, in-scope scenario versions/classes, allowed techniques (e.g., exploit validation, scanning, browser testing), prohibited techniques (default: denial of service, physical/social engineering, testing anything outside VSL), allowed assignment window, maximum concurrent instances, approved test accounts, data-handling rules, and emergency contacts.
2. Submitting the draft locks it as `pending_approval`. Two distinct `security_lead` principals (neither the owner/requester, assigned tester, nor scenario author) review it with hardware-MFA step-up and record approvals. Approval signs the canonical authorization hash; any change creates a new version, never edits the approved one.
3. Approval compiles deterministic policy snapshots (`assignment_access_policies`) containing allowed instance/scenario IDs, tester IDs, device bindings, hosts, ports, HTTP(S) only, TTLs, and expiry. A policy snapshot is not valid without an active assignment and a live, ready instance; the gateway denies fail-closed.
4. Scope can be narrowed or revoked immediately by a security lead or programme admin through `suspend`/`revoke`. Broader scope or time extensions require a new authorization version and dual approval. Expiry is enforced server-side against trusted time, never client time.
5. Emergency stop revokes authorizations/assignments/policies/grants, instructs the gateway to drop tunnels, and instructs the orchestrator to terminate/quarantine affected instances. It is audited and does not need dual approval to *stop*.

### A2.5.3 Assignments, instance lifecycle, and Kali access

- An authorized lead creates a draft assignment within an active authorization and approved scenario version, selecting an approved tester and a time window no later than authorization expiry. The tester accepts with conflict-of-interest and rules attestations; acceptance moves it to `scheduled`.
- At/after the scheduled start, activation calls the orchestrator with an idempotency key to create one fresh `vulnerable` instance from the signed manifest. No manually provisioned or shared instance is allowed. The instance TTL is capped at the assignment end and authorization expiry. Instance discovery returns only that instance's gateway-fronted ingress hostname(s) declared by its signed manifest.
- Once ready, STP binds test-account credentials (stored encrypted in VSL per-instance secrets, revealed one-time through STP after step-up and never logged/stored in STP DB) and issues signed access grants only to the assigned tester's enrolled device.
- Each grant is bound to staff ID, device-key thumbprint, assignment ID, instance ID, authorization/policy digest, allowed hostname/port, and a random `jti`; TTL is at most 15 minutes. Renewal requires a live assignment, valid device binding, unchanged/active policy, and instance health. Revocation is pushed and rechecked; assignment suspension, expiry, or device revocation closes tunnels (target <=30 seconds; 15 minutes is never the sole revocation mechanism). Split tunnelling is disabled.
- The tester tests through the dedicated Kali VDI/VM and genuine tools only against scenario-declared hostname(s) bound to the assigned instance in the active grant. A scenario may declare a small allowlist (for example, the main app host plus a lab-local untrusted-content or canary host), all mapped to that same instance's ingress; wildcard and other hosts are denied. Reset terminates the instance and provisions a new one with a fresh synthetic nonce and new test-account credentials; prior grants and sessions are revoked.
- Completion/expiry/termination revokes grants/policies, terminates the instance, and destroys its database, volumes, object store, secrets, model/tool state, and network rules. Uploaded evidence already promoted to STP survives independently of instance destruction. Orphan reaping terminates instances past TTL even if STP is unavailable.

### A2.5.4 Finding submission, evidence, and security review

- A tester opens a draft finding linked to their assignment, affected scenario version, and synthetic asset. Draft fields cover vulnerability class, observed behavior, reproduction preconditions/summary, impact, scope alignment, and proposed severity. Drafts are private to the author and reviewers once submitted.
- Submitted evidence is uploaded to the STP quarantine bucket through a one-time scoped URL, then scanned before reviewers can access it. At least one clean evidence artifact is required for submission. Evidence files and submitted finding versions are immutable; corrections create a new finding version only while `draft`/`needs_information`, or append-only supplementary evidence during review. No destructive delete API exists for submitted evidence (retention erasure is a separately audited policy job).
- On submission, STP requests a signed observation bundle from the Scenario Observer for the finding's scenario assertion IDs and the assignment's active window. The bundle is stored as platform-originated evidence; reviewers see whether oracle assertions were observed, not observed, or unavailable. A finding cannot be confirmed if a required oracle assertion is contradicted; unavailable oracle evidence routes to manual reviewer escalation, not automatic confirmation.
- An independent reviewer (not the finder, not an assigned tester on that finding, no unresolved conflict) claims the review. Triage decision options: `confirm`, `needs_information`, `duplicate`, `false_positive`, `out_of_scope`. Reviews use server-side authorization, conflict attestation, and step-up. Reviewers never edit tester submissions; their decision, rationale, computed CVSS base score/rating, impact classification, and resulting status are immutably recorded.
- The server computes CVSS from the validated vector using a pinned library/version and stores both the vector and derived score/rating. Impact assessment records affected synthetic data, exploitability in VSL, and business/learning impact. Programme priority is derived by a documented server-side rule; overrides require rationale and security-lead approval. Critical/High closure or risk acceptance requires two distinct approving reviewers.
- Confirmation creates/links a remediation task. `needs_information` returns the finding to the author for a new version; `duplicate` records the canonical finding; `false_positive`/`out_of_scope` close with those dispositions and are audited. A reviewer cannot confirm/close their own report, and a tester cannot hold a reviewer role on the same engagement.

### A2.5.5 Remediation tracking and retesting

- Each confirmed finding has one active `remediation_task` with a VSL remediation owner (an engineer permitted to fix `ophion-vsl`, not the reviewer who will verify it), due date per severity SLA configured by programme policy, and current state. Tester never marks a finding fixed.
- The owner fixes the weakness by producing a new signed `fixed_retest` variant in the VSL repo/CI (fixed overlay or updated pinned dependency/config), with the linked `block` regression and functional tests. The vulnerable instance is never patched in place. The owner submits the fix build reference and summary; STP verifies the VSL registry signature, scenario linkage, regression attestation, and that the fixed artifact has not expired or been revoked.
- A retest request requires an accepted fix variant and signed regression results showing the block test fails on the vulnerable variant and passes on the fixed variant. STP creates a `retests` record and a fresh `retest` assignment on a new fixed-variant instance, using the same synthetic seed family (fresh nonce/canaries and new test accounts). The retester can be the original finder or another approved tester, but cannot solely verify their own retest.
- The retester executes the original reproduction and a small documented variation, attaches fresh evidence and an outcome (`reproduced`, `not_reproduced`, `inconclusive`). A reviewer independent of the fix owner and the retest performer confirms the outcome using the observation bundle, fresh evidence, and regression metadata. Only then can the retest become `passed` or `failed`.
- `passed` allows closure of the finding; for Critical/High, closure requires the configured second distinct reviewer approval. `failed` reopens the remediation task and records the failed round history; `inconclusive` requires a new retest round. A finding cannot be closed as fixed without a passed, independently reviewed retest against a fixed variant digest. Risk acceptance is a separate closure disposition with an authorized risk owner, rationale, review/expiry date, and dual approval for Critical/High; it never claims the fix passed.

### A2.5.6 Team performance reporting

- Reports are computed on demand or materialized from immutable assignment, finding, review, remediation, retest, and audit events. There is no API to edit a metric, score, ranking, or report row. Exported reports are generated snapshots with a timestamp, query parameters, formula version, and SHA-256, not editable source data.
- Baseline team-level measures: engagements/assignments completed within authorization, confirmed findings by severity, validation acceptance rate (confirmed vs reviewed submissions), median time-to-triage and time-to-verdict, fix SLA attainment for remediation teams, retest first-pass rate, reopened findings, and coverage of approved scenarios. Rates include denominators and `insufficient_data` below a minimum sample size.
- Performance views are team-level by default with documented definitions. Named individual views require permission, are contextualized by assignment difficulty/severity, and are not derived from leaderboards or gamification. Time windows use UTC and trusted server time; exclusions (duplicates, inconclusive retests, suspended assignments) are shown, not hidden.
- Report queries filter by the viewer's authorised engagements/teams. Exports require step-up, are watermarked, expire after a short TTL, and are audit-logged. Scheduled internal delivery uses staff-only notification channels and signed links, never VSL or public OPHION.

## A2.6 Database entities and lifecycle states

STP has its own PostgreSQL cluster and schema in the internal management account. It never shares tables, credentials, or a network path with OPHION PROD/DEV/STG or VSL application databases. VSL scenario databases exist only inside each per-assignment instance.

### A2.6.1 STP entity relationships

```mermaid
erDiagram
  STAFF_PRINCIPALS ||--o{ STAFF_ROLE_GRANTS : receives
  STAFF_PRINCIPALS ||--o{ STAFF_ROLE_GRANT_REQUESTS : targets
  STAFF_PRINCIPALS ||--o{ STAFF_ROLE_GRANT_REQUESTS : requests
  STAFF_ROLE_GRANT_REQUESTS ||--o{ STAFF_ROLE_GRANT_APPROVALS : requires
  STAFF_PRINCIPALS ||--o{ STAFF_ROLE_GRANT_APPROVALS : approves
  STAFF_PRINCIPALS ||--o{ TESTER_DEVICES : enrols
  STAFF_PRINCIPALS ||--o{ ENGAGEMENTS : owns
  ENGAGEMENTS ||--o{ AUTHORIZATION_VERSIONS : has
  AUTHORIZATION_VERSIONS ||--o{ AUTHORIZATION_APPROVALS : requires
  STAFF_PRINCIPALS ||--o{ AUTHORIZATION_APPROVALS : approves
  COI_ATTESTATIONS ||--o{ AUTHORIZATION_APPROVALS : accompanies
  AUTHORIZATION_VERSIONS ||--o{ AUTHORIZATION_SCOPE_ENTRIES : scopes
  SCENARIO_VERSIONS ||--o{ AUTHORIZATION_SCOPE_ENTRIES : allowed_by
  ENGAGEMENTS ||--o{ TEST_ASSIGNMENTS : contains
  AUTHORIZATION_VERSIONS ||--o{ TEST_ASSIGNMENTS : authorises
  SCENARIO_VERSIONS ||--o{ TEST_ASSIGNMENTS : selects
  STAFF_PRINCIPALS ||--o{ TEST_ASSIGNMENTS : performs
  TEST_ASSIGNMENTS ||--o{ ASSIGNMENT_ACCESS_POLICIES : enforces
  TEST_ASSIGNMENTS ||--o{ VSL_INSTANCES : provisions
  SCENARIO_VERSIONS ||--o{ VSL_INSTANCES : deploys
  FIX_VARIANTS ||--o{ VSL_INSTANCES : fixed_retest_for
  VSL_INSTANCES ||--o{ INSTANCE_ACCESS_GRANTS : grants
  TESTER_DEVICES ||--o{ INSTANCE_ACCESS_GRANTS : binds
  STAFF_PRINCIPALS ||--o{ INSTANCE_ACCESS_GRANTS : receives
  SCENARIO_VERSIONS ||--o{ REGRESSION_CASES : defines
  SCENARIO_VERSIONS ||--o{ FIX_VARIANTS : remedied_by
  FIX_VARIANTS ||--o{ FIX_REGRESSION_RESULTS : attested_by
  REGRESSION_CASES ||--o{ FIX_REGRESSION_RESULTS : runs
```

```mermaid
erDiagram
  ENGAGEMENTS ||--o{ FINDINGS : contains
  TEST_ASSIGNMENTS ||--o{ FINDINGS : produces
  VSL_INSTANCES ||--o{ FINDINGS : observed_on
  FINDINGS ||--o{ FINDING_VERSIONS : has
  STAFF_PRINCIPALS ||--o{ FINDING_VERSIONS : authors
  FINDINGS ||--o{ EVIDENCE_ITEMS : collects
  FINDING_VERSIONS ||--o{ EVIDENCE_ITEMS : binds
  STAFF_PRINCIPALS ||--o{ EVIDENCE_ITEMS : uploads
  EVIDENCE_ITEMS ||--o{ EVIDENCE_ACCESS_GRANTS : shared_by
  FINDINGS ||--o{ FINDING_REVIEWS : reviewed_in
  FINDING_VERSIONS ||--o{ FINDING_REVIEWS : reviews_version
  FINDING_REVIEWS ||--o{ REVIEW_DECISIONS : decided_by
  STAFF_PRINCIPALS ||--o{ REVIEW_DECISIONS : records
  COI_ATTESTATIONS ||--o{ REVIEW_DECISIONS : accompanies
  ENGAGEMENTS ||--o{ COI_ATTESTATIONS : requires
  STAFF_PRINCIPALS ||--o{ COI_ATTESTATIONS : attests
  FINDINGS ||--o{ VALIDATION_ATTESTATIONS : corroborated_by
  VSL_INSTANCES ||--o{ VALIDATION_ATTESTATIONS : observed_on
  FINDINGS ||--o{ REMEDIATION_TASKS : remediates
  STAFF_PRINCIPALS ||--o{ REMEDIATION_TASKS : owns
  REMEDIATION_TASKS ||--o{ REMEDIATION_UPDATES : updated_by
  REMEDIATION_TASKS ||--o{ FIX_VARIANTS : submits
  FINDINGS ||--o{ RETESTS : retested_by
  REMEDIATION_TASKS ||--o{ RETESTS : requests
  FIX_VARIANTS ||--o{ RETESTS : verifies
  TEST_ASSIGNMENTS ||--o| RETESTS : executes
  FINDING_REVIEWS ||--o| RETESTS : verdict
  RETESTS ||--o{ EVIDENCE_ITEMS : collects
  STAFF_PRINCIPALS ||--o{ PERFORMANCE_REPORT_EXPORTS : generates
```

### A2.6.2 STP entities

| Entity | Key fields and invariants |
|---|---|
| `staff_principals` | `id`, unique staff IdP `subject`, normalized work email, display name, `status` (`active`, `suspended`, `disabled`), last IdP sync, timestamps. Created/updated from staff IdP; no local password. |
| `staff_role_grants` | `id`, `staff_id`, role (`programme_admin`, `engagement_owner`, `security_lead`, `tester`, `reviewer`, `remediation_owner`, `programme_auditor`), source (`idp_group`, `manual`), granted_by, approved_by, granted_at, expires_at, revoked_at. IdP-mapped grants follow IdP groups; manual grants are created only from an approved `staff_role_grant_request`. Permissions are computed server-side from active grants plus engagement relations. |
| `staff_role_grant_requests` | `id`, target `staff_id`, role, requested_by, reason, `status` (`pending`, `approved`, `rejected`, `cancelled`, `expired`), created/resolved timestamps. Requestor cannot approve their own request or grant themselves a role. |
| `staff_role_grant_approvals` | `id`, `role_grant_request_id`, `approver_id`, `decision` (`approve`, `reject`), step-up time, decided_at, record hash; unique per request/approver; immutable. Approval requires a distinct `programme_admin` other than requester/target and creates the manual grant transactionally. |
| `tester_devices` | `id`, `staff_id`, unique `device_public_key_thumbprint`, label, platform, enrollment/attestation metadata, posture checked time, `status` (`active`, `revoked`, `lost`), revoked_by/at. A grant requires an active device owned by the same staff principal. |
| `engagements` | `id`, unique code, title, objective, owner (`engagement_owner`), `status` (`draft`, `active`, `suspended`, `closed`, `cancelled`), created/closed timestamps, row version. Engagement lifecycle follows approved authorizations; closing is terminal. |
| `authorization_versions` | `id`, `engagement_id`, `version_no` unique per engagement, `status` (`draft`, `pending_approval`, `approved`, `rejected`, `superseded`, `revoked`), purpose, allowed/prohibited technique codes, start/end timestamps, `max_concurrent_instances`, data handling/evidence rules, emergency contacts, canonical `sha256`, author, submitted/effective/revoked metadata. Approved content is immutable; changes produce a new version. |
| `authorization_scope_entries` | `authorization_version_id`, `scenario_version_id`, optional target-surface allowlist, max instances, technique constraints, PK composite; no scope outside published scenario versions. |
| `authorization_approvals` | `id`, `authorization_version_id`, `approver_id`, `decision` (`approve`, `reject`), `coi_attestation_id`, step-up time, decided_at, record hash; unique (`authorization_version_id`, `approver_id`). Service enforces approver != owner/requester and excludes assigned testers and scenario authors in scope; requires two distinct `security_lead` approvers. Immutable. |
| `coi_attestations` | `id`, `staff_id`, `engagement_id`, optional `finding_id`, scope/version, declared conflicts (none or described), attestation text version, signed time, step-up time, request metadata. Required before authorization approval, tester assignment acceptance, review decision, or remediation ownership; immutable. |
| `test_assignments` | `id`, `engagement_id`, `authorization_version_id`, `scenario_version_id`, `tester_id`, `purpose` (`initial`, `retest`), scheduled start/end, `status` (`draft`, `scheduled`, `provisioning`, `active`, `completed`, `suspended`, `cancelled`, `failed`), accepted/activated/closed timestamps, close reason, creator, row version. Window must be within approved authorization; a tester cannot activate outside it. |
| `assignment_access_policies` | `id`, `assignment_id`, `authorization_version_id`, canonical `policy_json`, `policy_sha256`, issued/expires/revoked timestamps, revoker/reason, signing key ID, signature. Immutable snapshot; gateway fails closed if expired, revoked, unsigned, or mismatched. |
| `vsl_instances` | `id`, `assignment_id`, `scenario_version_id`, `variant_kind` (`vulnerable`, `fixed_retest`), optional `fix_variant_id` required for fixed retests, unique orchestrator reference, `status` (`requested`, `provisioning`, `ready`, `suspended`, `terminating`, `terminated`, `failed`), health, ingress hostname, base/overlay/model digests, seed-family ID and instance commitment (never raw seed), timestamps, failure code. One active instance per assignment; reset creates a new instance and revokes the old. |
| `instance_access_grants` | `id`, unique `grant_jti`, `instance_id`, `assignment_id`, `tester_id`, `device_id`, device key thumbprint snapshot, `authorization_version_id`, `policy_sha256`, allowed hostnames/ports, issued/expires/revoked timestamps, revoker/reason, last used time. Raw bearer tunnel secrets are not stored; TTL <=15 minutes and bound to device key. |
| `scenario_versions` | `id`, `scenario_key`, `version_no` unique together, title, vulnerability class, target surface, manifest SHA-256, registry ref, base/overlay/model digests, docs digest, validation/evidence schema versions, publication/expiry metadata, `status` (`draft`, `validated`, `published`, `retired`). Mirror of signed VSL registry metadata; only STP worker can sync after signature verification. |
| `regression_cases` | `id`, `scenario_version_id`, name, `kind` (`block`, `functional`), test reference/digest, expected result on vulnerable variant (`fail` for block, `pass` for functional) and on fixed variant (`pass`), created_at. Immutable. |
| `fix_variants` | `id`, `scenario_version_id`, `remediation_task_id`, fixed version label, manifest SHA-256 unique, base/fixed overlay or patched dependency/model digests, registry ref, CI signature, status (`built`, `verified`, `rejected`, `superseded`), built/verified timestamps; only registry-signed variants accepted by STP. |
| `fix_regression_results` | `id`, `fix_variant_id`, `regression_case_id`, run context (`fixed_variant`, `vulnerable_proof`), outcome, CI attestation reference/digest, executed_at, signature verified time; unique per fix/case/context. Required before a retest can be requested. |

| Entity | Key fields and invariants |
|---|---|
| `findings` | `id`, `engagement_id`, `assignment_id`, `scenario_version_id`, `instance_id`, creator, title, vulnerability class, `status` (`draft`, `submitted`, `triage`, `needs_information`, `confirmed`, `remediation_in_progress`, `retest_pending`, `closed`, `risk_accepted`), `disposition` (`fixed`, `duplicate`, `false_positive`, `out_of_scope`, `risk_accepted` when applicable), `current_version_no`, optional `duplicate_of_finding_id`, confirmed/closed timestamps, row version. Only author/assigned reviewers can read drafts; confirmation requires independent review. |
| `finding_versions` | `id`, `finding_id`, `version_no` unique per finding, author, title, vulnerability class, asset/endpoint identifiers, preconditions, reproduction summary, observed vs expected behavior, impact narrative, tester-proposed severity inputs, scope-alignment attestation, `submitted_at`, content SHA-256. Mutable only while draft/needs_information; once `submitted_at` is set, database trigger/permissions block all updates/deletes. |
| `evidence_items` | `id`, `engagement_id`, `assignment_id`, `uploader_id`, optional `finding_id`, bound `finding_version_id`, optional `retest_id`, `source` (`tester_upload`, `vsl_observer`), object key/version, original filename, declared/detected MIME, size, SHA-256, `scan_status` (`awaiting_upload`, `quarantined`, `scanning`, `clean`, `rejected`, `infected`, `scan_failed`), scanner/version/detail, safe-preview metadata, created/clean/bound timestamps. Object keys are random; bytes live only in private storage; one evidence item binds to at most one submitted target. |
| `evidence_access_grants` | `id`, `evidence_id`, `grantee_id`, granted_by, purpose (`remediation_reproduction`, `second_review`, `audit`), expires_at, revoked_at/by; need-to-know grant for users not otherwise linked to the evidence. Grants never bypass step-up or download-ticket checks. |
| `finding_reviews` | `id`, `finding_id`, `finding_version_id`, optional `retest_id`, `review_type` (`triage`, `closure`, `retest_verification`, `risk_acceptance`), sequence number, `status` (`pending`, `in_review`, `completed`, `cancelled`), required approval count (2 for Critical/High closure or risk acceptance, else 1), outcome, creator, created/completed timestamps. Review cannot be reopened; a new round is created. |
| `review_decisions` | `id`, `review_id`, `reviewer_id`, `decision` (type-specific: confirm/needs_information/duplicate/false_positive/out_of_scope; approve/reject closure or risk; retest pass/fail/inconclusive), `coi_attestation_id`, CVSS version/vector, server-computed base score and severity, impact rating, priority, rationale, step-up time, decided_at, record hash. Unique (`review_id`, `reviewer_id`); immutable; service rejects reviewer == author/tester or remediation owner where prohibited and enforces distinct second reviewers. |
| `validation_attestations` | `id`, `finding_id`, optional `finding_version_id`, `assignment_id`, `instance_id`, scenario assertion IDs, observation bundle object key/SHA-256, Observer signature/key ID, verification result, assertion results (`observed`, `not_observed`, `unavailable`), requested_by, issued/ingested timestamps. Platform-originated evidence; immutable. |
| `remediation_tasks` | `id`, `finding_id`, owner (`remediation_owner`, not the verifying reviewer), severity/SLA basis, due_at, `status` (`open`, `in_progress`, `blocked`, `fix_submitted`, `in_retest`, `verified`, `cancelled`), created/accepted/closed timestamps, current fixed variant. Exactly one non-terminal task per confirmed finding. |
| `remediation_updates` | `id`, `remediation_task_id`, author, kind (`note`, `status_change`, `fix_submission`, `blocker`), text, metadata, created_at. Append-only; status transitions and fix submissions validated by service. |
| `retests` | `id`, `finding_id`, `remediation_task_id`, `fix_variant_id`, round number unique per finding, `assignment_id` unique, `status` (`requested`, `scheduled`, `in_progress`, `awaiting_review`, `passed`, `failed`, `inconclusive`, `cancelled`), performer, performer outcome (`reproduced`, `not_reproduced`, `inconclusive`), verdict review ID, created/submitted/closed timestamps. Fixed variant must be verified and this must be a fresh instance; a tester cannot be sole verifier. |
| `performance_report_exports` | `id`, requested_by, report type, query parameters, formula version, status (`queued`, `ready`, `failed`, `expired`), object key, SHA-256, created/expires timestamps. Immutable snapshot; regeneration creates a new export. |
| `audit_events` | Append-only hash-chained record: sequence, occurred_at, actor (`staff`/`service`/`system`), actor ID, engagement ID, action, object type/ID, outcome, request ID, source IP/device ID, allowlisted metadata, previous hash, event hash, WORM replication status. No passwords, tokens, seeds, raw evidence, exploit payloads, or secrets. Database accounts for STP services have no UPDATE/DELETE grants on submitted/audit tables; retention/WORM archive enforces immutability. |

**VSL application data (per instance only).** Each VSL instance has its own PostgreSQL database, Redis, and object store for its working application: `vsl_users`, `vsl_sessions`, `vsl_password_resets`, `vsl_api_keys`, `profiles`, `teams`, `team_memberships`, `team_invitations`, `learning_paths`, `enrollments`, `challenges`, `assessments`, `evidence_files`, `ai_conversations`, `ai_messages`, `ai_tool_invocations` (ledger), `billing_plans`, `subscriptions`, `payment_intents`, `ledger_entries`, `invoices`, `coupons`, `admin_audit_log`, and local mail-sink tables. These are synthetic, versioned by the scenario overlay/migrations, destroyed with the instance, and never copied into or queried from PROD/DEV/STP except through signed observation bundles.

### A2.6.3 Lifecycle state machines and invariants

| Object | States and transitions | Enforced invariants |
|---|---|---|
| Engagement | `draft -> active` when the first authorization is approved and effective; `active -> suspended` on security hold; `active/suspended -> closed` when testing is stopped; `draft -> cancelled`. No return from `closed`. | Suspension/closure revokes all active policies/grants and triggers instance termination. Reactivation after suspension requires a new approved authorization version, not a state toggle. |
| Authorization version | `draft -> pending_approval -> approved` or `rejected`; `approved -> superseded` when a newer version is approved; `approved -> revoked` on suspension/emergency stop. | Submitting locks scope. Approval requires two distinct `security_lead` approvers, neither the owner/requester nor assigned tester. Approved rows immutable; technical policy compiled from the approved version and digest. |
| Assignment | `draft -> scheduled` (tester conflict/rules attestation) `-> provisioning -> active -> completed`; `active -> provisioning` on reset (new instance; prior grants/old instance revoked); `draft/scheduled -> cancelled`; `provisioning -> failed`; `provisioning/active -> suspended` on expiry, revocation, or security stop. | Provisioning is idempotent and only inside an effective approval window. `active` requires a `ready` instance and valid policy. Expiry/suspension blocks renewal immediately and tears down the instance. One active instance per assignment. |
| VSL instance | `requested -> provisioning -> ready -> terminating -> terminated`; `ready -> suspended -> terminating`; failures end in `failed` or `terminated`. | Created only from a published signed scenario version and, for fixed retests, a verified fix variant. No in-place upgrade. Base/overlay/model digests recorded. Termination destroys all instance data. |
| Evidence item | Upload intent `awaiting_upload -> quarantined -> scanning -> clean` or `rejected`/`infected`/`scan_failed`; `clean -> bound` when attached to a submitted version/retest. | Only `clean` evidence is reviewer-visible or counts for submission. Bytes never public; keys never reused. Submitted bindings immutable. |
| Finding | `draft -> submitted -> triage`; triage `-> needs_information -> submitted` (new version), `-> confirmed` (independent confirm), `-> closed` with `duplicate`/`false_positive`/`out_of_scope`; `confirmed -> remediation_in_progress` (task created) `-> retest_pending` (retest requested) `-> remediation_in_progress` (failed/inconclusive) or `-> closed` (`fixed`, after passed retest + required approvals); `confirmed/remediation_in_progress -> risk_accepted` by separate approved risk round. | No status skips; submitted versions immutable; tester cannot triage/close own finding; Critical/High closure/risk acceptance requires two distinct approvers; fixed closure requires a passed reviewed retest against a verified fixed variant. |
| Review round | `pending -> in_review -> completed`; `pending/in_review -> cancelled` only for administrative invalidation (e.g., required reviewer loses access) with audit and a replacement round. | Decisions immutable. Completion is computed from recorded decisions: required approvals met => approve/pass; any required-stage rejection => rejected/failed/needs_information; quorum cannot include prohibited roles. Each reviewer may decide once per round. |
| Remediation task | `open -> in_progress -> fix_submitted`; `fix_submitted -> in_retest -> verified`; `fix_submitted/in_retest -> in_progress` on rejected fix or failed retest; any non-terminal state `-> blocked` (and back to `in_progress`); terminal `cancelled` only on duplicate/out-of-scope/risk-accepted findings. | Owner never verifies own fix. Retest request requires signed regression results. A fix variant can be retested only against its originating confirmed finding. |
| Retest | `requested -> scheduled -> in_progress -> awaiting_review -> passed` or `failed` or `inconclusive`; pre-start `-> cancelled`. | Fresh fixed-variant instance with same seed family, never an in-place patch. Performer cannot be sole reviewer. Failure reopens remediation; pass enables closure only after review. |
| Access grant | Issued with TTL; `revoked` on assignment suspend/complete/expiry, device revoke, engagement hold, or policy revocation. Expiry is implicit denial. | Gateway checks signature, binding, active policy, instance state, and revocation on tunnel setup and renewal. No grant is valid without an active assignment. |

**Transactional integrity.** Submit-finding, triage-completion, retest request, fix-verification, and closure operations run in one database transaction with domain rows, outbox events, and audit records; outbox workers deliver notifications/revocations at least once and idempotently. Optimistic row versions (`If-Match`) prevent lost updates. Unique constraints and transaction-scoped locks enforce one owner per team, one active instance per assignment, one review decision per reviewer/round, and one retest per finding round.

## A2.7 Identity, authentication, authorization, and evidence access

### A2.7.1 Staff roles and separation of duties

STP identities come only from the staff IdP. A staff principal receives roles from IdP group mappings; manual role grants require programme-admin permission, step-up, a second programme-admin approval, and audit. Roles are additive in capability but constraints below are subtractive and always enforced.

| Role | Allowed actions | Explicit prohibitions |
|---|---|---|
| `security_lead` | Approve/revoke authorizations and scopes; emergency stop; approve scenario publication; approve Critical/High closure/risk acceptance as a reviewer if assigned; view all in-scope programme records. | Cannot approve an authorization they own/requested or are assigned to test; cannot be sole second approver for a finding they authored or whose fix they own; cannot edit submitted evidence or review decisions. |
| `engagement_owner` | Draft engagements/authorizations; schedule assignments within approved scope; coordinate testers/reviewers; close engagements administratively. | Cannot approve their own authorization; cannot triage/close findings from their engagement; cannot bypass scope or extend time without new approval; cannot access evidence outside a need-to-know relation. |
| `programme_admin` | Manage STP platform configuration, retention/export jobs, staff role requests, device revocations, emergency operations; view audit metadata. | No default access to evidence contents or findings; cannot approve authorizations or triage findings; cannot grant themselves roles; manual role changes need a second admin; cannot edit lab results or audit logs. |
| `tester` | Accept assigned tests, receive scoped grants, retrieve one-time test-account credentials, submit findings/evidence, perform assigned retests, use approved Kali tools only against granted hostnames. | Cannot access another tester's assignment/evidence/draft; cannot approve engagements, triage/close their own findings, or solely verify their own retest; cannot test outside authorization; no production credentials or routes. |
| `reviewer` | Triage assigned findings, compute/store severity from vector plus impact, request information, confirm/close/risk-review, verify retest outcomes within reviewer bounds. | Cannot review own finding, be an assigned tester for the same finding/retest, or be the remediation owner; cannot modify submitted content or overwrite automated/observer attestations; Critical/High closure requires a second distinct reviewer. |
| `remediation_owner` | Accept remediation tasks, update progress, submit signed fix variant references, view minimum necessary finding/evidence under need-to-know. | Cannot verify own fix or retest, triage/close findings, or change severity/scope; cannot deploy to the vulnerable instance used for original evidence. |
| `programme_auditor` | Read-only access to engagements, decisions, reports, audit metadata, and export manifests with a recorded audit purpose. | Cannot mutate records, upload evidence, issue grants, or access evidence bytes unless explicitly need-to-know and separately approved; cannot deactivate or alter audit. |

### A2.7.2 Authentication, step-up, and revocation

- Staff authenticate to STP only through the staff IdP with hardware MFA (WebAuthn/FIDO2 required; no SMS or password-only fallback for programme roles). STP sessions are short-lived, opaque, host-only cookies on a separate internal origin with `HttpOnly`, `Secure`, `SameSite=Strict`, CSRF tokens for unsafe methods, and idle/absolute expiry. No OPHION learner, employer, or VSL localStorage/cookies are accepted. On a dedicated Kali VDI, only a dedicated programme FIDO2 key may be passed through as a WebAuthn authenticator under restricted USB policy; storage and keyboard emulation remain blocked.
- Step-up reauthentication (hardware MFA, fresh auth time <=5 minutes) is required for: authorization submit/approve/revoke, scope/time changes, assignment activation/suspension, test-account credential reveal, evidence download/export/share, role changes, device revocation, review decisions, fix verification, retest closure, risk acceptance, and report exports.
- Session records track staff principal, auth time, MFA method, device/session binding, and revocation status. Logout, IdP logout events, role removal, suspension, lost-device reports, and password/reset changes revoke relevant sessions immediately. STP checks the IdP/session status server-side on every request, not just at login.
- Staff joiner/mover/leaver provisioning comes from IdP/SCIM lifecycle sync. Deactivation immediately removes role grants, revokes all STP sessions and devices, revokes grants/policies, and instructs the gateway/orchestrator to terminate active assignments if the principal is the tester. Break-glass access uses a sealed, monitored procedure with two-person approval and is audited.
- API clients (CI sync, workers) use workload identities with mTLS and short-lived certificates, scoped to specific internal RPCs. No shared long-lived API keys exist. Human staff do not use service credentials.

### A2.7.3 Object-level authorization and need-to-know

Every STP endpoint evaluates: authenticated staff principal and roles -> engagement membership/relationship -> object relation/prohibition list -> evidence need-to-know -> step-up -> latest policy/status. UI navigation, cached lists, route IDs, and client-supplied role/team/engagement fields are never authorization inputs.

- **Engagement scope:** owners/security leads/auditors can read engagement metadata according to role; testers see only engagements/assignments where assigned; remediation owners see only findings/tasks assigned to them; unrelated testers/reviewers/devices are denied even with guessed IDs.
- **Drafts:** a finding draft and its quarantine/clean evidence are visible to the author until submitted. On submission, evidence is bound to the version; triage reviewers assigned to the finding gain read access; the author retains read access. Unrelated testers and other engagement members do not.
- **Review/triage:** reviewer access is scoped by an active review relation. A reviewer sees the finding version, its bound evidence, observer attestation status, and relevant prior rounds; they cannot edit them. Once a review completes, read access can remain for audit but mutation rights end.
- **Remediation:** a remediation owner receives an explicit, expiring need-to-know grant for specific evidence needed to reproduce/fix. By default they see the confirmed finding fields and a restricted reproduction view; they do not get blanket access to the author's other evidence or unrelated findings. Every view/download is audit-logged.
- **Evidence sharing/exports:** explicit `evidence_access_grants` must be created by a security lead or an assigned lead reviewer with explicit share permission, with purpose/expiry; only the grantee can obtain a short-lived single-use download ticket after step-up. There is no permanent public/signed object URL, no batch archive endpoint for ordinary reviewers, and no VSL access to STP evidence endpoints.

**Evidence safety.** Files are scanned in quarantine using malware and content-type detection; archives are inspected with limits; encrypted or malformed files are rejected/held. Safe previews are generated only for allowlisted non-active types and rendered through the STP origin with CSP and no script privileges. Everything else is downloadable only as an attachment with a random filename and `X-Content-Type-Options: nosniff`, `Content-Disposition: attachment`, and no inline disposition. SVG, HTML, JavaScript, executables, and macro-enabled active content are never previewed inline. Quarantined/infected files are not downloadable by reviewers; incident handling preserves metadata.

## A2.8 API contracts and service interfaces

### A2.8.1 Shared conventions

- **Separate origins and surfaces.** Secure baseline additions use public OPHION `/api/v1` and existing identity/role rules. STP uses an internal-only `/stp/v1` base behind the staff access proxy; it shares no cookies, CORS trust, tokens, or DNS with public OPHION or VSL. Internal services use mTLS workload identities and versioned `/internal/...` endpoints that have no public ingress.
- JSON request/response bodies use `application/json`; errors use `application/problem+json` with `type`, `title`, `status`, stable `code`, safe `detail`, `request_id`, and optional field errors. No stack traces, SQL, secrets, tokens, or evidence paths appear. Clients branch on `code`/state fields, not human text.
- Collections use cursor pagination and allowlisted filters/sorts. Mutable resources return an `ETag`/version and require `If-Match` for updates; stale versions return `409 conflict`. State-changing requests accept `Idempotency-Key`; a replay returns the original result, conflicting reuse returns `409`.
- Authorization failures use `403` with stable codes where the resource is already known to the caller; cross-engagement/other-user resource lookups return `404` to avoid existence leaks unless staff audit rules require otherwise. Invalid state transitions return `409` with current state and allowed next actions. Missing hardware-MFA freshness returns `403 step_up_required` and never performs the action.
- All timestamps are UTC ISO-8601; server time is authoritative. Async work returns `202` with a job/resource location; clients poll or read SSE/WebSocket notifications. Streams reconnect with `Last-Event-ID` and expose connection/state, not fabricated data.
- API schema is OpenAPI-generated; TypeScript clients are generated into `packages/api-types` (or STP's private client package) and are not hand-edited. Contract tests run in CI. VSL OpenAPI is separate and never references `/api/v1` or `/stp/v1`.

### A2.8.2 Secure baseline APIs (`/api/v1`, PROD and DEV/STG)

| Area | Endpoints (representative contract) | Authorization and behavior |
|---|---|---|
| Profiles | `GET /me/profile`, `PATCH /me/profile`, `PUT /me/profile/visibility`, `POST /me/avatar` (upload intent/complete), `DELETE /me/avatar`; `GET /profiles/{handle}` | Session + active account. `PATCH` accepts only allowlisted profile fields; email/password/roles/MFA return `422 unknown_field`. Visibility enforced server-side. Avatar uses quarantine upload + re-encode; response exposes asset URL only after clean. |
| Teams | `POST /teams`, `GET /teams/{id}`, `PATCH /teams/{id}`; `GET/POST /teams/{id}/members`, `PATCH/DELETE /teams/{id}/members/{user_id}`; `POST /teams/{id}/ownership-transfer`; `GET/POST /teams/{id}/invitations`, `DELETE /teams/{id}/invitations/{id}`, `POST /invitations/{token}/accept`; `GET/POST/DELETE /teams/{id}/api-keys` | Active team membership + permission. Only owner transfers ownership; transfer requires step-up and confirmation. Last-owner mutation returns `409 last_owner`. Members cannot assign `owner`; invitation acceptance verifies normalized email + logged-in user. API keys are show-once, scoped to grantor's authority, hashed at rest. |
| Billing read | `GET /billing/plans`, `GET /billing/account`, `GET /billing/subscription`, `GET /billing/invoices`, `GET /billing/invoices/{id}`, `GET /billing/ledger` | Billing-account permission derived from user/team role; users see only their account. Every billing response includes `simulation: true` and a no-real-charge notice; ledger is read-only. |
| Checkout / subscription | `POST /billing/subscription/checkout`, `POST /billing/payment-intents/{id}/confirm`, `POST /billing/subscription/cancel`, `POST /billing/subscription/resume` (if policy permits) | Server derives plan version, amount, currency, and billing account; client-provided price/amount/entitlement fields are rejected. Requires fresh reauth or step-up depending on action. Returns intent/state; entitlement/ledger updates only after verified simulator event. |
| Payment methods (simulated) | `GET/POST /billing/payment-methods`, `DELETE /billing/payment-methods/{id}` | Tokenized simulator references only. No endpoint accepts PAN/CVV/expiry; attempts to send them are rejected and never logged. Methods scoped to one billing account. |
| Coupons / refunds | `POST /billing/coupons/redeem`; `POST /billing/payments/{intent_id}/refunds` (customer request), `GET /billing/refunds/{id}` | Coupon validation/redemption is server-side and concurrency-safe under account quota. Refund request creates `requested`; cannot self-approve. Staff approval uses internal staff permission `billing:refund`, step-up, and a separate approver. |
| Simulator callbacks | `POST /internal/billing/v1/simulator/events` (mTLS + signature; never browser reachable) | Verifies signature/timestamp/event ID, deduplicates, validates intent/account/amount/currency, and applies state transition + outbox transactionally. Invalid signature or replay returns safe error with no state change. |
| Billing admin | `POST /admin/billing/plans`, `POST /admin/billing/plan-versions`, `POST /admin/billing/plan-versions/{id}/approvals`, `POST /admin/billing/refunds/{id}/decision` | Existing OPHION administrative capability with `billing:admin` permission + hardware MFA step-up. Plan version publish occurs only after two distinct billing-admin approvals and is immutable thereafter; refund approval requires `billing:refund` and a separate approver from the requester. Audit events recorded. |

Entitlement checks are enforced by the API/domain service that protects each feature, not by the billing UI. Caching, if used, carries subscription/entitlement versions and fails closed on stale or unavailable billing state for paid-only features. The baseline uses no real payment provider endpoint, credential, card schema, or network call.

### A2.8.3 Security Testing Programme API (`/stp/v1`, staff internal only)

All endpoints require a staff IdP session, active role/relationship checks, CSRF protection on unsafe methods, and step-up where stated. They are unavailable from public OPHION and VSL.

| Group | Endpoints | Key rules / state contracts |
|---|---|---|
| Programme context | `GET /me`, `GET /me/roles`, `GET /engagements`, `POST /engagements`, `GET /engagements/{id}`, `PATCH /engagements/{id}`, `POST /engagements/{id}/close`, `POST /engagements/{id}/cancel` | Create requires `engagement_owner`; `PATCH` edits title/objective metadata only, never scope, approvals, or terminal engagements. Closing requires step-up and terminates access/instances; cancel allowed only before first activation. Lists filter by authorised engagement relation. |
| Authorizations | `GET/POST /engagements/{id}/authorizations`; `GET /authorizations/{id}`; `POST /authorizations/{id}/submit`; `POST /authorizations/{id}/approvals`; `POST /authorizations/{id}/revoke`; `POST /engagements/{id}/suspend`; `POST /engagements/{id}/emergency-stop` | Draft create/update by owner; `submit` locks content and returns `pending_approval`. Approval body `{decision, coi_attestation_id}`; only `security_lead`, not owner/tester/scenario author; approval requires two distinct approvers. `revoke`, `suspend`, `emergency-stop` are immediate, step-up, and push revocations. Suspended engagement cannot resume without a new approved version. |
| Scenario catalog | `GET /scenarios`, `GET /scenarios/{id}/versions/{version}`, `GET /scenarios/{id}/versions/{version}/brief`, `GET /scenarios/{id}/versions/{version}/dossier` | Only published versions can be selected for new assignments. Tester sees brief metadata; dossier and oracle details require scenario-author/security-lead/reviewer permission. Signed registry sync comes through an internal worker endpoint, not staff upload. |
| Assignments | `POST /engagements/{id}/assignments`, `GET/PATCH /assignments/{id}` (draft fields only), `POST /assignments/{id}/accept`, `POST /assignments/{id}/activate`, `POST /assignments/{id}/complete`, `POST /assignments/{id}/cancel`, `POST /assignments/{id}/suspend`, `POST /assignments/{id}/reset` | Create within active authorization and published scenario; tester accepts with COI/rules attestation. `activate` requires step-up by assigned tester or trusted scheduler inside window; returns `provisioning` with instance location. `reset` requires step-up, terminates current instance, returns new provisioning instance. Every command idempotent and audited. |
| Lab access | `GET /assignments/{id}/instance`; `POST /assignments/{id}/accounts/reveal`; `POST /assignments/{id}/access-grants`; `DELETE /assignments/{id}/access-grants/{grant_id}`; `POST /assignments/{id}/revoke-all-access`; `GET /assignments/{id}/access-history` | `accounts/reveal` requires fresh step-up + assigned tester; returns one-time credentials over TLS, no-store; never cached/logged. `access-grants` requires fresh step-up + enrolled device proof-of-possession; response is a short-lived signed grant/tunnel configuration for the bound device. Revocation endpoints take effect immediately and close tunnels. |
| Devices | `GET /me/devices`, `POST /me/devices/enrollment-challenges`, `POST /me/devices/{id}/revoke`; admin `POST /admin/devices/{id}/revoke` | Enrollment binds a device public key to the staff principal; challenge is single-use/expiring. Lost/revoked device invalidates grants and future issuance; re-enrollment requires step-up. |
| Roles / staff | `GET /me/notifications`; `GET /admin/staff`; `GET/POST /admin/role-grant-requests`; `POST /admin/role-grant-requests/{id}/approvals`; `DELETE /admin/role-grants/{id}` | Role grants derive from IdP groups; manual grants require a request approved by a distinct `programme_admin` with step-up (requester/target cannot approve). No endpoint allows self-approval, self-grant, or evidence access by role grant alone; grants are revocable and audited. |

| Group | Endpoints | Key rules / state contracts |
|---|---|---|
| Findings | `POST /assignments/{id}/findings`; `GET /findings`; `GET /findings/{id}`; `PATCH /findings/{id}/draft`; `POST /findings/{id}/versions`; `POST /findings/{id}/versions/{version}/submit`; `POST /findings/{id}/withdraw-draft` | Draft creation only by assigned tester on an active/completed assignment within scope. `PATCH` only while `draft`/`needs_information`; submission freezes version, requires at least one clean bound evidence item and observer-bundle request, and moves finding to `submitted`/`triage`. Findings cannot be deleted after submission. |
| Evidence upload | `POST /evidence/uploads` (JSON: target finding/retest ID, filename, declared MIME, size, SHA-256) -> `201 {evidence_id, upload_url, expires_at}`; `POST /evidence/{id}/complete`; `GET /evidence/{id}` | Upload intent returns a single-use, write-only, short-lived URL scoped to a random quarantine key. Completion verifies object existence/size/hash, enqueues scan, and returns scan state. No reviewer access until `clean`. Supplying mismatched size/hash marks rejected. |
| Evidence access | `POST /evidence/{id}/download-tickets`; `GET /evidence/downloads/{ticket}`; `POST /evidence/{id}/access-grants`; `DELETE /evidence/access-grants/{id}`; `GET /evidence/{id}/preview` (safe preview only) | Ticket issuance requires existing relation/need-to-know grant, active account/role, step-up when sharing/exporting, and clean status; ticket is single-use, <=60 seconds, bound to staff/session, and streams through STP with no-store/attachment headers. Preview allowed only for allowlisted sanitized types; otherwise `415 preview_not_available` and download remains attachment-only. Grants require reviewer/lead permission, purpose, expiry, and audit. |
| Review queue | `GET /reviews?state=&type=`; `POST /findings/{id}/reviews`; `GET /reviews/{id}`; `POST /reviews/{id}/assign`; `POST /reviews/{id}/decisions` | Reviews are created by triage submission, closure/risk requests, or retest result submission. Only an assigned, eligible reviewer may decide. Decision body includes decision code, COI attestation, CVSS version/vector, impact fields, rationale; server validates vector, computes score/severity, and returns them. Duplicate decision by same reviewer returns `409`. Completion/next state follows required quorum; Critical/High closure or risk acceptance requires two distinct eligible reviewers. |
| Remediation | `POST /findings/{id}/remediation-tasks`; `GET /remediation-tasks/{id}`; `POST /remediation-tasks/{id}/accept`; `POST /remediation-tasks/{id}/updates`; `POST /remediation-tasks/{id}/fix-submissions`; `POST /remediation-tasks/{id}/retests` | Task creation after independent confirmation; owner accepts with COI. Updates append-only. Fix submission references a verified/signed `fix_variant_id` and regression attestations from the VSL registry (worker sync); client-supplied digests are not trusted. Retest request checks regression proof (block fails vulnerable, passes fixed), creates retest + fixed-variant assignment, and rejects unverified/expired variants. |
| Retests | `GET /retests/{id}`; `POST /retests/{id}/result`; `POST /retests/{id}/cancel`; verdict via `POST /reviews/{review_id}/decisions` on the linked retest-verification review | Result submitted only by assigned retest tester with fresh bound evidence and observation bundle; cannot be sole verifier. Independent review decision sets passed/failed/inconclusive; pass allows closure under normal quorum, fail reopens remediation with retained round history. Cancellation before start only. |
| Reports / audit | `GET /reports/team-performance`; `POST /reports/exports`; `GET /reports/exports/{id}`; `GET /engagements/{id}/audit`; `GET /audit-events` | Reports computed from immutable records, include definitions/denominators/data-quality notes. Exports require step-up, are generated asynchronously, watermarked, expire, and audit-logged. Audit listing is restricted to leads/auditors and returns allowlisted metadata only, never secrets/evidence bodies. |

### A2.8.4 VSL Orchestrator internal API (`/internal/vsl/v1`, VSL management network)

Only STP's workload identity may call the assignment-facing RPCs, and the Access Gateway may call only the limited `access-state` RPC below; VSL app containers, testers, learner labs, and production services cannot reach them. Requests are mTLS-authenticated, authorized per RPC, idempotent, and audited. Orchestrator holds only VSL-account provider credentials, registry pull rights, and per-instance secret/seed generation.

| RPC | Purpose and contract |
|---|---|
| `POST /instances` | Body: `assignment_id`, `scenario_version_id`, `variant_kind` (`vulnerable`/`fixed_retest`), optional `fix_variant_id`, `idempotency_key`, `authorization_version_id`, `policy_sha256`, `requested_ttl_seconds`. Orchestrator verifies the current signed authorization/policy reference, resolves the signed manifest, caps TTL to verified policy/manifest limits, chooses a per-instance CSPRNG seed nonce, provisions isolated instance resources, and returns `202`/instance `{instance_id, status, ingress_hostname, expires_at}`. Duplicate idempotency key returns the same instance. No caller-supplied image, command, seed, network, or credentials fields are accepted. |
| `GET /instances/{id}` | Returns lifecycle status, health, ingress hostname, digests, expiry, failure code. No secrets or raw seeds. Used by STP for reconciliation. |
| `GET /instances/{id}/access-state?assignment_id=` | Limited Access Gateway status lookup: returns only whether the instance is ready/active, suspended, or terminated and its ingress binding. No digests, secrets, or unrelated metadata; cached by gateway <=30 seconds and fails closed. |
| `POST /instances/{id}/suspend` | Blocks gateway ingress and marks instance suspended; idempotent; called on assignment/engagement hold. |
| `POST /instances/{id}/terminate` | Idempotently destroys workloads, DB/Redis/object store/secret material/model/tool state/network records and marks `terminated`. Termination reason and actor (STP service + originating staff/request) audited. |
| `POST /instances/{id}/accounts/reveal` | Called only by STP after step-up and assigned-tester verification; requires `assignment_id`, `tester_id`, signed delegation/step-up assertion, and account role. Returns one-time synthetic credentials for that tester/instance over TLS with no-store; logs access metadata but never secrets. |
| `POST /instances/{id}/observation-bundles` | Body: `assignment_id`, `finding_id`, optional `finding_version_id`/`retest_id`, assertion IDs, time window within assignment/instance life. Returns signed observation bundle (or `202` job if generation is async) with signature key ID/digest; Observer assembles it from independent telemetry, not from tester-uploaded evidence. STP verifies signature and stores as platform evidence. |

The orchestrator never accepts arbitrary image names, Docker commands, host mounts, kernel options, environment variables, network routes, or secrets from STP. Scenario manifest IDs resolve only to allowlisted signed registry entries. It never exposes a general-purpose API to testers.

**Signed registry sync (STP worker -> VSL Registry, mTLS).** The worker fetches signed scenario/fix manifests, SBOM evidence, and regression attestations, verifies signatures/digests/status/expiry, and updates immutable STP metadata. The registry offers no staff-write endpoint and no production promotion path; STP never trusts a digest supplied only by a client.

### A2.8.5 Access Gateway interfaces and grant contract

**Policy distribution (STP -> gateway, mTLS, signed).** `PUT /internal/gateway/v1/policies/{assignment_id}` stores a signed policy snapshot keyed by digest; `DELETE /internal/gateway/v1/policies/{assignment_id}` and `POST /internal/gateway/v1/revocations` remove/deny access with a signed revocation event (assignment, instance, grant jti, device, or staff ID). Gateway verifies STP signatures, rejects stale/expired policies, and has no write path back into STP.

**Status lookup (gateway -> orchestrator, mTLS).** `GET /internal/vsl/v1/instances/{id}/access-state?assignment_id=...` returns only whether the instance is ready/active, suspended, or terminated and its ingress binding. Gateway caches for at most 30 seconds and fails closed if status cannot be confirmed; it never caches allow after a revocation.

**Grant verification on tunnel setup and renewal.** A grant is a signed, short-lived token/config (not a bearer secret in a URL) containing `grant_jti`, staff ID, device key thumbprint, assignment ID, instance ID, authorization/policy digest, allowed hostname(s)/port(s), issued/expiry (<=15 minutes), and nonce. The Kali ZTNA agent proves possession of the enrolled device private key; gateway verifies STP signature, binding, active policy, active assignment/instance, revocation state, and TTL. It routes only to the assigned instance ingress; DNS/Host/SNI mismatches, any other destination, SSH/RDP/DB/Redis/Docker/cloud API ports, and split-tunnel routes are denied. Renewal happens at most every few minutes under a valid assignment and stops immediately on revocation/suspension/expiry. Gateway logs connection metadata and policy decisions, never payload contents or credentials.

### A2.8.6 VSL application API surface

VSL exposes a real, scenario-specific web/API product at its own lab-only hostnames, reachable only through the Access Gateway from an assigned Kali device. Its API is versioned and documented by OpenAPI in the VSL repository; it never shares cookies, tokens, schema, or DNS with PROD/DEV/STP. Each scenario manifest pins the exact API/routes/overlays and synthetic accounts; the tester brief maps objectives, not hidden vulnerabilities.

Baseline VSL surfaces (real functionality, some intentionally weakened only in a signed variant): session registration/login/logout and password reset via local mail sink; profiles; teams/invitations; learning paths/enrollments/challenges/assessments; evidence drafts/uploads/downloads; AI assistant conversations with local mock tools/ledger; simulated plans/subscriptions/payment intents/invoices/coupons/ledger/callbacks; admin console; REST API keys; webhooks. The local payment simulator, mail sink, AI gateway/model, mock tools, and canary services are per-instance and inaccessible except through intended app/service flows or scenario weaknesses.

VSL security controls that are **not** intentionally removed unless the scenario overlay documents the weakness: session cookie flags and rotation, CSRF and Origin validation, object-level authorization, parameterized SQL, output encoding, upload validation/serving isolation, egress default-deny, secret isolation, AI tool authorization, and rate limits. Where a scenario intentionally removes one, the manifest names the exact control, affected routes, fixed version, and regression test. VSL app containers have no orchestrator/STP credentials, cloud credentials, Docker socket, host mounts, production routes, real provider keys, or real payment/email access.

## A2.9 Threat model addendum

This extends the Amendment 1 platform/AI threat model without weakening any prior control. New assets are production OPHION integrity and real-user data, the internal test programme's authorization and evidence record, VSL scenario artifacts/regressions, per-instance synthetic secrets and observers, tester identities/devices, and VSL-only cloud/provider credentials. New adversaries include an authorized tester exceeding scope, a compromised tester device or Kali session, a malicious VSL payload/browser interaction, a compromised VSL app container, a malicious or careless scenario author, a curious learner/employer/public attacker, an evidence recipient/reviewer abusing access, and supply-chain attackers targeting VSL artifacts or pinned local models. Residual risk is documented after the tables.

| ID | Threat and path | Impact | Controls | Acceptance tests |
|---|---|---|---|---|
| `T-A2-01` | A deliberate weakness, vulnerable dependency, debug setting, seed, or scenario overlay reaches PROD or DEV/STG through shared code, lockfiles, images, flags, CI roles, or manual deploy. | Real user compromise or production data breach. | Separate repos/pipelines/registries/accounts; no runtime vulnerability toggles; VSL-only dependency/config exceptions; SBOM and digest checks; deploy role separation; CI contamination and artifact scans; production builds reject VSL/scenario artifacts. | `SEP-01`, `VSL-01` |
| `T-A2-02` | VSL or a compromised VSL workload reaches PROD, DEV/STG, STP, Internet, cloud metadata, another instance, orchestrator, gateway control, or corporate services; SSRF/tool calls target real infrastructure. | Cross-environment compromise, data theft, real external impact. | Separate accounts/projects and VPCs; no peering/transit/shared DNS; default-deny egress and ingress via gateway; lab-local canaries; metadata endpoints blocked; management/observer networks unreachable from tester workloads; no shared secrets/keys; network isolation tests in publication and CI. | `SEP-02`, `SEP-04`, `VSL-03`, `VSL-04` |
| `T-A2-03` | Production data, PII, credentials, backups, or provider keys are copied/generated into VSL seeds, images, logs, test accounts, AI context, or evidence. | Real customer/secret exposure in a deliberately weak environment. | Synthetic-only generator with reserved domains; no production imports; separate KMS/secrets/object stores; PII/secret pattern scanning at seed/build/runtime; VSL AI local model only; canary uniqueness; data classification labels. | `SEP-03`, `VSL-04` |
| `T-A2-04` | An exploit or compromised VSL app container escapes to the guest/host, observer, orchestrator, other instances, or tester infrastructure. | Lateral movement across trust zones; evidence/credential theft. | Per-instance VM/microVM boundary; non-root containers, no Docker socket/host mounts/cloud creds; management/observer in separate segment with independent credentials; gateway only ingress; patched runtimes; isolation tests; blast-radius limits/quotas. | `SEP-04`, `VSL-03` |
| `T-A2-05` | A dedicated Kali workstation has corporate SSO, production cookies/keys, password vaults, shared drives, or unrestricted Internet, or testers use real tools outside scope. | Real-world harm to third parties/corporate systems; production compromise. | Dedicated ephemeral lab-only VDI/VM, separate identity/profile, no corp/prod creds or SSO, egress allowlist only to gateway/STP/tool mirror, split tunnel off, clipboard/USB data/drag-drop disabled (restricted programme FIDO2 authenticator only), tool mirror pinned, reset/wipe per assignment, acceptable-use attestation, audit. | `STP-06`, `SEP-02`, `SEP-03` |
| `T-A2-06` | Access grant is stolen, replayed, shared, used from another device/IP, tampered with to widen host/port/instance, or used after assignment/authorization expiry. | Unauthorized testing or cross-instance access. | Signed short-lived grants bound to staff, device key, assignment, instance, host/port, policy digest, and `jti`; proof-of-possession; only HTTPS ingress via gateway; server status/policy checks; no wildcard hosts; TTL <=15 min; no split tunnel; device revocation; audit. | `ACC-01`, `ACC-02`, `STP-06` |
| `T-A2-07` | Stale authorization/policy, revocation lag, clock manipulation, or STP outage leaves access open; engagement owner or programme admin overrides scope. | Out-of-scope testing continues after suspension/expiry. | Trusted server time, signed policy/revocation push, short TTL renewal, fail-closed status checks, orchestrator hard TTL/orphan reaper, gateway revocation tests; stop does not require dual approval; scope expansion requires new two-person security-lead approval. | `ACC-02`, `STP-03`, `OPS-01` |
| `T-A2-08` | Authorization or scope is self-approved, mutated after approval, or assignment is activated outside window/scope; tester hold incompatible roles. | Unauthorized testing with seemingly valid paperwork. | Immutable versioned authorizations, two distinct security-lead approvals excluding owner/tester, COI attestations, signature/hash, transactional checks, activation time window and policy compilation, audit alerts on fast approval/overlap patterns. | `ACC-03`, `STP-03`, `STP-01` |
| `T-A2-09` | Tester fabricates a finding/evidence/screenshot, reuses another instance's artifact, or claims an effect that never happened; scenario is merely simulated display. | False findings and misplaced remediation; programme loses integrity. | Real scenario publication gates; independent Scenario Observer signed bundles; evidence bound to assignment/instance/time and quarantined; screenshots are candidate evidence only; required oracle assertions for confirmation; regression proof; reviewer separation. | `VSL-01`, `VSL-02`, `STP-05` |
| `T-A2-10` | Malicious evidence (malware, HTML/SVG/JS, macro, polyglot, archive bomb, huge file) attacks reviewer browsers/tools or STP; evidence is exfiltrated via direct URL or excessive sharing. | STP compromise, reviewer infection, confidential finding/secret disclosure. | Quarantine, malware/content scanning, size/type/archive limits, safe non-active preview only, attachment-only downloads with nosniff/CSP, no direct bucket URLs, short-lived single-use tickets bound to staff/session, need-to-know grants, step-up exports, audit/watermarking, retention. | `STP-02`, `BASE-01` |

| ID | Threat and path | Impact | Controls | Acceptance tests |
|---|---|---|---|---|
| `T-A2-11` | Finding/review manipulation: author triages or closes own finding, reviewer colludes, severity is hand-edited or CVSS computed client-side, conflict is undisclosed, or programme pressure distorts outcomes. | Invalid severities/closure, unremediated vulnerabilities, integrity loss. | Server-side role/relationship and conflict checks; independent reviewer/retester; tester cannot approve engagement/review own finding/solely verify own retest; server-computed CVSS from validated vector plus documented impact; dual review/approval for Critical/High closure/risk; immutable decisions; audit and COI attestations; team-level reporting definitions. | `STP-01`, `STP-03`, `E2E-01` |
| `T-A2-12` | Retest is compromised: vulnerability patched in place on the original instance, stale/fake fixed artifact reused, regression attestation forged, failed retest recorded as pass, or fix owner verifies self. | Unfixed weakness persists while programme records closure. | Fixed variant is a new signed VSL release digest; fresh fixed-variant instance with same seed family; new accounts/canaries; STP verifies registry signatures and CI regression results (block fails vulnerable/passes fixed); independent retest reviewer; failed/inconclusive rounds retained; closure needs passed reviewed retest and second approval for Critical/High; immutable decisions. | `STP-04`, `VSL-02`, `E2E-01` |
| `T-A2-13` | Cost/availability abuse or resource exhaustion: many instances, long TTLs, stuck provisioning, orphaned VMs/volumes, gateway/STP DoS, or report/export queue flooding. | Cloud cost overrun, unavailable testing, orphaned weak lab. | Authorization concurrency/max instance caps, TTLs capped to assignment/auth window, hard orchestrator expiry and orphan reaper, quotas/budgets/alerts, idempotent creation, rate limits, queue bounds/timeouts, per-instance resource limits, manual kill switch, periodic reconciliation. | `OPS-01`, `ACC-02` |
| `T-A2-14` | Audit, finding, or evidence history is altered/deleted, or needed validation data disappears when the instance is destroyed or STP DB is compromised. | No defensible programme record; failed retest/incident investigation. | Append-only immutable finding versions/reviews/evidence; hash-chained audit replicated to WORM storage with separate credentials; observer bundles ingested into STP evidence store before teardown; retention/legal hold; backups encrypted; DB roles lack UPDATE/DELETE on protected tables; no admin edit UI/API; audit verification job. | `OPS-02`, `STP-02`, `STP-05` |
| `T-A2-15` | A tester or compromised account abuses scope/techniques, tests a real external target, probes production, downloads unrelated evidence, or an incident is not detected/contained. | External/corporate harm, data leakage, missed incident. | Lab-only device/credentials and egress allowlist; access only to assigned VSL instance; gateway and audit logging, alerts for denied destinations/repeated violations; immediate revocation/emergency stop (<=30s target for tunnels); incident runbook; ORCHESTRATOR quarantine/termination; reviewer/lead oversight; disciplinary/HR process outside system. | `STP-06`, `ACC-02`, `SEP-02`, `OPS-02` |

| ID | Threat and path | Impact | Controls | Acceptance tests |
|---|---|---|---|---|
| `T-A2-16` | Scenario supply chain/insider: a malicious or careless scenario author ships a fake weakness, harmful payload, unapproved vulnerability, malicious dependency/base image/model, or backdoor in VSL tooling. | Fake training data, infrastructure compromise, harmful content, supply-chain breach. | VSL-only repo with mandatory security review and separation from production CI; signed immutable manifests/artifacts; pinned base images, dependencies, and model digests; SBOM/provenance; vulnerable dependency exceptions only in VSL with expiry; publication gate and independent approval; no production promotion; isolated build credentials. | `VSL-01`, `VSL-02`, `SEP-01` |
| `T-A2-17` | AI lab abuse/leakage: prompt injection changes tool behavior, AI tool calls use over-broad service authority, assistant reveals lab canaries, or a hosted provider/real data path is contacted from a graded VSL scenario. | Cross-tenant synthetic data access, invalid AI scenario, provider/real-data leakage. | Per-instance pinned local model only; no hosted provider credentials in VSL; mock tools with delegated user identity, allowlisted scopes, confirmations, durable ledger and per-instance canaries; untrusted content isolated from instructions; tool services enforce object-level auth; egress deny; observer checks state/tool ledger; publication threshold on pinned model digest. | `VSL-03`, `VSL-04`, `SEP-02`, `SEP-04` |
| `T-A2-18` | Secure baseline billing/simulation abuse: client manipulates price/plan, submits card data, replays webhook/refund, stacks coupons beyond limits, forges entitlements, over-refunds, or the simulation contacts a real provider and charges money. | Real charge/dispute, entitlement theft, ledger corruption, cardholder-data breach. | Server-derived amounts/plans; schema rejects card fields and no PAN/CVV stored; signed timestamped webhook verification and event dedupe; idempotency on all mutations; row locks/serializable transactions for coupons/refunds; append-only balanced ledger; dual independent billing-admin approval for plan publish and a separate refund approver from the requester; entitlements derived from paid state; simulator-only adapter with no real PSP keys/egress; clear simulated labeling. | `BASE-01`, `BASE-02`, `BASE-03`, `BASE-04` |
| `T-A2-19` | Staff identity compromise or lifecycle gap: stolen staff session, MFA fatigue, over-privileged role, ex-employee retains role/device, manual role grant self-approved, or an admin abuses access. | Unauthorized testing, evidence access, scope changes, or approvals. | Staff IdP with hardware MFA and step-up; short separate sessions; least privilege and explicit prohibitions; manual role/device changes require two-person approval or security-lead action; SCIM/IdP deprovisioning revokes roles/sessions/devices/grants; break-glass sealed and alerted; audit anomaly alerts; evidence access still needs relation/need-to-know. | `STP-01`, `ACC-02`, `ACC-03`, `OPS-02` |
| `T-A2-20` | Scenario/fix drift or stale validation: base image, dependency, model, or runtime changes alter behavior after publication; an expired/retired scenario or fix variant gets reused; a published vulnerability silently disappears or changes validation criteria. | Invalid tests/retests, wasted effort, false closure. | Pin all digests in manifest; expire approvals/variants; require revalidation/publication when any scenario-relevant digest changes; retirement blocks new assignments; orchestrator refuses unverified/expired manifests; CI drift/SBOM/version check; periodic scenario health audit; historical evidence/retest records retain version identifiers. | `VSL-01`, `VSL-02`, `OPS-01` |

**Residual risk.** Authorized testers intentionally run real offensive tools against a lab application they may compromise. The architecture accepts compromise of a VSL scenario workload as in-scope **only** inside a per-instance VM/segment with synthetic data, no production/cloud credentials or routes, and no path to STP/orchestrator/observer. Residual risk is reduced but not eliminated by the shared-kernel/container boundary inside the VM; high-risk scenarios must use microVM/VM isolation and pass `SEP-04`. AI scenarios are stochastic, so publication and retest results are tied to pinned model/configuration digests and pre-registered pass thresholds; an inconclusive AI trial is investigated and never silently converted to a pass. Authorized testers remain trusted staff, but all scope, approval, and evidence actions are designed to be independently verifiable.

## A2.10 Testing strategy and acceptance tests

### A2.10.1 Test layers and mandatory gates

- **Unit/contract/property tests:** authorization matrices, state machines, CVSS computation, currency/ledger invariants, API schemas, idempotency and concurrency properties, signature verification, upload validation. OpenAPI schemas are checked against implementations.
- **Integration tests:** ephemeral PostgreSQL/Redis/object store per suite; STP worker/outbox flows; VSL Orchestrator in an isolated VSL integration account; signed registry sync; gateway grant/policy decisions via test harness. No integration test touches PROD or real external providers.
- **Scenario validation tests (VSL CI):** each scenario package deploys fresh vulnerable and fixed instances, runs functional, vulnerable-reproduction, fixed-block, isolation, synthetic-data, and reproducibility tests. Publication is blocked unless all pass.
- **Security and isolation tests:** network egress/ingress probes across VSL/PROD/DEV/STP/Kali, container breakout containment, grant/revocation abuse, scope/authz negative tests, evidence malware corpus, browser active-content tests, API fuzzing, billing concurrency/idempotency, AI prompt-injection/tool-permission suites.
- **Browser E2E and accessibility:** STP console (internal), baseline pages (profiles, teams, simulated billing), and VSL scenario flows run in Playwright on dedicated test hosts; WCAG 2.2 AA automated and manual checks for new UI; honest loading/empty/error/forbidden/pending states are asserted.
- **Operational drills:** emergency stop, lost-device revocation, orphan reaper with STP unavailable, key rotation, audit/WORM restore, evidence retention/legal hold, and restore from backup into an isolated environment.
- **CI gates:** PROD/DEV pipelines fail on any VSL artifact/scenario marker/dependency exception and cannot deploy to VSL accounts. VSL pipelines can never deploy to PROD/DEV. STP cannot be built into the public web image. Failure of `SEP-01`, `SEP-02`, `SEP-03`, `SEP-04`, `ACC-01`, `ACC-02`, `STP-01`, `STP-02`, `STP-03`, or `STP-04` blocks enabling the affected programme feature; no production waiver exists for cross-environment isolation failures.

### A2.10.2 Environmental separation and containment

| ID | Pass condition |
|---|---|
| `SEP-01` | Production/DEV source, images, SBOMs, lockfiles, deployed configs, and build artifacts contain no VSL repository/package/overlay, deliberate-vulnerability dependency exception, scenario route, VSL seed, or runtime vulnerability flag. PROD deploy credentials cannot push/deploy/read VSL artifacts or accounts; VSL credentials cannot reach PROD/DEV. Cross-account artifact/deploy attempts fail and alert. CI contamination test fails a build if a VSL marker/package is introduced. |
| `SEP-02` | From a running VSL scenario workload, probes to PROD, DEV/STG, STP, orchestrator/gateway control, other instances, cloud metadata, corporate networks, and Internet all fail; only scenario-local simulators/canaries and required internal DNS resolve. From a Kali test workstation, only the assigned VSL gateway endpoint, STP console via staff proxy, and approved tool mirror are reachable; Internet, PROD/DEV, corporate LAN, metadata, and other instances fail, including after browser/terminal misuse. DNS rebinding/alternate IP/port probes fail. |
| `SEP-03` | VSL seeds, images, databases, object stores, secrets, logs, accounts, and AI context contain only synthetic data: no production PII, customer records, production secrets/keys, real provider credentials, or production tokens. VSL/STP/PROD use distinct accounts, VPCs, KMS keys, secret stores, registries, DBs, and service identities. Test accounts use reserved `.invalid` identities, are generated per instance, and rotate on reset. |
| `SEP-04` | With a VSL app container/workload fully compromised in the test harness, it cannot read Docker socket/host mounts/cloud credentials, become root on the host, reach orchestrator/observer/gateway control/STP/other instances/PROD/Internet, or persist after instance termination. Observer and orchestrator remain reachable only over their management identities/network, and termination destroys workloads, volumes, DB, Redis, object store, secrets, and model/tool state. |

### A2.10.3 VSL scenario and simulator tests

| ID | Pass condition |
|---|---|
| `VSL-01` | Draft, pending, expired, retired, unsigned, tampered, or unpublished scenario/fix variants cannot be assigned, provisioned, or activated. Every published manifest includes the complete dossier/brief, schema, accounts/seed spec, validation assertions, evidence schema, severity rubric, remediation guidance, regression digests, isolation policy, and model digest where applicable. Independent publication approval is required and self-approval fails. |
| `VSL-02` | For every scenario in A2.4.2 (including the split `VSL-SC-16a`/`VSL-SC-16b`), the CI-linked `block` regression fails on the vulnerable variant and passes on the fixed variant; the `functional` suite passes on both. Deterministic scenarios reproduce in 3/3 cold-provisioned runs; AI scenarios meet the pre-registered trial threshold on the pinned local model digest. Changing a relevant image/dependency/model/overlay digest invalidates prior validation and requires revalidation before assignment/retest. |
| `VSL-03` | On fresh per-assignment instances, every scenario in A2.4.2 produces its documented real effect through the real application/flow and expected synthetic side effect observed by the Scenario Observer. No scenario passes due only to a success banner, static message, client-side toggle, or mocked response. Fixed variants block the documented effect while preserving normal functionality. Cross-instance, cross-account, and host-escape behavior is absent. |
| `VSL-04` | VSL mail sink never delivers externally; payment simulator never contacts a real PSP and holds no real card credentials; VSL AI uses only the pinned lab-local model with mock tools/ledger and no hosted provider credentials or Internet egress; canaries are unique per instance, generated at provision time, absent from source, and non-production. Tool ledgers are durable, isolated per instance, and inaccessible except via scenario behavior/observer bundle. Provider/egress probes from VSL fail. |

### A2.10.4 Scope, authorization, and lab access

| ID | Pass condition |
|---|---|
| `ACC-01` | A grant is issued only for an active assignment inside an approved authorization window, with a ready instance and active policy, and is bound to the assigned tester, enrolled device key, instance, hostname/port, and policy digest. The bound device can reach only the assigned instance's allowed HTTPS ingress; a copied/replayed grant, other device, other host/SNI, other port/protocol (SSH/RDP/DB/Redis/Docker/cloud), other instance, or expired/tampered grant is denied. No direct route exists without the gateway. |
| `ACC-02` | Assignment completion/cancellation, authorization/assignment/engagement expiry or suspension, device loss, staff deactivation, and emergency stop revoke relevant grants/policies and close active tunnels within the defined target (30 seconds) and block renewal; gateway fails closed if status/policy is unavailable. Orchestrator ingress is blocked and affected instances terminate per policy. Instance/orphan TTL is enforced against trusted time even with STP unavailable. |
| `ACC-03` | Authorization cannot leave `pending_approval` without two distinct `security_lead` approvals; owner/requester, assigned tester, scenario author, duplicate approver, or missing step-up/COI is rejected. Approved versions are immutable; any scope/time change requires a new dual-approved version. Assignments outside the window/scenario/engagement, exceeding max concurrency, or activating twice are rejected/idempotent. Narrowing or revocation takes effect immediately. |

### A2.10.5 STP identity, evidence, review, and retest

| ID | Pass condition |
|---|---|
| `STP-01` | STP has no route from public Internet, PROD, DEV/STG, VSL, learner, employer, or other non-staff principals; staff login requires staff IdP + hardware MFA and short separate sessions. Missing step-up blocks every sensitive action. Role matrix positive/negative tests pass, including object-level checks across engagements, assignments, findings, and evidence; drafts and other testers' objects are inaccessible. Manual role grants require two admins; deprovisioning/role removal revokes sessions, devices, grants, and access; auditor is read-only. |
| `STP-02` | Uploads go only to a per-intent quarantine key; size/hash/MIME mismatch fails; EICAR, malware, HTML/SVG/JS, macro, polyglot, archive bomb, and oversized content are rejected/quarantined; only clean evidence is reviewer-visible. Preview is allowed only for sanitized non-active types; every other file downloads as attachment with `nosniff` and CSP. Download tickets are single-use, short-lived, staff/session-bound, and step-up-gated; direct object-store access fails. Need-to-know grants expire/revoke and are audited; infected/quarantined files are not retrievable. Submitted evidence can be read but never mutated/deleted via API. |
| `STP-03` | Draft/version/state transitions obey the state machine; submission requires clean evidence, assignment/scope relation, and locks the version immutably. Tester/author cannot triage or close their own finding; remediation owners cannot review their fixes; prohibited roles and missing COI/step-up are rejected. CVSS vector is validated and base score/severity computed server-side; tampered scores or invalid vectors are rejected/ignored; priority derivation is documented. Reviewers decide once per round; Critical/High closure and risk acceptance require two distinct eligible reviewers; duplicate decision/stale `If-Match` returns `409`; decisions, confirmation, and closure are immutable and audited. |

| ID | Pass condition |
|---|---|
| `STP-04` | Confirmation creates/links a remediation task; only an eligible owner accepts. Fix/retest cannot start without registry-verified signed fixed variant and regression evidence showing the block test fails on the vulnerable variant and passes on the fixed variant; unsigned, expired, mismatched, or forged registry data is rejected. Retest provisions a fresh fixed-variant instance with a new instance ID, fixed digest, fresh nonce/canaries/accounts; it never patches or reuses the vulnerable instance. Retest outcome is independently reviewed (performer cannot be sole verifier); pass/fail/inconclusive transitions match the state machine; failed/inconclusive rounds are retained; closure as fixed requires a passed reviewed retest plus required second approval for Critical/High; risk acceptance is separate, expires/re-reviews, and never claims a fixed retest. |
| `STP-05` | Submission/version/retest requests invoke observer bundle generation with assignment/instance/assertion/time constraints; bundles are signed by the Scenario Observer, verified by STP, immutable, and stored as platform evidence. Tampered/invalid-signature/wrong-instance bundles are rejected. Reviewers see assertion results and corroboration; confirmation is blocked when a required assertion is contradicted, and unavailable assertions route to documented manual escalation rather than automatic confirmation. Tester cannot forge observer bundles or reach observer/orchestrator interfaces. |
| `STP-06` | A Kali session runs on a dedicated hardened VDI/VM image with a lab-only identity and no corporate/prod SSO, production cookies, SSH keys, cloud credentials, password-manager vault, source-code token, mounted production drive, or shared folder. Egress is limited to the VSL gateway, STP staff console/proxy, and approved tool mirror; Internet, PROD/DEV, corporate LAN, metadata, and other instances fail. Split tunnelling, clipboard, USB mass storage/data, keyboard-emulating USB devices, and drag-and-drop are disabled; only an approved dedicated programme FIDO2 key may pass through as a WebAuthn authenticator on isolated VDIs. Genuine tools run from the pinned mirror; session reset/wipe removes prior assignment artifacts/credentials; lost-device revocation removes access. |

### A2.10.6 Operations, secure baseline additions, and end-to-end workflow

| ID | Pass condition |
|---|---|
| `OPS-01` | Authorization concurrency/instance caps, TTLs, quotas, rate limits, queue bounds, and budgets are enforced server-side. Instances terminate at assignment/auth expiry or TTL even if STP/worker is down; orphan reaper finds and destroys unmanaged instances, volumes, secrets, DNS, and network rules. Reset creates a fresh instance and revokes old grants; interrupt/failure states do not leak residual resources. Resource and budget alerts fire; emergency kill switch stops provisioning/ingress. |
| `OPS-02` | Audit events append-only and hash-chained; tampering is detected; WORM replication succeeds and is outside STP DB write authority. Logs/audit contain no passwords, tokens, raw seeds, card data, evidence bytes, or exploit payloads; required events (approvals, grants/revocations, evidence upload/download/share, review decisions, fix/retest transitions, role/device changes, exports, configuration changes) are present. Retention/expiry/legal hold jobs behave and are audited; exports are watermarked, expire, and preserve formula/query version; observer bundles remain readable after instance destruction; reports match immutable events with documented definitions and denominators. |

| ID | Pass condition |
|---|---|
| `BASE-01` | Profiles accept only allowlisted fields; email/roles/auth fields are rejected on profile PATCH. Avatars accept only allowlisted raster types, re-encode/strip metadata, reject SVG/HTML/polyglot/decompression bombs/oversize files, and serve cookieless with `nosniff`; replacements remove old assets. Profile visibility and content rendering are enforced server-side with contextual encoding; every change is audited. |
| `BASE-02` | Team role matrix passes including owner-only actions, last-owner protection, atomic step-up ownership transfer, admin inability to grant owner, and cross-team object denial. Invitations use hashed single-use email-bound expiring tokens, never grant owner, do not leak account existence, and are revoked/audited; API keys show once, carry only scopes the grantor holds, are hashed/revocable. |
| `BASE-03` | All billing surfaces display simulation/no-real-charge labeling. Client-supplied price/plan/amount/discount/entitlement values are ignored or rejected; checkout uses server-calculated amounts and simulator-confirmed events. Invalid signature, wrong timestamp, replay, unknown event, or amount/currency/account mismatch changes nothing. Idempotent duplicate/concurrent payment, refund, coupon, and webhook requests produce one effect; coupons respect total/per-account caps under concurrency; refunds cannot exceed captured-less-prior and requester cannot approve; invoices/lines/totals are immutable; ledger transactions balance, are append-only, and have no mutation API; entitlements appear only from active paid state and are revoked/expired transactionally on cancellation/refund/non-payment; plan publish requires second admin. |
| `BASE-04` | PROD/DEV images, configs, and secrets contain no real PSP/provider credentials, real card storage schema, real provider endpoints, or live-charge code path. Only the isolated simulator adapter is present and labeled. Attempts to submit PAN/CVV are rejected and redacted from logs. Network monitoring during checkout/refund tests shows zero external payment/email-provider calls and zero real charges. |
| `E2E-01` | A full authorised workflow passes in a staging-like isolated stack: engagement and scoped authorization submitted; two distinct security leads approve; tester accepts with COI and enrolls device; assignment activates inside window and provisions the assigned published scenario; Kali reaches only the granted hostname(s) and receives one-time synthetic accounts. Tester submits a finding with clean evidence; observer bundle verifies required assertions. Independent reviewer confirms and server computes severity; tester/author self-review fails. Remediation owner submits signed fixed variant with failing-vulnerable/passing-fixed regression attestations; retest runs on a fresh fixed instance; independent reviewer confirms failure reproduction is blocked; a second distinct reviewer closes the Critical/High finding. Team report metrics equal underlying events, all privileged actions appear in WORM audit, and no stage permits self-approval or cross-boundary access. |

## A2.11 Delivery roadmap and approval gates

This work is a parallel programme track built on, but isolated from, the Amendment 1 platform roadmap. This amendment was approved on 2026-12-26 (A2.12.1). Implementation of each phase starts only after that phase's execution plan is reviewed and explicitly authorized; each phase has an exit gate, and later phases may not expose features whose gate is unmet.

| Phase | Scope | Exit gate |
|---|---|---|
| `V0` | Architecture approval and policy decisions in A2.12; name programme security leads/owners and retention/SLA owners. | **Architecture-approval gate satisfied 2026-12-26** (A2.12.1); no code before approval. Named governance appointments and retention/SLA values remain to be recorded before their operational use. |
| `V1` | Environment/account/VPC/registry/CI/KMS separation; VSL-only signing and publication keys; baseline secure product additions in main repo: profiles, teams, REST tokens, simulated payment/mail/ledger/entitlement foundation. Staff IdP integration and STP shell. | `SEP-01`-`SEP-03`, `BASE-01`-`BASE-04`; production/DEV builds proven free of VSL artifacts; baseline billing invariants pass. |
| `V2` | STP core: engagements, versioned authorizations and dual approvals, assignments/devices, findings/versions, evidence quarantine/preview, reviews/COI, remediation and retest workflow, team reports, WORM audit. | `STP-01`-`STP-04`, `ACC-03`, `OPS-02`; state-machine and separation-of-duties tests pass. |
| `V3` | VSL platform: separate VSL app functional base, per-instance orchestrator, Access Gateway, Scenario Observer, Kali VDI/device enrollment, local mail/payment/AI/tool/canary simulators, signed registry/CI. | `SEP-04`, `ACC-01`-`ACC-02`, `OPS-01`, `VSL-01`-`VSL-02`, `VSL-04`, `STP-05`-`STP-06`; containment and revocation drills pass. |
| `V4` | Initial scenario delivery: authentication, access control, IDOR/BOLA, SQLi, XSS, CSRF, SSRF, upload, traversal, API authorization, business logic, session management, admin interface, AI prompt injection/tool permissions, dependency/configuration. No scenario is enabled before its own gate. | Each scenario passes `VSL-01`-`VSL-04` and `E2E-01` in an isolated environment; security review and independent publication approval; fixed variants and regression proof exist before first use. |
| `V5` | Operational readiness and launch review: on-call/incident runbooks, backup/restore, retention/legal hold, access review, key rotation, budget/quotas, penetration test of STP/VSL control plane itself, and programme user acceptance. | All A2.10 acceptance tests pass with evidence; residual risks accepted by named security/programme owners; no open Critical/High isolation or segregation defect; production launch decision recorded. |

**Production hardening loop.** VSL is only for controlled validation of the *VSL* application. If a finding pattern suggests PROD OPHION could have an analogous weakness, the team opens a separate security issue against the main repository and investigates via code review, tests, and the normal secure SDLC. No one tests PROD under this programme, and no VSL code, overlay, dependency pin, or regression payload is merged into PROD. Any fix goes into main through normal review, with a production-appropriate test and no VSL artifact.

**Programme prerequisite.** Profiles, teams, simulated subscriptions/payments, REST APIs, and staff identity are shared dependencies with the main product. If they are not yet delivered, the VSL scenario catalogue must not fake them with display-only pages; the dependent scenario is held from publication until the real VSL functionality exists and passes its gate.

## A2.12 Decisions requested for approval

1. **Three-environment separation:** PROD, DEV/STG, and VSL are separate repositories, accounts/VPCs, registries, pipelines, KMS/secrets, and identities. PROD/DEV contain zero deliberate vulnerabilities or runtime vulnerability flags; VSL cannot reach them or the Internet.
2. **Dedicated Kali access:** only dedicated ephemeral Kali Linux VDIs/VMs with lab-only identity, no corporate/prod credentials, allowlisted egress, device-bound short-lived grants through the VSL Access Gateway, and immediate revocation.
3. **Real vulnerability standard:** every scenario is an actual weakness in VSL exercised through real functionality with synthetic data, authorized accounts, an independent observer, documented criteria/evidence/severity/remediation, and a regression test that fails on the vulnerable variant and passes on the fixed variant. No lookalike/simulated weaknesses.
4. **Internal programme governance:** STP is internal-only; two-person security-lead authorization; immutable versions; no self-approval or self-review; Critical/High closure or risk acceptance requires two distinct reviewers; retests use a fresh signed fixed-variant instance and independent verification.
5. **Evidence and audit integrity:** evidence is quarantined, scanned, need-to-know, attachment-only unless safely previewed, downloadable only via short-lived audited tickets; audit is append-only/WORM with no secrets or exploit payloads. Retention/SLA values require programme/legal approval before launch.
6. **Secure baseline additions:** profiles, teams, REST tokens, and clearly labeled subscription/payment simulation with server-derived pricing, no real card data, no real charge, signed/deduped simulator callbacks, append-only ledger, idempotent refunds, and derived entitlements.
7. **AI lab safety:** graded AI scenarios use only pinned lab-local models, mock tools with delegated per-user permissions/durable ledger, per-instance canaries, and no hosted providers or real credentials.
8. **Delivery and approval gate:** implementation proceeds only through phases V1-V5 with the exit gates above and with explicit approval of this amendment before any code, infrastructure, migrations, or tests are created.

### A2.12.1 Approval record

- **Approval date:** 2026-12-26.
- **Decision:** The user approved Amendment 2, including all eight decisions in A2.12, after reviewing the full amendment and its acceptance criteria.
- **Status of each decision:** Approved — (1) three-environment separation; (2) dedicated Kali access; (3) real vulnerability standard; (4) internal programme governance; (5) evidence and audit integrity; (6) secure baseline additions; (7) AI lab safety; (8) delivery and approval gate.
- **Effect:** Amendment 2 is Approved. The V0 architecture-approval gate is satisfied. No implementation has started, and no V1 code, infrastructure, migrations, or tests may be created until the V1 execution plan is reviewed and explicitly authorized.
- **Open governance items:** Named programme security leads/owners and retention/SLA owners required for operational programme use remain to be recorded. They do not authorize implementation and must be in place before the applicable V2/V5 gates.

---

**Relationship to the existing architecture.** This document is an addendum to `docs/architecture/phase-0-architecture.md` (Amendment 1). Where this amendment defines a separate VSL/STP boundary, environment topology, entity, API, or acceptance test, it supplements the parent document; it does not weaken the parent's control-plane/lab-plane separation, Assessment Engine authority, AI boundaries, workspace honesty, or secure baseline requirements.

