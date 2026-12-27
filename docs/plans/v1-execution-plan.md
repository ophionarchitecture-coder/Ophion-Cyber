# OPHION V1 Execution Plan — Foundation, Environment Separation, and Secure Baseline

Status: Draft — Awaiting Approval. Implementation is not authorized.
- **Approval required:** Explicit approval of this plan is required before any code, infrastructure, migrations, or tests are created.
- **Architecture basis:** `docs/architecture/phase-0-architecture.md` (Amendment 1) and `docs/architecture/phase-0-amendment-2-vulnerable-security-testing.md` (Amendment 2, Approved 2026-12-26, A2.12.1).
- **Primary V1 scope:** Amendment 2 A2.11 `V1`, plus the parent Phase 1 foundation needed to host the secure baseline additions.
- **Repository state at planning time:** documentation only; no application, infrastructure, migration, or test files exist. The workspace is not yet a Git repository.

## 1. V0 closure snapshot

| V0 item | Status |
|---|---|
| Amendment 2 architecture approval | **Satisfied 2026-12-26** |
| Approval of all eight A2.12 decisions | **Recorded** in A2.12.1 |
| Parent architecture updated with approval status and reference | **Done** |
| No implementation artifacts created prematurely | **Verified**; documentation and planning files only |
| V1 execution plan produced for review | **This document** |
| Named programme security leads/owners and retention/SLA owners | **Open governance item**; must be recorded before the relevant operational V2/V5 use and is not invented by the implementation team |

V0's architecture-approval gate is complete. No Phase V1 implementation begins until this plan is explicitly approved.

## 2. V1 objective and scope

V1 proves that the programme can separate the environments and deliver the shared secure product foundation without introducing any deliberately vulnerable code. V1 must not build vulnerable scenarios or a VSL application yet.

### 2.1 In scope

| Workstream | V1 outcome |
|---|---|
| W1. Repository, toolchain, CI, and app shell | Protected main repository and bootstrap VSL repository boundary; reproducible local stack; FastAPI/Next.js/STP shell; generated API contracts; CI gates |
| W2. Environment, network, identity, and supply-chain separation | Separate PROD, DEV/STG, STP management, and VSL accounts/projects, VPCs, registries, KMS keys, secrets, CI/deploy roles, DNS/TLS zones, and logging; proof for `SEP-01`–`SEP-03` |
| W3. Identity, sessions, MFA, RBAC/ABAC, organizations, audit | Real authentication, opaque sessions, CSRF protection, MFA, step-up, policy-based authorization, organization tenancy, and append-only audit |
| W4. Profiles and avatars | Secure profile fields, visibility controls, avatar upload/scanner/re-encode/serving, and audit; proof for `BASE-01` |
| W5. Teams, invitations, and REST API tokens | Team role matrix, single active owner, safe ownership transfer, hashed single-use invitations, scoped show-once API keys, and audit; proof for `BASE-02` |
| W6. Subscription and payment simulation | Clearly labeled simulated billing, immutable plan versions, simulated checkout/callbacks, append-only balanced ledger, derived entitlements, coupon concurrency control, and idempotent refunds; proof for `BASE-03` and `BASE-04` |
| W7. Internal STP shell and staff identity separation | Separate internal-only STP app/process/DB/session boundary with staff IdP hardware-MFA login and deny-by-default routes; no V2 workflow yet |
| W8. Verification and exit review | Automated and manual evidence for V1 gates, security review, risk register, and an exit report requesting authorization for V2 |

### 2.2 Explicitly outside V1

- Deliberately vulnerable application code, VSL scenario overlays, vulnerable dependency pins, seeds, or scenario catalogues (`V4`).
- VSL application functional base, access gateway, orchestrator, Scenario Observer, Kali workstations, per-instance canaries, and local AI/payment/mail simulators for scenario instances (`V3`).
- STP engagement, authorization, assignment, evidence, review, remediation, retest, report, and WORM archival workflows (`V2`), except the STP shell and base audit/identity infrastructure described in W7.
- Real payment processing, stored cardholder data, real PSP credentials, or live charges at any point.
- Hosted AI features, Prompt Studio, assessment scoring, learner lab launches, and learner/employer/portfolio product features from later parent phases.
- Production launch. V1 provisions environment boundaries and staging-like verification, not a public production go-live.

### 2.3 Boundary with parent Phase 1

The parent Phase 1 foundation and Amendment 2 V1 overlap. This plan treats them as one implementation gate:

- parent Phase 1 supplies the app shell, identity, sessions, MFA, RBAC, organizations, audit, and CI;
- Amendment 2 V1 adds the separation controls, VSL/STP boundaries, secure product additions, and staff IdP STP shell.

No learner lab, AI, scoring, or deliberately vulnerable feature may be enabled as a shortcut in V1.

## 3. Constraints and non-negotiable principles

1. No VSL repository content, scenario metadata, vulnerability flag, lab credential, or VSL overlay may enter PROD or DEV/STG builds, images, lockfiles, databases, or configurations.
2. PROD, DEV/STG, STP management, and VSL use separate accounts/projects, VPCs, registries, KMS/secret namespaces, databases, object stores, and workload identities. No shared production data or credentials.
3. No real payment provider, card storage, or external charge path. Billing is explicitly labeled **Simulated - no real charge**.
4. STP uses the staff IdP and hardware MFA; it does not share sessions, cookies, origins, identity tables, or tokens with public OPHION or VSL.
5. Authorization is deny-by-default and enforced server-side at both route and object level. Client-supplied roles, owner IDs, prices, amounts, and entitlements are never authoritative.
6. Tests must exercise real application, database, storage, and network paths. Success banners, client-side toggles, mocked authorization decisions, and display-only endpoints do not satisfy a gate.
7. Secrets never enter the repository, build logs, audit payloads, or test fixtures. V1 uses synthetic data only outside PROD.
8. Sensitive changes require review by someone other than the author. Implementation cannot self-approve a gate or waive a failing security test.
9. No production account provisioning, external email delivery, or paid cloud resources are authorized until the decisions in Section 13 are confirmed.

