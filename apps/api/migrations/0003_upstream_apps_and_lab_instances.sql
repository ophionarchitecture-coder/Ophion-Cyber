-- 0003_upstream_apps_and_lab_instances.sql
-- Registers real upstream vulnerable applications (metadata/provenance) and
-- records lab-instance lifecycle. No instance is ever marked running unless a
-- verified isolated runner actually started it.

CREATE TABLE IF NOT EXISTS upstream_applications (
    id TEXT PRIMARY KEY,
    slug TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    upstream_owner TEXT NOT NULL,
    upstream_repo_url TEXT NOT NULL,
    upstream_repo TEXT NOT NULL,                  -- owner/name
    description TEXT NOT NULL,
    category TEXT NOT NULL,                       -- primary OPHION training category
    categories_json TEXT NOT NULL DEFAULT '[]',   -- verified categories only
    difficulty TEXT NOT NULL,
    skills_json TEXT NOT NULL DEFAULT '[]',
    learning_objectives_json TEXT NOT NULL DEFAULT '[]',
    available_exercises_json TEXT NOT NULL DEFAULT '[]', -- OPHION-authored exercise summaries
    estimated_duration_minutes INTEGER NOT NULL DEFAULT 60,
    documentation_url TEXT NOT NULL,
    official_setup_url TEXT NOT NULL DEFAULT '',
    license_spdx TEXT NOT NULL,
    license_name TEXT NOT NULL,
    attribution_note TEXT NOT NULL,
    pinned_release TEXT NOT NULL DEFAULT '',
    pinned_commit TEXT NOT NULL DEFAULT '',
    pinned_commit_date TEXT NOT NULL DEFAULT '',
    image_reference TEXT NOT NULL DEFAULT '',     -- official image name/reference (no digest guessed)
    image_digest TEXT NOT NULL DEFAULT '',        -- empty until verified
    source_verification_status TEXT NOT NULL DEFAULT 'metadata_verified', -- metadata_verified|digest_verified|scan_verified|unverified
    sbom_status TEXT NOT NULL DEFAULT 'not_generated',
    scan_status TEXT NOT NULL DEFAULT 'not_scanned',
    deployment_mode TEXT NOT NULL DEFAULT 'not_configured', -- not_configured|docker_compose
    default_port INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'catalog_only',  -- catalog_only|available|unavailable|retired
    launch_enabled INTEGER NOT NULL DEFAULT 0,    -- 0 always unless isolated runner verified
    availability_note TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_upstream_applications_status ON upstream_applications(status);
CREATE INDEX IF NOT EXISTS idx_upstream_applications_category ON upstream_applications(category);

CREATE TABLE IF NOT EXISTS lab_instances (
    id TEXT PRIMARY KEY,
    app_id TEXT NOT NULL REFERENCES upstream_applications(id) ON DELETE RESTRICT,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    attempt_id TEXT,                               -- optional OPHION assessment/attempt linkage
    status TEXT NOT NULL,                          -- requested|starting|running|stopping|stopped|expired|failed|unavailable
    status_reason TEXT NOT NULL DEFAULT '',
    runner TEXT NOT NULL DEFAULT 'none',
    host_binding TEXT NOT NULL DEFAULT '127.0.0.1', -- never public; recorded for audit
    internal_port INTEGER NOT NULL DEFAULT 0,
    access_ticket_hash TEXT,                       -- short-lived gateway ticket hash (never raw)
    access_expires_at TEXT,
    started_at TEXT,
    stopped_at TEXT,
    expires_at TEXT,
    requested_at TEXT NOT NULL,
    last_heartbeat_at TEXT,
    cleanup_status TEXT NOT NULL DEFAULT 'not_applicable', -- not_applicable|pending|cleaned|failed
    metadata_json TEXT NOT NULL DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS idx_lab_instances_user ON lab_instances(user_id, requested_at DESC);
CREATE INDEX IF NOT EXISTS idx_lab_instances_app ON lab_instances(app_id, status);
CREATE INDEX IF NOT EXISTS idx_lab_instances_status ON lab_instances(status);

CREATE TABLE IF NOT EXISTS lab_instance_events (
    id TEXT PRIMARY KEY,
    instance_id TEXT NOT NULL REFERENCES lab_instances(id) ON DELETE CASCADE,
    actor_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    event_type TEXT NOT NULL,
    outcome TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS idx_lab_instance_events_instance ON lab_instance_events(instance_id, created_at ASC);
