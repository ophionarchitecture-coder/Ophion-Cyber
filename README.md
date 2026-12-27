# OPHION — Internal Team Alpha (Website + API)

OPHION is a cybersecurity training and talent-assessment platform: **Practice. Prove. Get Discovered.**

This repository contains the working internal-alpha website and backend API. It integrates **real upstream vulnerable applications** as training targets (registry/catalog/lifecycle integration) while keeping the OPHION platform separate from vulnerable lab execution.

## What is implemented

- **Public website**: landing page, product overview, training paths, practical labs showcase, trust/safety boundaries, sign-in.
- **Auth**: invitation-only registration, Argon2id passwords, DB-backed server sessions, HttpOnly session cookie, CSRF double-submit cookie + `X-CSRF-Token`, origin checks, rate-limited login, logout/session revocation.
- **RBAC**: `learner`, `content_author`, `content_approver`, `lab_operator`, `assessor`, `security_admin`, `auditor`. Server-side permission checks on all sensitive routes.
- **Participant area**: dashboard, profile, career paths, challenges, assessments (server-graded), results/skills profile, evidence submission (immutable after submit), practical lab catalogue, lab workspace entry/status, OPHION Intelligence (advisory, honest unavailable state), notifications, team.
- **Admin**: overview, users/roles/invitations, training registry (upstream apps + source/licence metadata), lab lifecycle records, audit log with hash-chain verification.
- **Training catalogue**: real upstream apps (OWASP Juice Shop, OWASP crAPI, OWASP WebGoat, DVWA reference entry) with pinned release/commit, licence, docs, attribution, verification status.
- **Lab lifecycle API**: start/stop/status/instance records. **Launch is blocked by default** unless an isolated verified runner is configured. No fake "running" state.
- **Audit**: append-only hash-chained audit events for sensitive operations.

## Safety boundaries (non-negotiable)

- Vulnerable applications are **never** exposed directly to the public internet.
- The public OPHION site/API and vulnerable lab execution are **separate trust domains**.
- No Docker socket, host credentials, or orchestration credentials are exposed to participants.
- Lab start returns unavailable unless a verified isolated runner is configured (`OPHION_LAB_RUNNER` + `OPHION_LAB_RUNNER_VERIFIED=true` on an isolated host).
- Uploaded evidence is quarantined; no scan/execute/render/download in this alpha.
- OPHION Intelligence is advisory only and cannot access labs, shells, evidence, or scores.

## Local run (Windows / PowerShell)

### 1) API
```powershell
cd apps/api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
# optional: copy/edit env
# $env:OPHION_DATABASE_PATH="..\..\var\ophion.db"
# $env:OPHION_EVIDENCE_DIR="..\..\var\evidence"
python -m ophion_api migrate
python -m ophion_api bootstrap --email admin@ophion.local --password "ChangeMeNow123!" --name "OPHION Admin" --team "OPHION Core"
python -m uvicorn ophion_api.main:app --host 127.0.0.1 --port 8000 --reload
```

### 2) Web
```powershell
cd apps/web
npm install
copy .env.example .env.local
npm run dev
```

Open http://localhost:3000. Sign in with the bootstrap admin.

## Environment variables

See `.env.example` (root) and `apps/web/.env.example`.

Key variables:
- `OPHION_DATABASE_PATH` — SQLite DB path (default `var/ophion.db`).
- `OPHION_EVIDENCE_DIR` — quarantined evidence storage.
- `OPHION_ALLOWED_ORIGINS` — comma-separated allowed origins (default localhost:3000/8000).
- `OPHION_COOKIE_SECURE=true` — set in HTTPS production.
- `OPHION_SEED_CATALOG=true` — seeds demo catalog/upstream registry on startup.
- `OPHION_AI_PROVIDER=disabled|openai-compatible|openai` — disabled by default.
- `OPHION_AI_API_KEY`, `OPHION_AI_BASE_URL`, `OPHION_AI_MODEL` — required for real AI.
- `OPHION_LAB_RUNNER=disabled` — keep disabled unless running on an isolated lab host.
- `OPHION_LAB_RUNNER_VERIFIED=false` — must be explicitly true only after safety verification.

## Tests

```powershell
cd apps/api
.\.venv\Scripts\Activate.ps1
python -m pytest -q
```

## Production website publish (OPHION web/API only)

The OPHION website/API can be published as a normal web app. **Do not co-locate vulnerable lab targets with the public app.**

Recommended simple split:
- **Web**: Next.js (Render/Vercel/Node host). Set `OPHION_API_ORIGIN` to the API URL.
- **API**: FastAPI (Render/Fly/VM). Set `OPHION_ALLOWED_ORIGINS` to web origin, `OPHION_COOKIE_SECURE=true`, strong DB path/volume, secrets via env.
- **DB**: SQLite on persistent volume for alpha; migrate to PostgreSQL before multi-instance production.

Example Render blueprint is provided in `render.yaml` for the web/API only (no vulnerable labs).

## Vulnerable lab deployment (separate isolated environment only)

Use official upstream projects on an isolated private host/network:
- Juice Shop: https://github.com/juice-shop/juice-shop (pin release/tag/digest)
- crAPI: https://github.com/OWASP/crAPI (compose, multi-service)
- WebGoat: https://github.com/WebGoat/WebGoat

Required controls before enabling launch:
- private network / no public ports
- per-user/attempt isolation
- authenticated OPHION gateway
- resource limits, TTL, teardown
- image digest pinning, SBOM, scan
- audit/logging

Until that is verified, keep `OPHION_LAB_RUNNER=disabled`.

## Source integrity

See `docs/upstream-app-metadata.json` and the Admin Training Registry page. Image digests/SBOM/scans are marked not verified when not performed in this environment.