## 4. Proposed repository and runtime layout

Final layout is subject to approval. No directories or code are created by this plan.

```text
ophion/                                      # main OPHION repository (protected main)
├── apps/
│   ├── web/                                 # Next.js/TS app shell, auth UI, profiles, teams, billing
│   ├── api/                                 # FastAPI modular monolith and REST API
│   └── programme/                           # internal-only STP shell (behind staff access proxy)
├── services/
│   ├── billing-simulator/                   # isolated simulated PSP adapter and signed callbacks
│   ├── security-programme/                  # STP API shell, own DB and staff IdP integration
│   └── security-programme-worker/           # outbox/jobs skeleton only in V1
├── packages/
│   ├── api-contracts/                       # generated OpenAPI/TS contracts; never hand-edited
│   ├── web-ui/                              # design tokens and shared UI primitives
│   └── policy-schemas/                      # versioned role/permission/scope definitions
├── infra/
│   ├── modules/                             # reusable account, network, KMS, registry and CI modules
│   ├── environments/
│   │   ├── prod/
│   │   ├── dev-stg/
│   │   ├── stp-mgmt/
│   │   └── vsl/
│   └── policies/                            # guardrails and policy-as-code checks
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── contract/
│   ├── e2e/
│   └── security/
└── docs/

ophion-vsl/                                  # separate repository; VSL-only access and CI
├── infra/                                   # VSL-only account/VPC/KMS/registry bootstrap
├── ci/                                      # VSL-only CI identity and publication policy
└── README.md                                # ownership, boundaries, and no-production-promotion rule
```

V1 creates `ophion-vsl` only as a protected boundary and infrastructure/CI skeleton. It must not contain VSL application code, scenario overlays, seeds, vulnerability notes, or regression exploits. A minimal non-vulnerable VSL network-probe fixture is permitted solely to test `SEP-02`; it is not OPHION application code and is destroyed after validation.

## 5. Workstreams

### W1 — Repository, toolchain, CI, and app shell

**Deliverables**

- Initialize the protected main repository and protected `ophion-vsl` boundary repository after approval. Require two-person review, CODEOWNERS for security-critical paths, signed commits where supported, and blocked force-push/deletion on main.
- Proposed defaults for review: Node.js LTS with pnpm, TypeScript strict mode, Next.js/React, Python with `uv`, FastAPI/Pydantic, Alembic migrations, PostgreSQL, Redis, and pytest. Versions are pinned in lockfiles; dependency updates require review and advisory checks.
- Local ephemeral stack for PostgreSQL, Redis, and S3-compatible object storage. Integration tests use per-run isolated databases/buckets, never shared developer or production data.
- App/API conventions from A2.8.1: `application/problem+json`, request IDs, cursor pagination, `ETag`/`If-Match`, idempotency keys, allowlisted filters/sorts, no sensitive stack traces, and OpenAPI-generated TypeScript clients.
- Structured logs with redaction, liveness/readiness endpoints, fail-fast config validation, and migration tooling. No mock metrics or fabricated dashboard data in shipped pages.
- Base CI pipeline: formatting, lint, type checks, unit tests, ephemeral-DB integration tests, migration up/down test, OpenAPI drift/contract test, browser smoke test, secret scan, dependency/SBOM generation, and container/IaC scanning where applicable. Build once and promote the same digest.

**Verification**

- Clean checkout builds/tests reproducibly.
- Local stack starts, migrates, serves real auth state, and returns honest loading/empty/error/forbidden states.
- CI fails on type, contract, migration, secret, or test failures; generated clients are reproducible.
- No VSL marker, package, credential, or scenario artifact exists in main builds (`SEP-01`).

### W2 — Environment, network, identity, and supply-chain separation

**Deliverables**

- Four isolated logical environments after provider approval:
  - `PROD` — production OPHION account/project and VPC.
  - `DEV/STG` — separate non-production account/project and VPC.
  - `STP-MGMT` — internal programme management account/project and VPC.
  - `VSL` — dedicated lab account/project and VPC, no peering/transit to any of the above.
- Separate subnets, route tables, firewalls/security groups, default-deny ingress and egress, DNS zones, TLS material, object stores, databases, Redis, KMS keys, secrets managers, registries, and log sinks. VSL has no public IP/public ingress; STP has no public route.
- CI/CD security:
  - short-lived workload identity/OIDC federation, no long-lived cloud keys in repositories or agent environments;
  - distinct deploy roles for main-repo PROD/DEV and VSL; cross-account deploy/push/pull attempts denied;
  - protected environments and manual approval for production-class changes;
  - separate signing/KMS keys for VSL scenario package publication and verification, with least-privilege signing policy and rotation plan;
  - immutable image tags/digests, SBOM/provenance attestations, and registry allowlists.
- A minimal VSL infrastructure probe image/workload built by VSL CI for isolation testing only. No OPHION application, scenario code, or production artifact is copied into VSL.
- VSL DNS/TLS uses a lab-only domain/CA not trusted by production origins. STP stays behind the staff access proxy with its own hostname and cookies.

**Verification and gate mapping**

- `SEP-01`: CI contamination negative fixtures introduce a VSL marker/package/flag into main and must fail; SBOM, image, config, and lockfile scans prove no VSL artifact in PROD/DEV outputs.
- `SEP-02` (V1 portion): from the VSL probe workload, probes to PROD, DEV/STG, STP management, other VPCs, cloud metadata, corporate networks, and the Internet fail; only V1-required internal infrastructure/DNS resolves. Port, protocol, alternate-IP, and DNS-rebinding-style probes fail. Full scenario-runtime revalidation occurs in V3.
- `SEP-03` (V1 portion): automated checks prove distinct accounts, VPCs, KMS keys, secret namespaces, registries, DBs, and identities; no production data or secrets are present in VSL; VSL probe data is generated synthetic and marked with a per-run canary. Full seed/synthetic-data validation is repeated in V3/V4.

### W3 — Identity, sessions, MFA, RBAC/ABAC, organizations, and audit

**Deliverables**

