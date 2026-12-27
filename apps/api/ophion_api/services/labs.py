from __future__ import annotations

import json
import secrets
from dataclasses import dataclass
from typing import Any

from ..audit import write_audit
from ..config import settings
from ..errors import ProblemError
from ..utils import now_iso


@dataclass
class RunnerStatus:
    configured: bool
    runner: str
    reason: str
    safe_to_launch: bool


def get_runner_status() -> RunnerStatus:
    # Deliberately conservative: no runner is considered safe unless explicitly configured
    # for an isolated environment. Docker presence alone is NOT enough.
    runner = (getattr(settings, "lab_runner", "disabled") or "disabled").lower()
    if runner in {"", "disabled", "none"}:
        return RunnerStatus(
            configured=False,
            runner="disabled",
            reason=(
                "No isolated lab runner is configured. OPHION will not start vulnerable applications "
                "until a private, isolated runner is verified (separate trust domain, no public ports, "
                "no participant access to host/Docker socket)."
            ),
            safe_to_launch=False,
        )
    # Future real runner path; still blocked unless explicit verification flag is set.
    verified = bool(getattr(settings, "lab_runner_verified", False))
    if not verified:
        return RunnerStatus(
            configured=True,
            runner=runner,
            reason="Lab runner is configured but not marked verified-safe. Launch remains disabled.",
            safe_to_launch=False,
        )
    return RunnerStatus(configured=True, runner=runner, reason="Runner configured and verified.", safe_to_launch=True)


def app_row_to_catalog(row: Any) -> dict[str, Any]:
    return {
        "id": row["id"],
        "slug": row["slug"],
        "name": row["name"],
        "upstream_owner": row["upstream_owner"],
        "upstream_repo_url": row["upstream_repo_url"],
        "upstream_repo": row["upstream_repo"],
        "description": row["description"],
        "category": row["category"],
        "categories": json.loads(row["categories_json"] or "[]"),
        "difficulty": row["difficulty"],
        "skills": json.loads(row["skills_json"] or "[]"),
        "learning_objectives": json.loads(row["learning_objectives_json"] or "[]"),
        "available_exercises": json.loads(row["available_exercises_json"] or "[]"),
        "estimated_duration_minutes": row["estimated_duration_minutes"],
        "documentation_url": row["documentation_url"],
        "official_setup_url": row["official_setup_url"],
        "license_spdx": row["license_spdx"],
        "license_name": row["license_name"],
        "attribution_note": row["attribution_note"],
        "pinned_release": row["pinned_release"],
        "pinned_commit": row["pinned_commit"],
        "pinned_commit_date": row["pinned_commit_date"],
        "image_reference": row["image_reference"],
        "image_digest": row["image_digest"] or None,
        "source_verification_status": row["source_verification_status"],
        "sbom_status": row["sbom_status"],
        "scan_status": row["scan_status"],
        "deployment_mode": row["deployment_mode"],
        "status": row["status"],
        "launch_enabled": bool(row["launch_enabled"]),
        "availability_note": row["availability_note"],
    }


def instance_row(row: Any) -> dict[str, Any]:
    return {
        "id": row["id"],
        "app_id": row["app_id"],
        "user_id": row["user_id"],
        "attempt_id": row["attempt_id"],
        "status": row["status"],
        "status_reason": row["status_reason"],
        "runner": row["runner"],
        "host_binding": row["host_binding"],
        "started_at": row["started_at"],
        "stopped_at": row["stopped_at"],
        "expires_at": row["expires_at"],
        "requested_at": row["requested_at"],
        "cleanup_status": row["cleanup_status"],
        "access": {
            "available": False,
            "url": None,
            "note": "No lab access URL is exposed. Vulnerable apps are never exposed to the public internet.",
        },
    }


def ensure_app(conn, app_id: str):
    row = conn.execute("SELECT * FROM upstream_applications WHERE id = ?", (app_id,)).fetchone()
    if not row:
        raise ProblemError(404, "Lab application not found", "The requested training application does not exist.", code="not_found")
    return row


def start_instance(conn, *, app_row, user, request, attempt_id: str | None = None) -> dict[str, Any]:
    runner = get_runner_status()
    now = now_iso()
    instance_id = f"li_{secrets.token_hex(12)}"
    # Never create a "running" record without a real verified runner.
    status = "unavailable"
    reason = runner.reason
    conn.execute(
        """
        INSERT INTO lab_instances (
            id, app_id, user_id, attempt_id, status, status_reason, runner, host_binding,
            internal_port, access_ticket_hash, access_expires_at, started_at, stopped_at,
            expires_at, requested_at, last_heartbeat_at, cleanup_status, metadata_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, '127.0.0.1', 0, NULL, NULL, NULL, NULL, NULL, ?, NULL, 'not_applicable', ?)
        """,
        (
            instance_id,
            app_row["id"],
            user.id,
            attempt_id,
            status,
            reason,
            runner.runner,
            now,
            json.dumps({"requested_by_role": user.platform_role, "app_slug": app_row["slug"]}),
        ),
    )
    conn.execute(
        """
        INSERT INTO lab_instance_events (id, instance_id, actor_user_id, event_type, outcome, detail, created_at, metadata_json)
        VALUES (?, ?, ?, 'launch_requested', 'blocked', ?, ?, ?)
        """,
        (
            f"lie_{secrets.token_hex(12)}",
            instance_id,
            user.id,
            reason,
            now,
            json.dumps({"runner": runner.runner, "safe_to_launch": runner.safe_to_launch}),
        ),
    )
    write_audit(
        conn,
        "lab.launch_blocked",
        outcome="denied",
        actor_id=user.id,
        actor_email=user.email,
        target_type="lab_instance",
        target_id=instance_id,
        request_id=getattr(request.state, "request_id", ""),
        ip=request.client.host if request.client else "",
        metadata={"app_id": app_row["id"], "app_slug": app_row["slug"], "runner": runner.runner, "reason": reason},
    )
    row = conn.execute("SELECT * FROM lab_instances WHERE id = ?", (instance_id,)).fetchone()
    return {
        "instance": instance_row(row),
        "launch": {
            "started": False,
            "status": status,
            "reason": reason,
            "next_steps": [
                "Configure an isolated lab host (separate trust domain) with OPHION_LAB_RUNNER and OPHION_LAB_RUNNER_VERIFIED=true.",
                "Pull/build only pinned upstream images by digest on the isolated host.",
                "Expose access only through an authenticated OPHION session gateway; never publish vulnerable ports directly.",
            ],
        },
    }