- Core schema and migrations for users, credentials/passkeys, sessions, recovery codes, organizations, organization memberships, global roles, role/permission definitions, relation records, audit events, outbox events, and idempotency keys.
- Authentication and sessions:
  - Argon2id for any password credential, unique per-user salts, breached-password/rate-limit/backoff controls;
  - opaque rotating session cookies with `HttpOnly`, `Secure`, `SameSite`, idle/absolute expiry, host-only scope, and CSRF tokens/origin checks on unsafe methods;
  - WebAuthn/passkeys preferred; TOTP fallback where policy permits; hashed single-use recovery codes;
  - safe email verification/password reset with hashed single-use expiry tokens and no account enumeration;
  - session listing/revocation, logout and credential-change revocation, MFA enrollment/removal with step-up and recovery.
- Policy core:
  - deny-by-default server-side permission checks plus object-level relationship checks;
  - roles from parent architecture (`learner`, `content_author`, `content_approver`, `lab_operator`, `assessor`, `security_admin`, `auditor`) and organization roles (`org_owner`, `org_admin`, `reviewer`);
  - feature/role scaffolding must not expose unimplemented lab, AI, scoring, or review actions.
- Organizations: create/manage tenant membership, invitations/roles limited to V1 scope, and strict isolation between organizations. No global candidate directory.
- Audit:
  - append-only hash-chained `audit_events` written transactionally with the business mutation and outbox event;
  - DB role permissions prevent UPDATE/DELETE on protected audit rows;
  - allowlisted metadata only: no passwords, raw tokens, secrets, card fields, or evidence payloads;
  - recorded events cover authentication, MFA/step-up changes, sessions, role changes, organization changes, profile/team/billing mutations, and authorization denials.

**Verification**

- Positive and negative tests for registration/login (where enabled), session fixation/rotation, CSRF, expiry, revocation, MFA/step-up, recovery, account enumeration, and rate limiting.
- Role/relationship matrix tests prove cross-organization and forbidden-action denial; client-supplied roles/IDs cannot escalate privilege.
- Audit tamper detection, transactional outbox delivery, redaction, and restricted read access tests pass.
- Every implemented privileged action is audited with actor, target, outcome, and request ID.

### W4 — Profiles and avatars

**Deliverables**

- API and UI for `GET/PATCH /me/profile`, visibility setting, handle resolution, and avatar upload intent/complete/delete, following the A2.8.2 contract shape.
- Strict allowlist of editable profile fields. Attempts to set email, password, roles, MFA state, organization, or billing fields through profile endpoints return `422 unknown_field`.
- Server-enforced visibility for public/profile views.
- Visibility is enforced server-side on every profile, search, team, and API read.
- Avatar pipeline: short-lived write-only upload intent to quarantine key, completion verification of size/hash, content sniffing, allowlisted raster formats, pixel/dimension/decompression limits, metadata strip, re-encode through a hardened server-side image decoding and re-encoding pipeline (EXIF and metadata stripping), random object keys, virus/malware scan, and promotion. SVG, HTML, script, polyglot, and active content are rejected.
- Private object storage with no direct public bucket access. Clean assets are served from a cookieless media origin or controlled path with `X-Content-Type-Options: nosniff` and safe content type; replacing an avatar removes the old asset.

**Verification**

- `BASE-01`: field allowlist, visibility (server-enforced on every profile, search, team, and API read), upload validation, malicious active-file rejection, hardened image pipeline (EXIF/metadata stripping, server-side decode/re-encode, random object keys, decompression-bomb limits), cookieless serving, replacement cleanup, and audit tests pass through real DB/storage paths.
- Browser E2E covers upload success/failure, loading/empty/error states, and accessibility checks for new UI.

### W5 — Teams, invitations, and REST API tokens

**Deliverables**

- Team model and API for team creation/update, membership changes, ownership transfer, invitations, and team API-key management per A2.8.2.
- Required invariants:
  - roles `owner`, `admin`, `member`; exactly one active owner enforced by partial unique constraint and transactional service logic;
  - owner-only actions; admins cannot grant `owner`; last-owner demotion/removal returns conflict;
  - ownership transfer requires step-up, explicit confirmation, and one atomic transaction;
  - invitations use hashed, single-use, email-bound, expiring tokens; never grant owner; do not reveal account existence; revocable and audited;
  - API tokens are scoped to a user or team, hashed at rest, displayed only once, revocable, expiring, and never gain scopes beyond the granting principal's permissions; never logged in full; cross-team object use is denied;
  - API authentication middleware validates key status/scope and team object relation on every request; OpenAPI explorer uses the same authorization path.
- Members may leave unless they are the last owner.
- Removal, role changes, invitations, and ownership transfer events are audit-logged and generate notifications.
- Team deletion is soft-cancelled with a retention window and cannot erase legal or audit obligations.
- Pluggable email delivery: local/test mail sink for development and tests; staging/prod delivery adapter disabled until an approved secure provider is configured.

**Verification**

- `BASE-02`: full team role/ownership matrix, concurrency around owner transfer/removal, invitation replay/expiry/cross-email misuse, account-enumeration checks, API key scope escalation/cross-team use, revocation, and audit evidence pass.

### W6 — Subscription and payment simulation

**Deliverables**

- A complete simulated billing domain for V1 baseline use, clearly labeled **Simulated - no real charge** on invoices, checkout, and account pages.
- Data model and migrations for billing accounts, plans and immutable plan versions, plan-version approvals, subscriptions, simulated payment methods, payment intents, simulator events, invoices/lines, coupons/redemptions, ledger transactions/entries, refunds, and derived entitlements.
- Plan publishing requires two distinct billing-admin approvals with hardware-MFA step-up; requester cannot approve their own version; published versions are immutable. Existing subscribers retain their purchased version.
- Server-side pricing and amount calculation from plan/version/coupon rules; client-supplied price, amount, currency, discount, or entitlement is ignored or rejected.
- Isolated `billing-simulator` service:
  - no real PSP SDK, credential, endpoint, card schema, or live-charge code path exists;
  - its own credential/signing key, default-deny egress, synthetic payment tokens only, and no PAN/CVV fields;
  - signed simulator callbacks with timestamp, event ID, replay window, and deduplication.

Note: simulated payment events are emitted exclusively by the `billing-simulator`; no real PSP SDK, credential, endpoint, or live-charge code path exists, so external payment provider calls are impossible by construction.
- Checkout/payment state machine: server-created intent, simulated confirmation, idempotent signed callback processing, append-only double-entry ledger with balanced transactions, immutable invoice snapshots, entitlement derivation only from paid/active state, and transactional revocation/expiry.
- Refunds: request creates `requested`; approval requires `billing:refund` permission, step-up, and a different approver from the requester; amount cannot exceed captured less prior refunds; idempotent under retries/concurrency.
- Coupons: server-side validation and concurrency-safe total/per-account caps; no client-side-only redemption logic.

**Verification**

- `BASE-03`: simulation labels, tamper resistance, invalid/replayed callback rejection, duplicate/concurrent payment/refund/webhook/coupon behavior, balanced append-only ledger, immutable invoices, entitlement derivation/revocation, dual plan approval, and refund segregation tests pass.
- `BASE-04`: static/runtime scans and an egress monitor show no real PSP credentials, card schema, provider endpoints, or outbound provider calls; PAN/CVV submission attempts are rejected and redacted; no real charges occur.
- Property-based tests assert ledger balance and refund/coupon bounds across generated operation sequences; browser E2E covers checkout, invoice, and plan-simulation UX.

### W7 — Internal STP shell and staff identity separation

**Deliverables**

- `apps/programme` and `services/security-programme` shell deployed only in `STP-MGMT` behind the staff access proxy. No public ingress, no VSL route, and no sharing of OPHION learner/employer identities, cookies, or database tables.
- OIDC/authorization-code-with-PKCE integration with the selected staff IdP; hardware WebAuthn/FIDO2 MFA required for programme access. No SMS or password-only fallback for programme roles.
- Separate STP session store, host-only cookies, CSRF protection, short idle/absolute expiry, step-up freshness tracking, logout, and IdP/SCIM-driven revocation.
- Minimal staff-principal storage and audit events for login, step-up, logout, and deprovisioning. Only `/stp/v1/me`-class identity/session shell routes are exposed in V1. All engagement, assignment, finding, evidence, review, retest, and report routes remain absent or deny-by-default.
- Separate STP database, secrets, object-store namespace, and logging/audit sink. V1 may use local/test object storage in the STP shell; no programme evidence workflow is enabled.

**Verification**

- STP is unreachable from public origins, VSL, PROD, DEV/STG, and non-staff principals; reuse of OPHION/VSL cookies or tokens fails.
- Password-only or non-hardware-MFA authentication cannot establish a programme session; step-up is required for sensitive shell actions.
- Deprovisioning/role loss revokes sessions and access; shell pages expose no unfinished workflow buttons or fake records.

## 6. Proposed delivery milestones

Durations are not estimated here; sequencing is based on dependencies and review gates.

### M0. Plan approval and prerequisites

- **Objective:** Close the V0 architecture-approval gate and record all prerequisite decisions.
- **Dependencies:** none (post V0 closure).
- **Deliverables:** Approved decisions recorded; protected repositories created only after approval.
- **Entry conditions:** This plan is reviewed.
- **Exit conditions:** Approved decisions recorded; protected repositories created only after approval.
- **Required automated tests:** none specified.
- **Required security evidence:** none specified.
- **Approval owner:** Owner to be named — governance blocker.

### M1. Local foundation and CI

- **Objective:** Reproducible local stack, app shell, and CI pipeline.
- **Dependencies:** M0 (approved decisions recorded).
- **Deliverables:** CI green; local stack boots; API contract generation; migration and smoke tests; app shell with real auth state.
- **Entry conditions:** M0 exit satisfied.
- **Exit conditions:** CI green; local stack boots; API contract generation; migration and smoke tests; app shell with real auth state.
- **Required automated tests:** lint, type checks, unit, integration (ephemeral DB), migration up/down, contract/OpenAPI, browser smoke, secret scan, SBOM generation.
- **Required security evidence:** test reports, SBOM, secret-scan results.
- **Approval owner:** Owner to be named — governance blocker.

### M2. Environment separation and guardrails

- **Objective:** Establish separate PROD/DEV/STG, STP-MGMT, and VSL accounts, projects, VPCs, registries, KMS keys, secret stores, DNS zones, and logging.
- **Dependencies:** M0 provider/account decisions.
- **Deliverables:** IaC plan/apply in isolated accounts; separate CI/KMS/registries/secrets/DNS/logging.
- **Entry conditions:** M0 provider/account decisions.
- **Exit conditions:** IaC plan/apply in isolated accounts; separate CI/KMS/registries/secrets/DNS/logging; `SEP-01`–`SEP-03` V1 tests passing.
- **Required automated tests:** `SEP-01`, `SEP-02`, `SEP-03`.
- **Required security evidence:** redacted IaC records; network probe logs; scan reports.
- **Approval owner:** Owner to be named — governance blocker (cloud provider and account/project topology unresolved).

### M3. Identity, authz, orgs, and audit

- **Objective:** Real authentication, sessions, MFA, step-up, RBAC/ABAC, organizations, and append-only audit.
- **Dependencies:** M1.
- **Deliverables:** Auth/session/MFA/step-up/RBAC/org/audit test suite passing; no client-side authorization path.
- **Entry conditions:** M1 exit satisfied.
- **Exit conditions:** Auth/session/MFA/step-up/RBAC/org/audit test suite passing; no client-side authorization path.
- **Required automated tests:** auth/session tests, MFA/step-up, role/relationship matrix, audit tamper detection.
- **Required security evidence:** test reports; audit evidence.
- **Approval owner:** Owner to be named — governance blocker (database technology and migration strategy unresolved).

### M4. Profiles, teams, and REST tokens

- **Objective:** Secure user profiles (with avatars), team management, and scoped REST API tokens.
- **Dependencies:** M3.
- **Deliverables:** `BASE-01` and `BASE-02` passing; E2E and accessibility checks for new pages.
- **Entry conditions:** M3 exit satisfied.
- **Exit conditions:** `BASE-01` and `BASE-02` passing; E2E and accessibility checks for new pages.
- **Required automated tests:** `BASE-01`, `BASE-02`; browser E2E.
- **Required security evidence:** `BASE-01`/`BASE-02` evidence; audit evidence.
- **Approval owner:** Owner to be named — governance blocker.

### M5. Simulated billing foundation

- **Objective:** Simulated subscriptions and billing with append-only ledger and entitlement foundation.
- **Dependencies:** M1, M3.
- **Deliverables:** `BASE-03` and `BASE-04` passing; concurrency/property tests; no-provider-call proof.
- **Entry conditions:** M1, M3 exit satisfied.
- **Exit conditions:** `BASE-03` and `BASE-04` passing; concurrency/property tests; no-provider-call proof.
- **Required automated tests:** `BASE-03`, `BASE-04`; property-based tests.
- **Required security evidence:** ledger/invariant evidence; egress monitor captures.
- **Approval owner:** Owner to be named — governance blocker (billing admin model unresolved; billing simulator signing design partially specified).

### M6. STP shell and staff identity

- **Objective:** Internal-only STP shell with staff IdP + hardware MFA.
- **Dependencies:** M1, M2, IdP decision.
- **Deliverables:** Internal-only reachability test; hardware-MFA login; session revocation; no V2 workflow exposed.
- **Entry conditions:** M1, M2 exit satisfied; IdP decision made and approved.
- **Exit conditions:** Internal-only reachability test; hardware-MFA login; session revocation; no V2 workflow exposed.
- **Required automated tests:** STP reachability tests; hardware-MFA login tests; session revocation evidence; route allowlist/deny checks.
- **Required security evidence:** reachability test results; MFA test evidence; route allowlist/deny records.
- **Approval owner:** Owner to be named — governance blocker (staff IdP and hardware MFA integration unresolved).

### M7. Integrated V1 verification and review

- **Objective:** Integrated V1 verification and release review.
- **Dependencies:** M1–M6.
- **Deliverables:** Complete evidence pack; security review with no open Critical/High; V1 exit report approved.
- **Entry conditions:** M1–M6 exit satisfied.
- **Exit conditions:** Complete evidence pack; security review with no open Critical/High; V1 exit report approved.
- **Required automated tests:** all SEP-01 through SEP-03, BASE-01 through BASE-04, foundation checks.
- **Required security evidence:** complete evidence pack; review approvals.
- **Approval owner:** Owner to be named — governance blocker.

M2 may proceed in parallel with M1/M3 only for infrastructure work that does not depend on application code. M4 and M5 may proceed in parallel after M3's authorization and session core is stable. M6 may proceed in parallel after M1/M2 if the IdP is available.

## 7. Acceptance-test mapping and evidence

V1 exit requires evidence for all Amendment 2 V1 gates plus the parent Phase 1 foundation checks.

| ID or check | Pass condition | Evidence required |
|---|---|---|
| `SEP-01` | Production/DEV source, images, SBOMs, lockfiles, configs, and build artifacts contain no VSL package, overlay, dependency exception, scenario route, seed, or runtime vulnerability flag; any CI contamination negative fixture fails the build; PROD deployment credentials cannot push, deploy or read VSL artifacts or accounts; VSL credentials cannot reach PROD or DEV/STG. | SBOM, image, config, and lockfile scans; cross-account deploy/push/pull attempts to VSL fail and alert; CI run identifiers. |
| `SEP-02` | From a running VSL scenario workload, probes to PROD, DEV/STG, STP, orchestrator/gateway control, other instances/VPCs, cloud metadata, corporate networks, and Internet all fail; only scenario-local simulators/canaries and required internal DNS resolve; port, protocol, alternate-IP, and DNS-rebinding probes fail. Only these destinations are reachable: the assigned VSL gateway endpoint; the STP console through the authorized staff proxy; and the approved tool mirror. Internet, PROD, DEV/STG, corporate LAN, cloud metadata endpoints, and other VSL instances must remain unreachable. DNS rebinding, alternate IP and port probes must fail. | Network probe logs from the VSL probe workload and staging-like stack; VPC/route/firewall/DNS/alternate-IP/protocol test results; full VSL scenario-runtime evidence is repeated in V3. |
| `SEP-03` | PROD, DEV/STG, STP-MGMT, and VSL use distinct accounts, VPCs, KMS keys, secret stores, registries, databases, object stores, and service identities; VSL contains only synthetic data (no production data/PII/credentials); probe canaries are unique per run; test accounts use reserved `.invalid` identities, are generated per instance, and rotate on reset. | Redacted infrastructure/IAM/KMS/network verification results; scan reports; synthetic-data validation records. |
| `BASE-01` | Profile endpoints accept only allowlisted editable fields; attempts to set email, password, roles, MFA state, organization, or billing fields are rejected (`422 unknown_field`). Visibility is server-enforced on every profile, search, team, and API read. Avatar uploads accept only allowlisted raster types and reject SVG, HTML, script, polyglot, oversize, and decompression-bomb content; files are re-encoded through a hardened server-side image pipeline with EXIF and metadata stripping and random object keys; clean assets are served cookieless with `nosniff` and safe content type; replacement removes the old asset; every mutation is audited. | Real API/DB/storage tests; browser E2E for upload success/failure, loading/empty/error states; accessibility checks; audit evidence. |
| `BASE-02` | Team role matrix passes (owner/admin/member; owner-only actions; admins cannot grant `owner`; last-owner protection; ownership transfer requires step-up, explicit confirmation, and one atomic transaction). Members may leave unless they are the last owner. Removal, role changes, invitations, and ownership transfer events are audit-logged and generate notifications. Invitations are hashed, single-use, email-bound, expiring, never grant owner, do not reveal account existence, and are revocable. Team deletion is soft-cancelled with a retention window and cannot erase legal or audit obligations. API tokens are scoped to a user or team, hashed at rest, shown only once, revocable, expiring, and never gain scopes beyond the granting principal's permissions; cross-team object use is denied. All checks are enforced server-side. | Full team role/ownership matrix, concurrency around owner transfer/removal, invitation replay/expiry/cross-email misuse, account-enumeration checks, API key scope escalation/cross-team use, revocation, and audit evidence. |
| `BASE-03` | All billing surfaces are labeled **Simulated - no real charge**. Client-supplied price, amount, currency, discount, or entitlement is ignored or rejected; pricing is server-derived from plan/version/coupon rules. Every state-changing billing endpoint uses an `Idempotency-Key` bound to the authenticated billing account; duplicate requests return the original result and a conflicting key reuse returns HTTP 409. Signed simulator callbacks are verified for signature, timestamp/replay window, event ID, and expected intent/amount/account before any state change; events are deduplicated by simulator event ID; unknown events are rejected and audited; invalid or replayed callbacks cannot cause state changes. Duplicate/concurrent payments, refunds, coupons, and webhooks produce one effect. Ledger transactions are balanced and append-only; invoices/lines are immutable; entitlements derive only from paid/active state and are revoked transactionally. Plan publish requires two distinct billing-admin approvals with hardware-MFA step-up; refund requester differs from approver and cannot exceed captured less prior refunds; coupon total/per-account caps hold under concurrency. | Billing concurrency/property tests; idempotent duplicate tests; ledger balance assertions; immutable invoice records; entitlement derivation/revocation tests; dual plan approval and refund segregation evidence; egress monitor showing zero external payment provider calls. |
| `BASE-04` | No real PSP/provider credentials, card schema, provider endpoints, or live-charge code path exist in PROD/DEV or local artifacts. PAN/CVV submission attempts are rejected and redacted. Egress monitor sees zero external payment/email-provider calls and zero real charges; simulated payment events are emitted exclusively by the simulator-only adapter. | Static/runtime scans; egress monitor captures; redacted log/evidence artifacts; proof that the simulator-only adapter is the only payment code path. |
| Foundation auth check | Password/passkey login, CSRF, session rotation/expiry/revocation, MFA/step-up, recovery, enumeration resistance, rate limiting, and separation of staff/OPHION/VSL sessions pass. | Auth/session/MFA test reports; enumeration-resistance probes; session revocation evidence; CI run identifiers. |
| Foundation authorization check | Positive/negative role and object-relation matrix across organizations, teams, profiles, billing, and STP shell; no client-supplied role/owner/scope escalation. | Role/relationship matrix test reports; cross-organization and forbidden-action denial evidence; client-supplied escalation attempts rejected. |
| Foundation audit check | Transactional append-only audit, hash-chain tamper detection, restricted query, redaction of secrets/tokens/card fields, and required events for all V1 mutations. | Audit tamper-detection tests; redaction checks; required-event coverage reports. |
| Foundation STP check | STP is internal-only (unreachable from public origins, PROD, DEV/STG, VSL, learner, employer, and non-staff principals); staff IdP + hardware MFA required; separate cookies/DB/origin; session revocation works; no V2 workflow routes are exposed; missing step-up authentication blocks every sensitive action; manual role grants require two administrators; auditors are read-only; reuse of OPHION or VSL cookies or tokens for STP authentication fails. | STP reachability tests; hardware-MFA login tests; session revocation evidence; route allowlist/deny checks. |
| Foundation UI check | Real API-driven loading/empty/error/forbidden states; no placeholder buttons or invented metrics; keyboard/accessibility and responsive smoke checks for new baseline UI. | Browser E2E and accessibility test results for new baseline pages. |

Evidence must include CI run identifiers, test reports, migration outputs, redacted IaC plan/apply records, network-probe logs, scans/SBOMs, and review approvals. Screenshots alone do not satisfy server-side or isolation gates.

## 8. CI, review, and security gates

- **Required checks on main:** lint, type checks, unit, integration, contract/OpenAPI, migration up/down, E2E smoke, security scans, secret scanning, SBOM generation, and VSL-contamination guard.
- **Review:** CODEOWNERS on identity, authorization, audit, billing, CI, infra, and STP paths; at least one reviewer independent of the author; security-sensitive changes require a security reviewer. No production deploy without recorded approval.
- **Environment checks:** V1 staging-like verification runs with ephemeral/synthetic data. Cloud provisioning plans are reviewed before apply; no production customer data is created.
- **Supply chain:** dependencies pinned/locked, SBOM produced, container/IaC scan thresholds enforced, images referenced by immutable digest, signing keys held in KMS/secrets managers.
- **Failure handling:** a failing isolation, authorization, billing-invariant, audit, or secret test blocks the milestone and cannot be waived by the author.

## 9. Data, migration, and test-data policy

- V1 non-production test data is generated synthetic data using reserved `.invalid` domains (per `SEP-03`) and canary markers. No production dumps or real customer data are imported.
- Migrations are additive/forward-safe where practical, tested on empty and populated ephemeral databases, and never require production data to run V1 tests.
- V1 creates only schema needed for the V1 domains. STP workflow, evidence, finding, and VSL scenario tables are deferred to V2/V3; schema drafts must not be exposed as working features.
- Audit/outbox/idempotency records are retained for tests and demonstration; retention/legal-hold configuration remains a governance approval item.

## 10. V1 exit criteria and closure report

V1 is complete only when:

1. `SEP-01`, `SEP-02`, `SEP-03` V1 portions pass with reproducible evidence.
2. `BASE-01`–`BASE-04` pass with real API/DB/storage/browser/network tests.
3. Parent Phase 1 auth/session/MFA/RBAC/org/audit/CI checks pass.
4. STP shell is internal-only, staff-IdP hardware-MFA protected, and exposes no V2 workflow.
5. No deliberate vulnerability, VSL application, scenario overlay, AI lab model, or vulnerable dependency exception exists in V1 artifacts.
6. Security review has no unresolved Critical/High finding; any residual risk is recorded with a named owner and decision.
7. A V1 exit report lists evidence, deviations, open decisions, and a recommendation for whether to authorize V2.

V2 implementation is not authorized by V1 approval alone; the V1 exit report must be reviewed separately.

## 11. Risks and controls

| Risk | V1 control |
|---|---|
| Scope creep into STP workflows or VSL vulnerabilities | Explicit out-of-scope list; milestone gates; deny-by-default feature routing |
| Accidental production data or credentials in DEV/VSL | Synthetic generators, no-import policy, separate accounts/KMS, scans, review |
| CI identity can cross environments | OIDC short-lived roles, separate accounts/registries, negative cross-account tests, protected environments |
| Organizations and teams confused or over-privileged | Distinct models, tenant/team relationship tests, central policy layer, audit |
| Billing simulation mistaken for real payments or leaked card data | Clear labels, no card schema/fields, reject PAN/CVV, no provider SDK/credentials, egress deny |
| Unreviewed placeholder UI claims functionality | Real API-driven pages, no dead controls, E2E states and accessibility checks |
| Migration/concurrency errors corrupt ledger or ownership | Transaction boundaries, unique constraints, row locks/idempotency, property and concurrency tests |
| Provider or IdP choice delays V1 | Decisions requested in Section 13 before cloud provisioning; local development uses provider-neutral/test adapters |

## 12. Evidence pack for review

At V1 exit, provide:

- approved scope/decision record and repository/CI configuration summary;
- architecture-to-test traceability matrix with pass/fail evidence;
- redacted infrastructure/IAM/KMS/network verification results;
- SBOM/scan reports and VSL-contamination negative-test results;
- auth/session/MFA/RBAC/audit and `BASE-01`–`BASE-04` test reports;
- simulated-billing ledger/invariant evidence and no-external-provider-call proof;
- STP shell isolation and hardware-MFA verification;
- open risks, deviations, and items deferred to V2–V5.

## 13. Decisions requested before any implementation

Please review and explicitly authorize:

1. **V1 scope:** combined parent Phase 1 foundation plus Amendment 2 V1, with the out-of-scope boundaries in Section 2.
2. **Repository setup:** initialize a protected main OPHION repository and a separate protected `ophion-vsl` boundary repository after approval; no VSL app/scenario code is created in V1.
3. **Cloud/account model:** select the cloud provider and confirm separate PROD, DEV/STG, STP-MGMT, and VSL accounts/projects and VPCs.
4. **Identity providers:** select the staff IdP supporting OIDC, hardware WebAuthn/FIDO2 MFA, and SCIM, and confirm the OPHION user identity/email-delivery approach. V1 local tests use a test IdP and local mail sink; no external email delivery until approved.
5. **Billing admin model:** confirm that plan-version and refund approvals use OPHION administrative permissions with hardware-MFA step-up and segregation of duties as specified in A2.3/A2.8.2.
6. **Governance appointments:** record named programme security leads/owners and retention/SLA owners before the applicable operational V2/V5 gates; these are not invented by the implementation team.
7. **Implementation authorization:** after review, explicitly authorize V1 implementation. Until then, remain in planning-only mode.

## 14. Requirement-to-acceptance-test traceability matrix

Each V1 requirement is mapped to its Amendment 2 source, the workstream(s) that deliver it, and the acceptance tests whose pass conditions evidence it.

| # | Requirement | Amendment 2 source | Workstream(s) | Acceptance tests / evidence |
|---|---|---|---|---|
| 1 | Environment separation and deployment foundations | A2.1, A2.1.3 | W2 | `SEP-01`, `SEP-02`, `SEP-03` |
| 2 | Repository and CI/CD separation | A2.1.3, A2.11 | W1 | `SEP-01` |
| 3 | Environment-specific registry, secrets and signing-key boundaries | A2.1.3 | W1, W2 | `SEP-01`, `SEP-03` |
| 4 | Secure user profiles | A2.3 | W4 | `BASE-01` |
| 5 | Team and membership management | A2.3 | W5 | `BASE-02` |
| 6 | Scoped REST API tokens | A2.3 | W5 | `BASE-02` |
| 7 | Simulated subscriptions and billing | A2.3 | W6 | `BASE-03`, `BASE-04` |
| 8 | Simulated payment events | A2.3 | W6 | `BASE-03`, `BASE-04` |
| 9 | Append-only ledger and entitlement foundation | A2.3 | W6 | `BASE-03`, `BASE-04` |
| 10 | Staff identity integration | A2.1, A2.7; parent Phase 1 | W3, W7 | Foundation auth check, Foundation authorization check, Foundation STP check |
| 11 | Internal-only STP application shell | A2.5, A2.7 | W7 | Foundation STP check |
| 12 | Security acceptance tests and deployment evidence | A2.10 | W8 | `SEP-01`–`SEP-03`, `BASE-01`–`BASE-04`, foundation checks |

## 15. Unresolved architecture decisions and owners

| Decision | Status | Owner |
|---|---|---|
| Cloud provider and account/project topology | Unresolved | Owner to be named (open governance item) |
| Repository ownership and access model | Unresolved | Owner to be named (open governance item) |
| CI/CD platform and deployment identity model | Unresolved | Owner to be named (open governance item) |
| KMS/secrets provider and key-rotation process | Unresolved | Owner to be named (open governance item) |
| Staff IdP and hardware MFA integration | Unresolved | Owner to be named (open governance item; decision requested in Section 13 item 4) |
| Database technology and migration strategy | Unresolved | Owner to be named (open governance item) |
| Billing simulator signing and callback verification design | Partially specified in plan — callback verification contract incomplete | Billing admin model owner (to be named) |
| Backup, recovery and rollback strategy | Unresolved | Owner to be named (open governance item) |
| Environment-specific network policies | Partially specified in W2 | Owner to be named (open governance item) |
| Named owners for each milestone and acceptance gate | Open governance item | Programme security lead (to be named) |

## 16. Revision summary

- Status line set to the required wording: "Status: Draft — Awaiting Approval. Implementation is not authorized."
- Section 6 rewritten: the milestone table was replaced by per-milestone entries (M0–M7), each with objective, dependencies, deliverables, entry conditions, exit conditions, required automated tests, required security evidence, and approval owner.
- Section 7 rewritten: the table now has three columns (ID or check | Pass condition | Evidence required), with explicit pass conditions for `SEP-01`–`SEP-03`, `BASE-01`–`BASE-04`, and the foundation checks; `SEP-01` now includes the PROD/VSL credential-direction prohibitions; `SEP-02` now includes the Kali workstation reachability requirements; `SEP-03` now requires reserved `.invalid` identities, generated per instance and rotated on reset; `BASE-03` now requires Idempotency-Key handling (duplicate returns the original result; conflicting key reuse returns HTTP 409) and the full signed-callback verification contract (signature, timestamp/replay window, event ID, expected intent/amount/account validation; deduplication by simulator event ID; unknown events rejected and audited); the Foundation STP check now includes missing step-up blocking sensitive actions, manual role grants requiring two administrators, auditors being read-only, and reuse of OPHION or VSL cookies or tokens failing.
- W4: added hardened server-side image decoding and re-encoding, EXIF and metadata stripping, random object keys, and the requirement that visibility is enforced server-side on every profile, search, team, and API read.
- W5: added members may leave unless the last owner; removal, role changes, invitations, and ownership transfer events are audit-logged and generate notifications; team deletion is soft-cancelled with a retention window and cannot erase legal or audit obligations; API tokens are scoped to a user or team, hashed at rest, displayed only once, revocable, and never gain scopes beyond the granting principal's permissions.
- Section 15: billing simulator signing and callback verification design status changed to "Partially specified in plan — callback verification contract incomplete".
- Section 9: non-production test data domains corrected to reserved `.invalid` domains (per `SEP-03`).
- Added Section 14: requirement-to-acceptance-test traceability matrix.
- Added Section 15: unresolved architecture decisions and owners.
- Added Section 16: revision summary (this section).
- Added Section 17: verification report, rewritten to separate requirements now addressed, remaining open requirements, requirements verified against Amendment 2, and requirements not independently tested.
- All other sections (8–13) preserved unchanged apart from the Section 9 test-data domain correction recorded above.

## 17. Verification report (consistency with Amendment 2)

Checklist confirming this plan is consistent with Amendment 2 (Approved 2026-12-26, A2.12.1):

- Architecture basis correct: `docs/architecture/phase-0-architecture.md` (Amendment 1) and `docs/architecture/phase-0-amendment-2-vulnerable-security-testing.md` (Amendment 2).
- V1 scope matches A2.11 `V1`; out-of-scope boundaries in Section 2.2 correctly exclude VSL scenarios, VSL application code, VSL instance orchestration/Kali provisioning, full STP workflows, real payment processing, and production launch.
- Requirements now addressed in the plan (documented pass conditions; no tests have been run or executed). The eight review gaps are addressed in the plan: avatars (W4, `BASE-01` pass condition), team management/invitations/ownership transfer (W5, `BASE-02` pass condition), scoped REST API tokens (W5, `BASE-02` pass condition), simulated payment events via the simulator-only adapter (W6 note, `BASE-03`/`BASE-04` pass conditions), staff identity/STP shell with hardware MFA (W7, Foundation STP check pass condition), explicit `SEP-01`–`SEP-03` and `BASE-01`–`BASE-04` pass conditions (Section 7), required sections (V0 closure snapshot §1, constraints §3, repository/runtime layout §4, W1–W8 workstreams §5, risks and controls §11, evidence pack §12, data/migration/test-data policy §9), and the separate `ophion-vsl` repository boundary (§4). The corrections from the independent verification review are applied: Section 6 per-milestone objective/dependencies/deliverables/entry conditions/exit conditions/required automated tests/required security evidence/approval owner for M0–M7; Section 7 pass conditions for `SEP-01`, `SEP-02`, `SEP-03`, `BASE-01`, `BASE-02`, `BASE-03`, `BASE-04`, and the foundation checks now reflect Amendment 2; W4 and W5 now include the avatar image pipeline requirements (EXIF/metadata stripping, random object keys, server-side visibility enforcement on every profile, search, team, and API read), team membership rules (members may leave unless the last owner; removal, role changes, invitations, and ownership transfer events are audit-logged and generate notifications; team deletion is soft-cancelled with a retention window), and API token requirements (scoped to a user or team, hashed at rest, displayed only once, revocable, never gaining scopes beyond the granting principal); Section 15 status for the billing simulator signing and callback verification design is "Partially specified in plan — callback verification contract incomplete"; the status line uses the required wording.
- No VSL application code, scenario overlays, Kali provisioning, STP workflows, real payment processing, or production launch is in V1 scope; no deliberate vulnerabilities are introduced.
- Requirements verified against Amendment 2 (source reviewed: `docs/architecture/phase-0-amendment-2-vulnerable-security-testing.md`, parent Phase 0 architecture):
  - Section 1 V0 closure snapshot, Section 3 constraints, Section 4 repository/runtime layout with the separate `ophion-vsl` repository boundary, Section 5 W1–W8 workstreams, Section 7 acceptance-test mapping for `SEP-01`–`SEP-03`, `BASE-01`–`BASE-04`, and foundation checks, Section 9 data/migration policy, Section 11 risks and controls, Section 12 evidence pack, Section 14 requirement-to-acceptance-test traceability matrix.
- Remaining open requirements (require human decisions; not blockers to this documentation-only task):
  - Cloud provider and account/project topology; repository ownership and access model; CI/CD platform and deployment identity model; KMS/secrets provider and key-rotation process; staff IdP and hardware MFA integration; database technology and migration strategy; backup, recovery and rollback strategy; named owners for each milestone and acceptance gate; billing admin model; environment-specific network policies; billing simulator signing and callback verification design (callback verification contract incomplete).
  - The unresolved decisions in Section 15 have no assigned owners yet; milestone approval owners are written as "Owner to be named — governance blocker".
- Requirements not independently tested: none — no implementation, infrastructure, migrations, tests, deployments, or VSL scenarios exist in the workspace; pass conditions are documented for human verification only.
- Status remains: "Status: Draft — Awaiting Approval. Implementation is not authorized."

**No code, infrastructure, migrations, or tests have been created.**
